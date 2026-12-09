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

Se nenhum jogo novo terminou e as cotações não mudaram, não muda nada.
Para testar sem a API: --arquivo resposta.json (um JSON no formato da API).
"""
import argparse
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
URL = "https://api.football-data.org/v4/competitions/CL/matches?status=FINISHED"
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arquivo", help="usar um JSON salvo no lugar da API (teste)")
    ap.add_argument("--amostras-espn", help="pasta com ucl_AAAAMMDD.json e odds_ID.json no lugar da ESPN (teste)")
    a = ap.parse_args()

    d = json.load(open(DADOS, encoding="utf-8"))
    restantes = d.get("jogos_restantes", [])
    if not restantes:
        print("Fase de liga encerrada: nada a atualizar.")
        return

    if a.arquivo:
        api = json.load(open(a.arquivo, encoding="utf-8"))
    else:
        token = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()
        if not token:
            sys.exit("ERRO: falta o segredo FOOTBALL_DATA_TOKEN (Settings > Secrets and variables > Actions).")
        api = busca_api(token)

    clubes = set(d["classificacao"])
    apelidos = carrega_apelidos()
    pend = {(j["mandante"], j["visitante"]): j for j in restantes}
    agora = datetime.fromisoformat(os.environ["AGORA_TESTE"]) if os.environ.get("AGORA_TESTE") else datetime.now(BRT)
    estado_antes = json.dumps(d.get("conferencia", {}), sort_keys=True)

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
    es = resultados_espn(pend, clubes, apelidos, agora, a.amostras_espn, desconhecidos)

    if desconhecidos and pend:
        alerta("Champions: times que não reconheci (adicione em scripts/apelidos_champions.json): "
               + ", ".join(sorted(desconhecidos)))

    novos = []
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
            print(f"Aguardando a segunda fonte: {h} x {v} ({obs})")
    mudou_estado = json.dumps(d.get("conferencia", {}), sort_keys=True) != estado_antes

    linhas = busca_cotacoes(pend, clubes, apelidos, agora, a.amostras_espn)
    antigas = d.get("linhas_mercado") or {}
    ck = lambda x: (x["mandante"], x["visitante"], x["p_mandante"], x["p_empate"], x["p_visitante"])
    mudou_linha = sorted(map(ck, linhas)) != sorted(map(ck, [x for x in antigas.get("jogos", [])
                                                           if (x["mandante"], x["visitante"]) in pend]))
    if mudou_linha or (antigas.get("jogos") and not linhas):
        d["linhas_mercado"] = dict(
            descricao="cotações 1X2 convertidas em chances (somam 100%); gol esperado = 50% modelo + 50% mercado",
            fonte=f"DraftKings via ESPN, consultado em {agora:%d/%m/%Y %H:%M} (Brasília)" if linhas else "",
            data=f"{agora:%d/%m/%Y}", jogos=linhas)
        print(f"Cotações: {len(linhas)} jogo(s).")

    if not novos and not mudou_linha:
        print("Nenhum jogo novo conferido e cotações iguais.")
        if mudou_estado:
            json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return

    novos.sort(key=lambda r: (r["rodada"], datetime.strptime(r["data"], "%d/%m/%Y"), r["mandante"]))
    if novos:
        atualiza_base(d, novos, pend, restantes, clubes)
    json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in novos:
        print(f"+ R{r['rodada']} {r['data']}: {r['mandante']} {r['gm']} x {r['gv']} {r['visitante']}"
              + (f" [{r['conferido']}]" if r.get("conferido") else " [conferido em 2 fontes]"))

    with tempfile.TemporaryDirectory() as out:
        subprocess.run([sys.executable, os.path.join(PASTA, "simula.py"), DADOS, out], check=True)
        shutil.copy(os.path.join(out, "ucl_simulacao.html"), os.path.join(PASTA, "index.html"))
    print(f"Página atualizada: {len(novos)} jogo(s) novo(s).")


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
    d["fonte"] = ("football-data.org e ESPN (resultados conferidos nas duas fontes, atualização automática no GitHub); "
                  "tabela calculada a partir dos resultados")


if __name__ == "__main__":
    main()
