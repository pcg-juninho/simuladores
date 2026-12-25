#!/usr/bin/env python3
"""Atualiza o simulador da Champions (pasta champions/) com os resultados novos.

Roda no GitHub Actions (.github/workflows/atualiza-champions.yml), mas também
funciona no computador:

    FOOTBALL_DATA_TOKEN=sua_chave python3 scripts/atualiza_champions.py

O que faz:
1. Busca na API do football-data.org os jogos da Champions já encerrados.
2. Acha, entre os "jogos_restantes" do champions/dados.json, os que já terminaram.
3. Passa esses jogos para "resultados" e recalcula a classificação a partir de todos
   os resultados (pontos, J, V-E-D, gols pró/contra, gols e vitórias fora).
4. Busca as cotações (1X2 da DraftKings, via placar público da ESPN) dos jogos dos
   próximos 7 dias e grava em "linhas_mercado"; o simulador usa 50% modelo + 50% mercado.
5. Roda o champions/simula.py (que também preenche o histórico de previsões)
   e copia a página nova para champions/index.html.

Placar provisório (14/12/2026): se só uma fonte publicou, o jogo entra na página e na simulação como
provisório ("aguardando a 2ª fonte"), sem ser gravado como definitivo; fica em "provisorios" no dados.json.

Mata-mata (14/12/2026): quando a fase de liga acaba, o script passa a ler os jogos do mata-mata no
football-data.org (confrontos sorteados, datas e placares), confere cada placar também na ESPN e grava tudo em
"mata_mata" no dados.json (confrontos, jogos e classificado). A ordem completa da chave depois do sorteio das
oitavas pode ser informada em "mata_mata" -> "chave" (8 cabeças na ordem da chave da UEFA); sem ela, o
simulador sorteia os lados que ainda não se sabe.

Se nenhum jogo novo terminou e as cotações não mudaram, não muda nada.
Para testar sem a API: --arquivo resposta.json (um JSON no formato da API).
"""
import argparse
import copy
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from conferencia import alerta, decide  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "champions")
DADOS = os.path.join(PASTA, "dados.json")
APELIDOS = os.path.join(RAIZ, "scripts", "apelidos_champions.json")
URL = "https://api.football-data.org/v4/competitions/CL/matches"   # todos (encerrados e marcados), para o mata-mata
FASES_FD = {"PLAYOFFS": "playoff", "KNOCKOUT_ROUND_PLAY_OFFS": "playoff", "PLAYOFF_ROUND": "playoff",
            "LAST_16": "oitavas", "ROUND_OF_16": "oitavas", "QUARTER_FINALS": "quartas", "SEMI_FINALS": "semi",
            "FINAL": "final"}
NOME_FASE = {"playoff": "Playoff", "oitavas": "Oitavas", "quartas": "Quartas", "semi": "Semifinal", "final": "Final"}
BRT = timezone(timedelta(hours=-3))
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/scoreboard?dates={dia}"
ESPN_ODDS = "https://sports.core.api.espn.com/v2/sports/soccer/leagues/uefa.champions/events/{ev}/competitions/{comp}/odds"

# Palavras que não ajudam a identificar o clube
RUIDO = {"fc", "cf", "sc", "sk", "fk", "ac", "as", "ssc", "afc", "kv", "bv", "vfb", "osc",
         "club", "clube", "de", "da", "do", "of", "the", "cd", "rc", "racing", "sl", "sv",
         "1907", "09", "1909", "balompie", "futbol", "football", "calcio"}


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s.replace("/", " "))
    return " ".join(w for w in s.split() if w not in RUIDO)


def carrega_apelidos():
    if os.path.exists(APELIDOS):
        return json.load(open(APELIDOS, encoding="utf-8"))
    return {}


def identifica(time_api, clubes, apelidos):
    """Devolve o nome do clube como está no dados.json, ou None."""
    nomes = [time_api.get(k) for k in ("name", "shortName", "tla") if time_api.get(k)]
    for n in nomes:
        if n in apelidos:
            return apelidos[n]
        if n in clubes:
            return n
    alvo = {norm(c): c for c in clubes}
    melhor, nota = None, 0.0
    for n in nomes[:2]:
        nn = norm(n)
        if nn in alvo:
            return alvo[nn]
        for k, c in alvo.items():
            r = difflib.SequenceMatcher(None, nn, k).ratio()
            if k and (k in nn or nn in k):
                r = max(r, 0.9)
            if r > nota:
                melhor, nota = c, r
    return melhor if nota >= 0.75 else None


def busca_api(token):
    req = urllib.request.Request(URL, headers={"X-Auth-Token": token})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def baixa_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def prob_americana(ml):
    ml = float(ml)
    return 100 / (ml + 100) if ml > 0 else -ml / (-ml + 100)


_PLACAR_DIA = {}


def placar_espn_dia(dia, amostras=None):
    if dia not in _PLACAR_DIA:
        if amostras:
            arq = os.path.join(amostras, f"ucl_{dia:%Y%m%d}.json")
            _PLACAR_DIA[dia] = json.load(open(arq)) if os.path.exists(arq) else {"events": []}
        else:
            _PLACAR_DIA[dia] = baixa_json(ESPN.format(dia=f"{dia:%Y%m%d}"))
    return _PLACAR_DIA[dia]


def resultados_espn(pend, clubes, apelidos, agora, amostras, desconhecidos):
    """Placares encerrados na ESPN dos jogos pendentes já com data passada (ou de hoje)."""
    dias = set()
    for j in pend.values():
        dt = datetime.strptime(j["data"], "%d/%m/%Y").date()
        if dt <= agora.date():
            dias.update(dt + timedelta(days=k) for k in (-1, 0, 1))
    res = {}
    for dia in sorted(dias):
        try:
            sb = placar_espn_dia(dia, amostras)
        except Exception as e:
            print(f"AVISO: placar da ESPN de {dia:%d/%m} indisponível ({e}).")
            continue
        for ev in sb.get("events", []):
            st = ev["status"]["type"]
            if not (st.get("completed") and st.get("state") == "post"):
                continue
            c = ev["competitions"][0]
            lado = {t["homeAway"]: t for t in c["competitors"]}
            hs = {"name": lado["home"]["team"].get("displayName"), "shortName": lado["home"]["team"].get("shortDisplayName")}
            vs = {"name": lado["away"]["team"].get("displayName"), "shortName": lado["away"]["team"].get("shortDisplayName")}
            h, v = identifica(hs, clubes, apelidos), identifica(vs, clubes, apelidos)
            if h is None or v is None:
                for t, x in ((hs, h), (vs, v)):
                    if x is None:
                        desconhecidos.add(t["name"])
                continue
            if (h, v) in pend:
                res[(h, v)] = (int(lado["home"]["score"]), int(lado["away"]["score"]))
    return res


def busca_cotacoes(pend, clubes, apelidos, agora, amostras=None):
    """Cotações 1X2 dos jogos pendentes dos próximos 7 dias. Devolve lista para "linhas_mercado"."""
    limite = agora.date() + timedelta(days=7)
    dias = set()
    for (h, v), j in pend.items():
        dt = datetime.strptime(j["data"], "%d/%m/%Y").date()
        if agora.date() - timedelta(days=1) <= dt <= limite:
            for k in (-1, 0, 1):
                dias.add(dt + timedelta(days=k))
    linhas, vistos = [], set()
    for dia in sorted(dias):
        try:
            sb = placar_espn_dia(dia, amostras)
        except Exception as e:
            print(f"AVISO: placar da ESPN de {dia:%d/%m} indisponível ({e}); sigo sem cotações desse dia.")
            continue
        for ev in sb.get("events", []):
            c = ev["competitions"][0]
            if ev["status"]["type"].get("state") != "pre":
                continue
            lado = {t["homeAway"]: t["team"] for t in c["competitors"]}
            h = identifica({"name": lado["home"].get("displayName"), "shortName": lado["home"].get("shortDisplayName")}, clubes, apelidos)
            v = identifica({"name": lado["away"].get("displayName"), "shortName": lado["away"].get("shortDisplayName")}, clubes, apelidos)
            if (h, v) not in pend or (h, v) in vistos:
                continue
            try:
                od = json.load(open(os.path.join(amostras, f"odds_{ev['id']}.json"))) if amostras \
                    else baixa_json(ESPN_ODDS.format(ev=ev["id"], comp=c["id"]))
            except Exception as e:
                print(f"AVISO: cotações de {h} x {v} indisponíveis ({e}).")
                continue
            itens = sorted(od.get("items", []), key=lambda it: (it.get("provider") or {}).get("priority", 99))
            for it in itens:
                mls = [(it.get(k) or {}).get("moneyLine") for k in ("homeTeamOdds", "drawOdds", "awayTeamOdds")]
                if any(x is None for x in mls):
                    continue
                p = [prob_americana(x) for x in mls]; t = sum(p)
                prov = (it.get("provider") or {}).get("name", "ESPN")
                linhas.append(dict(rodada=pend[(h, v)]["rodada"], mandante=h, visitante=v,
                                   p_mandante=round(p[0] / t * 100, 1), p_empate=round(p[1] / t * 100, 1),
                                   p_visitante=round(p[2] / t * 100, 1),
                                   cotacoes_americanas=[int(x) for x in mls], fonte=f"{prov} via ESPN, {agora:%d/%m}"))
                vistos.add((h, v))
                break
    return linhas


def recalcula(clubes, resultados):
    c = {t: dict(J=0, V=0, E=0, D=0, GP=0, GC=0, P=0, GPF=0, VF=0) for t in clubes}
    for r in resultados:
        for t, gp, gc, fora in ((r["mandante"], r["gm"], r["gv"], 0), (r["visitante"], r["gv"], r["gm"], 1)):
            x = c[t]
            x["J"] += 1; x["GP"] += gp; x["GC"] += gc
            if fora:
                x["GPF"] += gp
            if gp > gc:
                x["V"] += 1; x["P"] += 3; x["VF"] += fora
            elif gp == gc:
                x["E"] += 1; x["P"] += 1
            else:
                x["D"] += 1
    return c


def carrega_api(a):
    if a.arquivo:
        return json.load(open(a.arquivo, encoding="utf-8"))
    token = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()
    if not token:
        sys.exit("ERRO: falta o segredo FOOTBALL_DATA_TOKEN (Settings > Secrets and variables > Actions).")
    return busca_api(token)


def grava_linhas(d, linhas, pend, agora):
    """Atualiza "linhas_mercado" se as cotações dos jogos pendentes mudaram. Devolve True se mudou."""
    antigas = d.get("linhas_mercado") or {}
    ck = lambda x: (x["mandante"], x["visitante"], x["p_mandante"], x["p_empate"], x["p_visitante"])
    mudou = sorted(map(ck, linhas)) != sorted(map(ck, [x for x in antigas.get("jogos", [])
                                                     if (x["mandante"], x["visitante"]) in pend]))
    if mudou or (antigas.get("jogos") and not linhas):
        d["linhas_mercado"] = dict(
            descricao="cotações 1X2 convertidas em chances (somam 100%); gol esperado = mistura modelo + mercado "
                      "(peso ajustado pelo acerto de cada um)",
            fonte=f"DraftKings via ESPN, consultado em {agora:%d/%m/%Y %H:%M} (Brasília)" if linhas else "",
            data=f"{agora:%d/%m/%Y}", jogos=linhas)
        print(f"Cotações: {len(linhas)} jogo(s).")
        return True
    return False


def atualiza_horarios(api, pend, clubes, apelidos):
    """Data e horário (Brasília) dos jogos que faltam na fase de liga, pelo football-data.org. Só vale o horário já
    confirmado (status TIMED): em SCHEDULED a hora ainda pode ser provisória. Devolve True se algo mudou."""
    mudou = False
    for m in api.get("matches", []):
        if m.get("status") != "TIMED" or m.get("stage") in FASES_FD or not m.get("utcDate"):
            continue
        if not all((m.get(k) or {}).get("name") for k in ("homeTeam", "awayTeam")):
            continue
        j = pend.get((identifica(m["homeTeam"], clubes, apelidos), identifica(m["awayTeam"], clubes, apelidos)))
        if j is None:
            continue
        quando = datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00")).astimezone(BRT)
        novo = dict(data=f"{quando:%d/%m/%Y}", inicio=f"{quando:%Y-%m-%dT%H:%M}")
        if any(j.get(k) != x for k, x in novo.items()):
            print(f"Horário: {j['mandante']} x {j['visitante']}: {j.get('inicio') or j['data']} -> {novo['inicio']}")
            j.update(novo)
            mudou = True
    return mudou


def parte_liga(d, api, clubes, apelidos, agora, amostras):
    """Fase de liga. Devolve (novos definitivos, provisórios, mudou_linha, pend)."""
    restantes = d["jogos_restantes"]
    pend = {(j["mandante"], j["visitante"]): j for j in restantes}

    mudou_hora = atualiza_horarios(api, pend, clubes, apelidos)

    # fonte 1: football-data.org
    fd, desconhecidos = {}, set()
    for m in api.get("matches", []):
        if m.get("status") != "FINISHED":
            continue
        ft = (m.get("score") or {}).get("fullTime") or {}
        if ft.get("home") is None or ft.get("away") is None:
            continue
        h = identifica(m["homeTeam"], clubes, apelidos)
        v = identifica(m["awayTeam"], clubes, apelidos)
        if h is None or v is None:
            if m.get("stage") in (None, "LEAGUE_STAGE", "GROUP_STAGE", "REGULAR_SEASON"):
                for t, x in ((m["homeTeam"], h), (m["awayTeam"], v)):
                    if x is None:
                        desconhecidos.add(t.get("name") or str(t))
            continue
        if (h, v) in pend:
            fd[(h, v)] = (int(ft["home"]), int(ft["away"]))

    # fonte 2: ESPN
    es = resultados_espn(pend, clubes, apelidos, agora, amostras, desconhecidos)

    if desconhecidos and pend:
        alerta("Champions: times que não reconheci (adicione em scripts/apelidos_champions.json): "
               + ", ".join(sorted(desconhecidos)))

    novos, prov = [], []
    for (h, v), j in list(pend.items()):
        sit, placar, obs = decide(d, f"{h}|{v}", {"football-data.org": fd.get((h, v)), "ESPN": es.get((h, v))}, agora)
        if sit in ("ok", "uma_fonte"):
            r = dict(rodada=j["rodada"], data=j["data"], mandante=h, visitante=v, gm=placar[0], gv=placar[1])
            if sit == "uma_fonte":
                r["conferido"] = f"uma fonte só ({obs})"
            novos.append(r)
            pend.pop((h, v))
        elif sit == "conflito":
            alerta(f"Champions: placares diferentes para {h} x {v} ({obs}); o jogo ficou de fora até conferir.")
        elif sit == "espera":
            print(f"Provisório, aguardando a segunda fonte: {h} {placar[0]} x {placar[1]} {v} ({obs})")
            prov.append(dict(rodada=j["rodada"], data=j["data"], mandante=h, visitante=v, gm=placar[0], gv=placar[1],
                             provisorio=obs))

    futuros = {k: j for k, j in pend.items() if k not in {(r["mandante"], r["visitante"]) for r in prov}}
    linhas = busca_cotacoes(futuros, clubes, apelidos, agora, amostras)
    mudou_linha = grava_linhas(d, linhas, futuros, agora) or mudou_hora

    novos.sort(key=lambda r: (r["rodada"], datetime.strptime(r["data"], "%d/%m/%Y"), r["mandante"]))
    if novos:
        atualiza_base(d, novos, pend, restantes, clubes)
        for r in novos:
            print(f"+ R{r['rodada']} {r['data']}: {r['mandante']} {r['gm']} x {r['gv']} {r['visitante']}"
                  + (f" [{r['conferido']}]" if r.get("conferido") else " [conferido em 2 fontes]"))
    return novos, prov, mudou_linha, pend


def parte_mata(d, api, clubes, apelidos, agora, amostras):
    """Mata-mata: confrontos sorteados, datas, placares (conferidos em duas fontes) e classificados. Devolve mudou."""
    mm = d.setdefault("mata_mata", {})
    antes = json.dumps(mm, sort_keys=True, ensure_ascii=False)
    velhos = {}
    for c in mm.get("confrontos", []):
        for jg in c.get("jogos", []):
            if jg.get("gm") is not None and not jg.get("provisorio"):
                velhos[(c["fase"], jg["mandante"], jg["visitante"])] = jg
    ties, desconhecidos = {}, set()
    for m in api.get("matches", []):
        fase = FASES_FD.get(m.get("stage"))
        if not fase:
            continue
        nomes = [(m.get(k) or {}).get("name") for k in ("homeTeam", "awayTeam")]
        if not all(nomes):
            continue                                     # time ainda a definir
        h = identifica(m["homeTeam"], clubes, apelidos); v = identifica(m["awayTeam"], clubes, apelidos)
        if h is None or v is None:
            desconhecidos.update(n for n, x in zip(nomes, (h, v)) if x is None)
            continue
        quando = datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00")).astimezone(BRT)
        sc = m.get("score") or {}; ft = sc.get("fullTime") or {}
        fin = m.get("status") == "FINISHED" and ft.get("home") is not None and ft.get("away") is not None
        ties.setdefault((fase, frozenset((h, v))), []).append(dict(
            mandante=h, visitante=v, data=f"{quando:%d/%m/%Y}", inicio=f"{quando:%Y-%m-%dT%H:%M}",
            fd=(int(ft["home"]), int(ft["away"])) if fin else None, vencedor_fd=sc.get("winner") if fin else None))
    if desconhecidos:
        alerta("Champions (mata-mata): times que não reconheci (adicione em scripts/apelidos_champions.json): "
               + ", ".join(sorted(desconhecidos)))

    # placares: confere na ESPN os jogos já com data passada que ainda não foram confirmados
    pend = {}
    for (fase, _), legs in ties.items():
        for lg in legs:
            if (fase, lg["mandante"], lg["visitante"]) in velhos:
                continue
            if datetime.strptime(lg["data"], "%d/%m/%Y").date() <= agora.date():
                pend[(lg["mandante"], lg["visitante"])] = dict(data=lg["data"], rodada=NOME_FASE[fase])
    es = resultados_espn(pend, clubes, apelidos, agora, amostras, set()) if pend else {}

    confrontos = []
    for (fase, _), legs in sorted(ties.items(), key=lambda kv: (list(NOME_FASE).index(kv[0][0]), min(l["inicio"] for l in kv[1]))):
        legs.sort(key=lambda l: l["inicio"])
        jogos = []
        for lg in legs:
            jg = dict(mandante=lg["mandante"], visitante=lg["visitante"], data=lg["data"], inicio=lg["inicio"], gm=None, gv=None)
            v_ = velhos.get((fase, lg["mandante"], lg["visitante"]))
            if v_:
                jg.update({k: v_[k] for k in ("gm", "gv", "conferido") if k in v_})
            elif (lg["mandante"], lg["visitante"]) in pend:
                sit, placar, obs = decide(d, f"{fase}|{lg['mandante']}|{lg['visitante']}",
                                          {"football-data.org": lg["fd"], "ESPN": es.get((lg["mandante"], lg["visitante"]))}, agora)
                if sit in ("ok", "uma_fonte"):
                    jg.update(gm=placar[0], gv=placar[1])
                    if sit == "uma_fonte":
                        jg["conferido"] = f"uma fonte só ({obs})"
                elif sit == "espera":
                    jg.update(gm=placar[0], gv=placar[1], provisorio=obs)
                elif sit == "conflito":
                    alerta(f"Champions: placares diferentes para {lg['mandante']} x {lg['visitante']} ({obs}); "
                           "o jogo ficou de fora até conferir.")
            jogos.append(jg)
        c = dict(fase=fase, a=jogos[0]["visitante"] if fase != "final" else jogos[0]["mandante"],
                 b=jogos[0]["mandante"] if fase != "final" else jogos[0]["visitante"], jogos=jogos)
        n_legs = 1 if fase == "final" else 2
        if len(jogos) >= n_legs and all(j["gm"] is not None for j in jogos):
            gols = {c["a"]: 0, c["b"]: 0}
            for j in jogos:
                gols[j["mandante"]] += j["gm"]; gols[j["visitante"]] += j["gv"]
            if gols[c["a"]] != gols[c["b"]]:
                c["vencedor"] = max(gols, key=gols.get)
            else:                                        # empate no agregado: pênaltis (football-data.org)
                w = legs[-1]["vencedor_fd"]
                if w in ("HOME_TEAM", "AWAY_TEAM"):
                    c["vencedor"] = jogos[-1]["mandante"] if w == "HOME_TEAM" else jogos[-1]["visitante"]
        confrontos.append(c)
    mm["confrontos"] = confrontos

    # cotações dos próximos jogos do mata-mata
    futuros = {}
    for c in confrontos:
        for j in c["jogos"]:
            if j["gm"] is None:
                futuros[(j["mandante"], j["visitante"])] = dict(data=j["data"], rodada=NOME_FASE[c["fase"]])
    mudou_linha = grava_linhas(d, busca_cotacoes(futuros, clubes, apelidos, agora, amostras), futuros, agora)

    mudou = json.dumps(mm, sort_keys=True, ensure_ascii=False) != antes
    if mudou or mudou_linha:
        feitos = [(c, j) for c in confrontos for j in c["jogos"] if j["gm"] is not None]
        aberta = next((c["fase"] for c in confrontos if not c.get("vencedor")), confrontos[-1]["fase"] if confrontos else "playoff")
        d["data_base"] = f"{agora:%d/%m/%Y}"
        d["rodada_base"] = f"mata-mata: {NOME_FASE[aberta].lower()}" if confrontos else "fase de liga encerrada"
        d["nota_base"] = (f"fase de liga completa (8 rodadas); mata-mata: {len(feitos)} jogo(s) disputado(s), atualizado "
                          f"automaticamente em {agora:%d/%m/%Y}; cada placar conferido no football-data.org e na ESPN"
                          if confrontos else "fase de liga completa (8 rodadas); confrontos do playoff ainda não sorteados")
        pv = [f"{j['mandante']} {j['gm']} x {j['gv']} {j['visitante']}" for _, j in feitos if j.get("provisorio")]
        if pv:
            d["nota_base"] += "; placar provisório, aguardando a 2ª fonte: " + ", ".join(pv)
        for c in confrontos:
            print(f"{NOME_FASE[c['fase']]}: {c['a']} x {c['b']} — "
                  + "; ".join(f"{j['mandante']} {j['gm'] if j['gm'] is not None else '-'} x "
                              f"{j['gv'] if j['gv'] is not None else '-'} {j['visitante']}" for j in c["jogos"])
                  + (f" — classificado: {c['vencedor']}" if c.get("vencedor") else ""))
    return mudou or mudou_linha


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arquivo", help="usar um JSON salvo no lugar da API (teste)")
    ap.add_argument("--amostras-espn", help="pasta com ucl_AAAAMMDD.json e odds_ID.json no lugar da ESPN (teste)")
    ap.add_argument("--sorteios", default=None, help="número de simulações (padrão do simula.py)")
    a = ap.parse_args()

    d = json.load(open(DADOS, encoding="utf-8"))
    if d.get("mata_mata", {}).get("confrontos") and all(c.get("vencedor") for c in d["mata_mata"]["confrontos"]
                                                         if c["fase"] == "final") \
            and any(c["fase"] == "final" for c in d["mata_mata"]["confrontos"]):
        print("Champions encerrada: nada a atualizar.")
        return
    api = carrega_api(a)
    clubes = set(d["classificacao"])
    apelidos = carrega_apelidos()
    agora = datetime.fromisoformat(os.environ["AGORA_TESTE"]) if os.environ.get("AGORA_TESTE") else datetime.now(BRT)
    estado_antes = json.dumps(d.get("conferencia", {}), sort_keys=True)
    prov_antes = json.dumps(d.get("provisorios", []), sort_keys=True, ensure_ascii=False)

    novos, prov, mudou_linha, pend = [], [], False, {}
    if d.get("jogos_restantes"):
        novos, prov, mudou_linha, pend = parte_liga(d, api, clubes, apelidos, agora, a.amostras_espn)
    d["provisorios"] = prov
    mudou_mata = False
    if not d.get("jogos_restantes"):
        mudou_mata = parte_mata(d, api, clubes, apelidos, agora, a.amostras_espn)
    mudou_prov = json.dumps(prov, sort_keys=True, ensure_ascii=False) != prov_antes
    mudou_estado = json.dumps(d.get("conferencia", {}), sort_keys=True) != estado_antes

    # mudança no código ou execução manual: refaz a página mesmo sem dado novo (25/12/2026)
    if not (novos or mudou_linha or mudou_prov or mudou_mata or os.environ.get("GITHUB_EVENT_NAME") in ("push", "workflow_dispatch")):
        print("Nenhum jogo novo, nenhum placar provisório novo e cotações iguais.")
        if mudou_estado:
            json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return
    json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    roda_simulacao(d, prov, pend, clubes, a.sorteios)
    print(f"Página atualizada: {len(novos)} jogo(s) novo(s), {len(prov)} provisório(s).")


def roda_simulacao(d, prov, pend, clubes, sorteios=None):
    """Roda o simula.py. Com placares provisórios, simula numa cópia com eles aplicados e traz de volta só o
    histórico de previsões (sem o placar provisório) e a evolução das chances."""
    with tempfile.TemporaryDirectory() as out:
        arq = DADOS
        if prov:
            t = copy.deepcopy(d)
            chaves = {(r["mandante"], r["visitante"]) for r in prov}
            atualiza_base(t, prov, {k: v for k, v in pend.items() if k not in chaves}, t["jogos_restantes"], clubes)
            arq = os.path.join(out, "dados_com_provisorios.json")
            json.dump(t, open(arq, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        cmd = [sys.executable, os.path.join(PASTA, "simula.py"), arq, out] + ([str(sorteios)] if sorteios else [])
        subprocess.run(cmd, check=True)
        shutil.copy(os.path.join(out, "ucl_simulacao.html"), os.path.join(PASTA, "index.html"))
        if prov:
            t = json.load(open(arq, encoding="utf-8"))
            chaves = {(str(r["rodada"]), r["mandante"], r["visitante"]) for r in prov}
            for x in t.get("historico_previsoes", []):
                if (str(x["rodada"]), x["mandante"], x["visitante"]) in chaves:
                    x["gm"] = x["gv"] = None
            d["historico_previsoes"] = t.get("historico_previsoes", [])
            d["historico_chances"] = t.get("historico_chances", [])
            json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def atualiza_base(d, novos, pend, restantes, clubes):
    d["resultados"].extend(novos)
    d["jogos_restantes"] = [j for j in restantes if (j["mandante"], j["visitante"]) in pend]
    d["classificacao"] = {t: {**d["classificacao"][t], **x}
                          for t, x in recalcula(sorted(clubes), d["resultados"]).items()}

    # textos de referência
    ultima = max(datetime.strptime(r["data"], "%d/%m/%Y") for r in d["resultados"])
    rod = max(r["rodada"] for r in d["resultados"])
    tot_rod = sum(1 for r in d["resultados"] if r["rodada"] == rod)
    falta_rod = sum(1 for j in d["jogos_restantes"] if j["rodada"] == rod)
    hoje = datetime.now(BRT).strftime("%d/%m/%Y")
    completas = rod if falta_rod == 0 else rod - 1
    d["data_base"] = ultima.strftime("%d/%m/%Y")
    d["rodada_base"] = f"{rod}ª rodada" if falta_rod == 0 else f"{completas}ª rodada + {tot_rod} jogos da {rod}ª"
    d["nota_base"] = (f"{len(d['resultados'])} jogos: rodadas 1–{completas} completas"
                      + (f" e {tot_rod} dos {tot_rod + falta_rod} jogos da {rod}ª rodada" if falta_rod else "")
                      + f", atualizados automaticamente em {hoje}; cada placar conferido no football-data.org e na ESPN")
    uma = [r for r in d["resultados"] if r.get("conferido")]
    if uma:
        d["nota_base"] += "; conferidos em uma fonte só: " + ", ".join(
            f"{r['mandante']} {r['gm']} x {r['gv']} {r['visitante']}" for r in uma)
    pv = [r for r in d["resultados"] if r.get("provisorio")]
    if pv:
        d["nota_base"] += "; placar provisório, aguardando a 2ª fonte: " + ", ".join(
            f"{r['mandante']} {r['gm']} x {r['gv']} {r['visitante']}" for r in pv)
    d["fonte"] = ("football-data.org e ESPN (resultados conferidos nas duas fontes, atualização automática no GitHub); "
                  "tabela calculada a partir dos resultados")


if __name__ == "__main__":
    main()
