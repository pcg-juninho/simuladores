#!/usr/bin/env python3
"""Atualiza o simulador da NFL (pasta nfl/) com placares e linhas de aposta.

Roda no GitHub Actions (.github/workflows/atualiza-nfl.yml) e também no computador:

    python3 scripts/atualiza_nfl.py

Fontes: placar público da ESPN (site.api.espn.com) e TheSportsDB (chave pública "123"),
sem cadastro. Cada placar só entra quando as duas fontes concordam (ver scripts/conferencia.py).
As linhas de aposta (spread) vêm do placar da ESPN, publicadas pela DraftKings.

O que faz:
1. Para cada semana que ainda tem jogo em "jogos_restantes", baixa o placar da ESPN.
2. Jogos encerrados: atualiza a campanha dos dois times (V-D-E, pontos pró e contra,
   campanha na divisão e na conferência, sequência), tira o jogo de "jogos_restantes"
   e preenche o resultado no histórico de previsões.
3. Jogos ainda por disputar com linha publicada: grava a linha em "linhas_mercado"
   (spread do mandante; negativo = mandante favorito). O simulador usa
   50% modelo + 50% linha nesses jogos.
4. Roda nfl/simula.py e copia a página nova para nfl/index.html.

Placar provisório (14/12/2026): se só uma fonte publicou, o jogo entra na página e na simulação como
provisório ("aguardando a 2ª fonte"), sem mexer na campanha gravada; fica em "provisorios" no dados.json.

Playoffs (14/12/2026): quando a temporada regular acaba, lê os jogos de playoff da ESPN (wild card, divisional,
final de conferência e Super Bowl = semanas 19 a 22 no dados.json), confere cada placar também no TheSportsDB e
grava em "playoffs" no dados.json; as linhas de aposta continuam em "linhas_mercado".

Quarterback (14/12/2026): para os jogos dos próximos 8 dias, lê o relatório de lesões da ESPN (resumo do jogo).
Se o QB titular (líder de jardas passadas do time) está fora, dúvida ou na lista de lesionados, grava em "qb".

Para testar sem a internet: --pasta-amostras PASTA (arquivos semana_N.json, po_N.json, tsdb_N.json e
resumo_ID.json no formato das fontes).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from conferencia import alerta, decide  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "nfl")
DADOS = os.path.join(PASTA, "dados.json")
URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?seasontype=2&week={semana}&dates={ano}"
TSDB = "https://www.thesportsdb.com/api/v1/json/123/eventsround.php?id=4391&r={semana}&s={ano}"
TSDB_FINAL = {"FT", "AOT", "AET", "OT", "Match Finished", "Final", "FT/OT"}
URL_PO = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?seasontype=3&week={semana}&dates={ano}"
RESUMO = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={ev}"
SEMANA_PO = {1: 19, 2: 20, 3: 21, 5: 22}          # semana de playoff da ESPN -> semana no dados.json (4 = Pro Bowl)
NOME_PO = {19: "wild card", 20: "divisional", 21: "final de conferência", 22: "Super Bowl"}
TSDB_PO_RODADAS = [160, 125, 150, 200]           # rodadas de playoff no TheSportsDB (procura o jogo em todas)
QB_STATUS = {"Out", "Doubtful", "Injured Reserve", "Suspension", "Physically Unable to Perform"}
QB_ATE_FIM = {"Injured Reserve", "Physically Unable to Perform"}
BRT = timezone(timedelta(hours=-3))


def baixa(semana, ano, amostras):
    if amostras:
        return json.load(open(os.path.join(amostras, f"semana_{semana}.json"), encoding="utf-8"))
    req = urllib.request.Request(URL.format(semana=semana, ano=ano), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def baixa_url(url, amostra=None):
    if amostra is not None:
        return json.load(open(amostra, encoding="utf-8")) if os.path.exists(amostra) else {}
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def baixa_tsdb(semana, ano, amostras):
    if amostras:
        arq = os.path.join(amostras, f"tsdb_{semana}.json")
        return json.load(open(arq, encoding="utf-8")) if os.path.exists(arq) else {"events": None}
    req = urllib.request.Request(TSDB.format(semana=semana, ano=ano), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def spread_mandante(odds):
    """Linha do mandante a partir do bloco de odds da ESPN (negativo = mandante favorito)."""
    if not odds:
        return None, ""
    o = odds[0] or {}
    prov = (o.get("provider") or {}).get("name", "ESPN")
    det = (o.get("details") or "").strip()
    if det.upper() in ("EVEN", "PK", "PICK", "PICK'EM"):
        return 0.0, prov
    sp = o.get("spread")
    if sp is None:
        m = re.search(r"(-?\d+(?:\.\d+)?)\s*$", det)
        if not m:
            return None, prov
        sp = float(m.group(1))
    sp = abs(float(sp))
    casa_fav = (o.get("homeTeamOdds") or {}).get("favorite")
    fora_fav = (o.get("awayTeamOdds") or {}).get("favorite")
    if casa_fav is None and fora_fav is None:
        return None, prov
    if sp == 0:
        return 0.0, prov
    return (-sp if casa_fav else sp), prov


def aplica(T, mand, vis, pm, pv):
    """Atualiza a campanha dos dois times com um resultado."""
    mesmo_div = T[mand]["div"] == T[vis]["div"]
    mesma_conf = T[mand]["div"].split()[0] == T[vis]["div"].split()[0]
    for t, pp, pc in ((mand, pm, pv), (vis, pv, pm)):
        x = T[t]
        k = 0 if pp > pc else (1 if pp < pc else 2)          # 0 = vitória, 1 = derrota, 2 = empate
        x[("W", "L", "T")[k]] += 1
        x["PF"] += pp
        x["PA"] += pc
        if mesmo_div:
            x["div_rec"][k] += 1
        if mesma_conf:
            x["conf_rec"][k] += 1
        letra = "WLT"[k]
        s = x.get("strk") or ""
        x["strk"] = f"{letra}{int(s[1:]) + 1}" if s[:1] == letra and s[1:].isdigit() else f"{letra}1"


def le_evento(ev):
    """(mandante, visitante, início em Brasília, encerrado?, placar (m, v), spread, provedor, id)"""
    c = ev["competitions"][0]
    lado = {t["homeAway"]: t for t in c["competitors"]}
    mand = lado["home"]["team"].get("displayName"); vis = lado["away"]["team"].get("displayName")
    ini = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(BRT) if ev.get("date") else None
    st = ev["status"]["type"]
    fim = bool(st.get("completed") and st.get("name", "").startswith("STATUS_FINAL"))
    placar = (int(lado["home"]["score"]), int(lado["away"]["score"])) if fim else None
    sp, prov = spread_mandante(c.get("odds")) if st.get("state") == "pre" else (None, "")
    return mand, vis, ini, fim, placar, sp, prov, ev.get("id")


def qb_do_resumo(resumo):
    """{time: (jogador, status)} do QB titular (líder de jardas passadas) que está no relatório de lesões."""
    lider = {}
    for bloco in resumo.get("leaders") or []:
        tm = (bloco.get("team") or {}).get("displayName")
        for cat in bloco.get("leaders") or []:
            if cat.get("name") in ("passingYards", "passing") and cat.get("leaders"):
                ath = cat["leaders"][0].get("athlete") or {}
                lider[tm] = (ath.get("id"), ath.get("displayName"))
    fora = {}
    for bloco in resumo.get("injuries") or []:
        tm = (bloco.get("team") or {}).get("displayName")
        if tm not in lider:
            continue
        for inj in bloco.get("injuries") or []:
            ath = inj.get("athlete") or {}
            pos = ((ath.get("position") or {}).get("abbreviation") or "").upper()
            st = inj.get("status") or (inj.get("type") or {}).get("description") or ""
            if pos == "QB" and st in QB_STATUS and (ath.get("id") == lider[tm][0] or ath.get("displayName") == lider[tm][1]):
                fora[tm] = (lider[tm][1], st)
    return lider, fora


def atualiza_qb(d, jogos_prox, agora, amostras):
    """jogos_prox: [(semana, mandante, visitante, id do evento)] dos próximos 8 dias. Devolve True se "qb" mudou."""
    antes = json.dumps(d.get("qb", {}), sort_keys=True, ensure_ascii=False)
    qb = dict(d.get("qb") or {})
    vistos = set()
    for semana, mand, vis, ev in jogos_prox:
        try:
            res = baixa_url(RESUMO.format(ev=ev), os.path.join(amostras, f"resumo_{ev}.json") if amostras else None)
        except Exception as e:  # noqa: BLE001
            print(f"AVISO: resumo do jogo {vis} @ {mand} indisponível ({e}); QB não conferido.")
            continue
        lider, fora = qb_do_resumo(res)
        for t in (mand, vis):
            if t not in lider:
                continue                                 # sem dados do time: mantém o que havia
            vistos.add(t)
            if t in fora:
                jog, st = fora[t]
                velho = qb.get(t) or {}
                desde = velho.get("desde") if velho.get("jogador") == jog else f"{agora:%Y-%m-%d}"
                qb[t] = dict(jogador=jog, status=st, desde=desde or f"{agora:%Y-%m-%d}", ate_fim=st in QB_ATE_FIM, semana=semana)
            else:
                qb.pop(t, None)
    # entradas de um jogo só que já passou saem
    sem_min = min([s_ for s_, *_ in jogos_prox], default=None)
    for t in list(qb):
        if t not in vistos and not qb[t].get("ate_fim") and sem_min is not None and qb[t].get("semana", 0) < sem_min:
            qb.pop(t)
    d["qb"] = qb
    for t, q in qb.items():
        print(f"QB: {t} sem {q['jogador']} ({q['status']})")
    return json.dumps(qb, sort_keys=True, ensure_ascii=False) != antes


def parte_playoffs(d, ano, agora, amostras):
    """Jogos de playoff: datas, placares conferidos e linhas. Devolve (mudou, linhas, jogos_prox, novos_txt)."""
    T = d["times"]
    po = d.setdefault("playoffs", {"jogos": []})
    antes = json.dumps(po, sort_keys=True, ensure_ascii=False)
    jogos = {(j["semana"], j["visitante"], j["mandante"]): j for j in po.get("jogos", [])}
    espn, linhas, prox, desconhecidos = {}, [], [], set()
    for w_espn, semana in SEMANA_PO.items():
        if any(j["semana"] > semana and j.get("pm") is not None and not j.get("provisorio") for j in jogos.values()) \
                and all(j.get("pm") is not None and not j.get("provisorio") for j in jogos.values() if j["semana"] == semana):
            continue                                     # rodada já fechada
        try:
            dados = baixa_url(URL_PO.format(semana=w_espn, ano=ano), os.path.join(amostras, f"po_{w_espn}.json") if amostras else None)
        except Exception as e:  # noqa: BLE001
            print(f"AVISO: playoffs da ESPN (semana {w_espn}) indisponíveis ({e}).")
            continue
        for ev in dados.get("events", []):
            mand, vis, ini, fim, placar, sp, prov, evid = le_evento(ev)
            if mand not in T or vis not in T:
                if mand and vis and not ({mand, vis} & {"AFC", "NFC", "TBD"}):
                    desconhecidos.update(x for x in (mand, vis) if x not in T)
                continue
            k = (semana, vis, mand)
            j = jogos.setdefault(k, dict(semana=semana, data="", inicio="", visitante=vis, mandante=mand, pm=None, pv=None))
            if ini:
                j["inicio"] = f"{ini:%Y-%m-%dT%H:%M}"; j["data"] = f"{ini:%d/%m/%Y}"
            if fim:
                espn[k] = placar
            elif sp is not None:
                linhas.append(dict(semana=semana, visitante=vis, mandante=mand, spread_mandante=sp, fonte=f"{prov} via ESPN, {agora:%d/%m}"))
            if not fim and ini and ini <= agora + timedelta(days=8) and evid:
                prox.append((semana, mand, vis, evid))
    if desconhecidos:
        alerta("NFL (playoffs): times da ESPN que não estão no dados.json: " + ", ".join(sorted(desconhecidos)))
    # segunda fonte: TheSportsDB (procura o confronto em todas as rodadas de playoff)
    tsdb = {}
    pend = [k for k, j in jogos.items() if (j.get("pm") is None or j.get("provisorio")) and k in espn or
            ((j.get("pm") is None or j.get("provisorio")) and j.get("inicio") and j["inicio"] <= f"{agora:%Y-%m-%dT%H:%M}")]
    if pend:
        for r in TSDB_PO_RODADAS:
            try:
                for ev in baixa_tsdb(r, ano, amostras).get("events") or []:
                    if ev.get("strStatus") in TSDB_FINAL and ev.get("intHomeScore") not in (None, "") and ev.get("intAwayScore") not in (None, ""):
                        for k in pend:
                            if (ev.get("strHomeTeam"), ev.get("strAwayTeam")) == (k[2], k[1]):
                                tsdb[k] = (int(ev["intHomeScore"]), int(ev["intAwayScore"]))
            except Exception as e:  # noqa: BLE001
                print(f"AVISO: TheSportsDB indisponível (rodada {r}) ({e}).")
    novos = []
    hist = d.get("historico_previsoes", [])
    for k in pend:
        j = jogos[k]
        sit, placar, obs = decide(d, f"PO{k[0]}|{k[1]}|{k[2]}", {"ESPN": espn.get(k), "TheSportsDB": tsdb.get(k)}, agora)
        if sit in ("ok", "uma_fonte", "espera"):
            j["pm"], j["pv"] = placar
            j.pop("provisorio", None); j.pop("conferido", None)
            if sit == "espera":
                j["provisorio"] = obs
            else:
                if sit == "uma_fonte":
                    j["conferido"] = f"uma fonte só ({obs})"
                r_ = 1 if placar[0] > placar[1] else (0 if placar[0] < placar[1] else 0.5)
                for h in hist:
                    if (h["semana"], h["visitante"], h["mandante"]) == k and h.get("resultado") is None:
                        h["resultado"] = r_
            novos.append(f"{k[1]} {placar[1]} x {placar[0]} {k[2]} ({NOME_PO[k[0]]}" + (", provisório)" if sit == "espera" else ")"))
        elif sit == "conflito":
            alerta(f"NFL: placares diferentes para {k[1]} @ {k[2]} ({obs}); o jogo ficou de fora até conferir.")
    po["jogos"] = sorted(jogos.values(), key=lambda j: (j["semana"], j.get("inicio", ""), j["mandante"]))
    mudou = json.dumps(po, sort_keys=True, ensure_ascii=False) != antes
    if mudou:
        aberta = min([j["semana"] for j in po["jogos"] if j.get("pm") is None] or [22])
        d["semana_base"] = f"playoffs: {NOME_PO[aberta]}"
        d["data_base"] = f"{agora:%d/%m/%Y}"
        d["nota_base"] = (f"temporada regular completa; playoffs atualizados automaticamente em {agora:%d/%m/%Y} pelo placar da ESPN"
                          + ("; últimos: " + "; ".join(novos) if novos else ""))
    return mudou, linhas, prox, novos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta-amostras", help="usar arquivos salvos no lugar da ESPN e do TheSportsDB (teste)")
    ap.add_argument("--sorteios", default=None, help="número de simulações (padrão do simula.py)")
    a = ap.parse_args()

    d = json.load(open(DADOS, encoding="utf-8"))
    T = d["times"]
    restantes = d.get("jogos_restantes", [])
    m = re.search(r"(20\d\d)", d.get("competicao", ""))
    ano = m.group(1) if m else str(datetime.now(BRT).year)
    agora = datetime.fromisoformat(os.environ["AGORA_TESTE"]) if os.environ.get("AGORA_TESTE") else datetime.now(BRT)
    estado_antes = json.dumps(d.get("conferencia", {}), sort_keys=True)
    prov_antes = json.dumps(d.get("provisorios", []), sort_keys=True, ensure_ascii=False)

    pend = {(j["semana"], j["visitante"], j["mandante"]): j for j in restantes}
    novos, prov, linhas, desconhecidos, prox = [], [], [], set(), []
    espn, tsdb = {}, {}
    n_semana = {}
    mudou_hora = False

    for semana in sorted({j["semana"] for j in restantes}):
        dados = baixa(semana, ano, a.pasta_amostras)
        n_semana[semana] = len(dados.get("events", []))
        for ev in dados.get("events", []):
            mand, vis, ini, fim, placar, sp, prov_l, evid = le_evento(ev)
            for nome in (mand, vis):
                if nome not in T:
                    desconhecidos.add(nome)
            chave = (semana, vis, mand)
            if chave not in pend:
                continue
            # data e horário do jogo (Brasília), para a aba do simulador (10/12/2026)
            if ini:
                ini_txt = ini.strftime("%Y-%m-%dT%H:%M")
                if pend[chave].get("inicio") != ini_txt:
                    pend[chave]["inicio"] = ini_txt
                    mudou_hora = True
            if fim:
                espn[chave] = placar
            elif sp is not None:
                linhas.append(dict(semana=semana, visitante=vis, mandante=mand, spread_mandante=sp,
                                   fonte=f"{prov_l} via ESPN, {agora:%d/%m}"))
            if not fim and ini and ini <= agora + timedelta(days=8) and evid:
                prox.append((semana, mand, vis, evid))

        # segunda fonte: TheSportsDB
        try:
            for ev in baixa_tsdb(semana, ano, a.pasta_amostras).get("events") or []:
                mand, vis = ev.get("strHomeTeam"), ev.get("strAwayTeam")
                if (semana, vis, mand) in pend and ev.get("strStatus") in TSDB_FINAL \
                        and ev.get("intHomeScore") not in (None, "") and ev.get("intAwayScore") not in (None, ""):
                    tsdb[(semana, vis, mand)] = (int(ev["intHomeScore"]), int(ev["intAwayScore"]))
        except Exception as e:
            print(f"AVISO: TheSportsDB indisponível na semana {semana} ({e}).")

    if desconhecidos:
        alerta("NFL: times da ESPN que não estão no dados.json: " + ", ".join(sorted(desconhecidos)))

    for chave, j in list(pend.items()):
        sit, placar, obs = decide(d, f"S{chave[0]}|{chave[1]}|{chave[2]}",
                                  {"ESPN": espn.get(chave), "TheSportsDB": tsdb.get(chave)}, agora)
        if sit in ("ok", "uma_fonte"):
            pend.pop(chave)
            if sit == "uma_fonte":
                j = dict(j, conferido=f"uma fonte só ({obs})")
            novos.append((j, placar[0], placar[1]))
        elif sit == "conflito":
            alerta(f"NFL: placares diferentes para {chave[1]} @ {chave[2]} ({obs}); o jogo ficou de fora até conferir.")
        elif sit == "espera":
            print(f"Provisório, aguardando a segunda fonte: {chave[1]} {placar[1]} x {placar[0]} {chave[2]} ({obs})")
            prov.append(dict(semana=chave[0], visitante=chave[1], mandante=chave[2], pm=placar[0], pv=placar[1], provisorio=obs))
    d["provisorios"] = prov
    chaves_prov = {(p_["semana"], p_["visitante"], p_["mandante"]) for p_ in prov}
    linhas = [x for x in linhas if (x["semana"], x["visitante"], x["mandante"]) in pend
              and (x["semana"], x["visitante"], x["mandante"]) not in chaves_prov]

    # resultados
    hist = d.get("historico_previsoes", [])
    for j, pm, pv in novos:
        aplica(T, j["mandante"], j["visitante"], pm, pv)
        r = 1 if pm > pv else (0 if pm < pv else 0.5)
        for h in hist:
            if (h["semana"], h["visitante"], h["mandante"]) == (j["semana"], j["visitante"], j["mandante"]) \
                    and h.get("resultado") is None:
                h["resultado"] = r
        print(f"+ S{j['semana']} {j['data']}: {j['visitante']} {pv} x {pm} {j['mandante']}"
              + (f" [{j['conferido']}]" if j.get("conferido") else " [conferido em 2 fontes]"))
    d["jogos_restantes"] = [j for j in restantes if (j["semana"], j["visitante"], j["mandante"]) in pend]

    # playoffs (temporada regular encerrada)
    mudou_po = False
    if not d["jogos_restantes"]:
        mudou_po, linhas_po, prox_po, _ = parte_playoffs(d, ano, agora, a.pasta_amostras)
        linhas += linhas_po; prox += prox_po
    # quarterbacks dos jogos dos próximos 8 dias
    mudou_qb = atualiza_qb(d, prox, agora, a.pasta_amostras) if prox else False

    # linhas de aposta (só jogos ainda por disputar)
    antigas = d.get("linhas_mercado") or {}
    chave_l = lambda x: (x["semana"], x["visitante"], x["mandante"], x["spread_mandante"])
    ainda = set(pend) | {(j["semana"], j["visitante"], j["mandante"]) for j in (d.get("playoffs") or {}).get("jogos", []) if j.get("pm") is None}
    mudou_linha = sorted(map(chave_l, linhas)) != sorted(map(chave_l, [x for x in antigas.get("jogos", [])
                                                                       if (x["semana"], x["visitante"], x["mandante"]) in ainda]))
    mudou_prov = json.dumps(prov, sort_keys=True, ensure_ascii=False) != prov_antes
    # mudança no código ou execução manual: refaz a página mesmo sem dado novo (25/12/2026)
    if not (novos or mudou_linha or mudou_hora or mudou_prov or mudou_po or mudou_qb
            or os.environ.get("GITHUB_EVENT_NAME") in ("push", "workflow_dispatch")):
        print("Nada novo: nenhum jogo conferido, linhas, horários e quarterbacks iguais.")
        if json.dumps(d.get("conferencia", {}), sort_keys=True) != estado_antes:
            json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return
    d["linhas_mercado"] = dict(
        descricao="spread do mandante (negativo = mandante favorito); margem esperada = mistura modelo + (−spread), "
                  "com peso ajustado pelo acerto de cada um",
        fonte=f"DraftKings via ESPN, consultado em {agora:%d/%m/%Y %H:%M} (Brasília)",
        data=f"{agora:%d/%m/%Y}", jogos=linhas)

    # textos de referência
    if novos and d["jogos_restantes"]:
        sem_rest = {j["semana"] for j in d["jogos_restantes"]}
        aberta = min(sem_rest) if sem_rest else 19
        faltam = sum(1 for j in d["jogos_restantes"] if j["semana"] == aberta)
        feitos = n_semana.get(aberta, faltam) - faltam
        d["semana_base"] = f"{aberta - 1}ª completa" + (f" + {feitos} jogo(s) da {aberta}ª" if feitos > 0 else "")
        d["data_base"] = f"{agora:%d/%m/%Y}"
        d["nota_base"] = (f"placares atualizados automaticamente em {agora:%d/%m/%Y} pelo placar da ESPN; "
                          f"últimos incluídos: " + "; ".join(f"{j['visitante']} {pv} x {pm} {j['mandante']} (S{j['semana']})"
                                                             for j, pm, pv in novos))
        uma = [f"{j['visitante']} {pv} x {pm} {j['mandante']}" for j, pm, pv in novos if j.get("conferido")]
        if uma:
            d["nota_base"] += "; conferidos em uma fonte só: " + ", ".join(uma)
        d["fonte"] = ("ESPN e TheSportsDB (placares conferidos nas duas fontes, atualização automática no GitHub); "
                      "linhas de aposta: DraftKings via ESPN")
    elif novos and not d["jogos_restantes"] and not mudou_po:
        d["semana_base"] = "temporada regular completa"; d["data_base"] = f"{agora:%d/%m/%Y}"
        d["nota_base"] = f"temporada regular completa, atualizada automaticamente em {agora:%d/%m/%Y}"
    print(f"Linhas de aposta: {len(linhas)} jogos")

    with tempfile.TemporaryDirectory() as out:
        t = json.loads(json.dumps(d))
        if prov:                                           # provisórios só na cópia usada na simulação
            for p_ in prov:
                aplica(t["times"], p_["mandante"], p_["visitante"], p_["pm"], p_["pv"])
            t["jogos_restantes"] = [j for j in t["jogos_restantes"] if (j["semana"], j["visitante"], j["mandante"]) not in chaves_prov]
            t["nota_base"] = t.get("nota_base", "") + "; placar provisório, aguardando a 2ª fonte: " + ", ".join(
                f"{p_['visitante']} {p_['pv']} x {p_['pm']} {p_['mandante']}" for p_ in prov)
        tmp = os.path.join(out, "dados.json")
        json.dump(t, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        subprocess.run([sys.executable, os.path.join(PASTA, "simula.py"), tmp, out] + ([a.sorteios] if a.sorteios else []), check=True)
        novo = json.load(open(os.path.join(out, "dados_atualizado.json"), encoding="utf-8"))
        d["historico_previsoes"] = novo.get("historico_previsoes", d.get("historico_previsoes", []))
        d["historico_chances"] = novo.get("historico_chances", d.get("historico_chances", []))
        json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        shutil.copy(os.path.join(out, "nfl_simulacao.html"), os.path.join(PASTA, "index.html"))
    print(f"Página atualizada: {len(novos)} jogo(s) novo(s), {len(prov)} provisório(s).")


if __name__ == "__main__":
    main()
