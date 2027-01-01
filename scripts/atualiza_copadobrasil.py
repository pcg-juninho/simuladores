#!/usr/bin/env python3
"""Atualiza o simulador da Copa do Brasil 2027 (copadobrasil/): horários, confrontos sorteados e placares (01/01/2027).

Fontes: ESPN (bra.copa_do_brazil) e TheSportsDB (2ª fonte do placar), com as regras de scripts/conferencia.py: duas fontes
concordam = definitivo; uma fonte = provisório e, depois de 6 horas, definitivo marcado; discordam = alerta.
A fase de cada confronto sai da situação dos dois clubes (quem passou sobe uma fase), não da data.
Nomes diferentes nas fontes: scripts/apelidos_copadobrasil.json.
Teste sem internet: --amostras PASTA (espn_AAAAMMDD.json e tsdb_AAAA-MM-DD.json).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PASTA = os.path.join(RAIZ, "copadobrasil")
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), PASTA]
from conferencia import alerta, decide  # noqa: E402
import simula as sim  # noqa: E402

DADOS = os.path.join(PASTA, "dados.json"); BRT = timezone(timedelta(hours=-3))
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/bra.copa_do_brazil/scoreboard?limit=100&dates={dia:%Y%m%d}"
TSDB = "https://www.thesportsdb.com/api/v1/json/123/eventsday.php?d={dia:%Y-%m-%d}&l=4725"
TSDB_FINAL = {"FT", "AET", "PEN", "AP", "Match Finished", "Final", "After Penalties", "After Extra Time"}


def norma(s):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()).strip()


def baixa(url, amostra):
    if amostra:
        return json.load(open(amostra, encoding="utf-8")) if os.path.exists(amostra) else {}
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
        return json.load(r)


def situacao(d):
    """{clube: fase em que ele está}; eliminado = 0. Placar provisório ainda não muda a fase de ninguém."""
    fase = {c["clube"]: c["fase"] for c in d["clubes"]}
    for f, L in sorted(sim.confrontos(d).items()):
        for c in L:
            if c["venc"] and not any(j.get("provisorio") for j in c["jogos"]):
                fase[c["venc"]] = f + 1; fase[c["a"] if c["venc"] == c["h"] else c["h"]] = 0
    return fase


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--amostras"); ap.add_argument("--sorteios", default="50000"); a = ap.parse_args()
    d = json.load(open(DADOS, encoding="utf-8")); antes = json.dumps(d, sort_keys=True, ensure_ascii=False)
    agora = datetime.fromisoformat(os.environ["AGORA_TESTE"]) if os.environ.get("AGORA_TESTE") else datetime.now(BRT)
    if d.get("encerrado"):
        print("Copa do Brasil encerrada."); return
    nomes = {norma(c["clube"]): c["clube"] for c in d["clubes"]}
    nomes.update({norma(k): v for k, v in json.load(open(os.path.join(RAIZ, "scripts", "apelidos_copadobrasil.json"), encoding="utf-8")).items()})
    hoje = agora.date(); dt = lambda j: datetime.strptime(j["data"], "%d/%m/%Y").date()
    aberto = lambda j: j.get("gm") is None or j.get("provisorio")
    # ---- ESPN: dos jogos atrasados até os próximos 9 dias, mais os dias dos jogos já marcados
    ini = min([hoje - timedelta(days=1)] + [dt(j) - timedelta(days=1) for j in d["jogos"] if aberto(j) and dt(j) < hoje])
    dias = sorted({ini + timedelta(days=k) for k in range((hoje - ini).days + 10)} | {dt(j) for j in d["jogos"] if aberto(j)})
    evs, falhas = [], 0
    for dia in dias:
        try:
            evs += baixa(ESPN.format(dia=dia), a.amostras and os.path.join(a.amostras, f"espn_{dia:%Y%m%d}.json")).get("events") or []
        except Exception as e:  # noqa: BLE001
            falhas += 1; print(f"AVISO: ESPN de {dia:%d/%m} indisponível ({e}).")
    if falhas == len(dias):
        sys.exit("ERRO: ESPN indisponível em todos os dias consultados.")
    print(f"ESPN: {len(evs)} jogo(s) em {len(dias)} dias.")
    estranhos, achados = set(), {}
    for ev in sorted(evs, key=lambda e: e["date"]):
        c = ev["competitions"][0]; lado = {t["homeAway"]: t for t in c["competitors"]}; n = {}
        for k in ("home", "away"):
            t = lado[k]["team"]; n[k] = nomes.get(norma(t.get("displayName"))) or nomes.get(norma(t.get("shortDisplayName")))
            if not n[k] and "tbd" not in norma(t.get("displayName")) and "winner" not in norma(t.get("displayName")): estranhos.add(t.get("displayName") or "?")
        h, v = n["home"], n["away"]
        if not h or not v: continue
        q = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(BRT); tp = ev["status"]["type"]
        if tp.get("name") in ("STATUS_POSTPONED", "STATUS_SUSPENDED", "STATUS_CANCELED"): continue
        j = next((x for x in d["jogos"] if (x["mandante"], x["visitante"]) == (h, v) and abs((dt(x) - q.date()).days) <= 75), None)
        if j is None:
            fs = situacao(d); f = fs[h]
            if not f or f != fs[v]:
                print(f"Ignorado: {h} x {v} em {q:%d/%m} (fases {fs[h]} e {fs[v]})."); continue
            ida = next((x for x in d["jogos"] if x["fase"] == f and (x["mandante"], x["visitante"]) == (v, h)), None)
            j = dict(fase=f, perna=2 if ida else 1, data=f"{q:%d/%m/%Y}", inicio="", mandante=h, visitante=v, gm=None, gv=None); d["jogos"].append(j)
            print(f"Confronto novo: {f}ª fase, {h} x {v}, {q:%d/%m/%Y}")
        if aberto(j):
            j.update(data=f"{q:%d/%m/%Y}", inicio=f"{q:%Y-%m-%dT%H:%M}" if c.get("timeValid", True) else "")
            if tp.get("completed") and tp.get("state") == "post":
                pm, pv = lado["home"].get("shootoutScore"), lado["away"].get("shootoutScore")
                achados[id(j)] = (j, (int(lado["home"]["score"]), int(lado["away"]["score"])), (int(pm), int(pv)) if pm is not None and pv is not None and int(pm) != int(pv) else None,
                                  h if lado["home"].get("winner") else v if lado["away"].get("winner") else None)
    if estranhos:
        alerta("Copa do Brasil: times que não reconheci (adicione em scripts/apelidos_copadobrasil.json): " + ", ".join(sorted(estranhos)))
    # ---- 2ª fonte e conferência
    ts = {}
    for dia in sorted({(datetime.fromisoformat(j["inicio"]) + timedelta(hours=3)).date() if j["inicio"] else dt(j) for j, *_ in achados.values()}):
        try:
            if not a.amostras: time.sleep(2)
            for e in baixa(TSDB.format(dia=dia), a.amostras and os.path.join(a.amostras, f"tsdb_{dia:%Y-%m-%d}.json")).get("events") or []:
                if e.get("strStatus") in TSDB_FINAL and e.get("intHomeScore") not in (None, "") and e.get("intAwayScore") not in (None, ""):
                    ts[(nomes.get(norma(e.get("strHomeTeam"))), nomes.get(norma(e.get("strAwayTeam"))), dia)] = (int(e["intHomeScore"]), int(e["intAwayScore"]))
        except Exception as e:  # noqa: BLE001
            print(f"AVISO: TheSportsDB indisponível em {dia} ({e}).")
    for j, placar, pen, venc in achados.values():
        h, v = j["mandante"], j["visitante"]; seg = next((p for (x, y, q), p in ts.items() if ((x, y) == (h, v) or (x == h and y is None) or (x is None and y == v))   # um nome só basta: cada clube joga uma vez por dia
                                                         and abs((q - dt(j)).days) <= 1), None)
        sit, p, obs = decide(d, f"{j['fase']}|{j['perna']}|{h}|{v}", {"ESPN": placar, "TheSportsDB": seg}, agora); j.pop("provisorio", None)
        print(f"{h} {placar[0]} x {placar[1]} {v}: {sit} {obs}")
        if sit == "conflito":
            j.update(gm=None, gv=None); alerta(f"Copa do Brasil: placares diferentes para {h} x {v} ({obs}); o jogo ficou de fora até conferir."); continue
        j["gm"], j["gv"] = p
        if pen: j["pen_m"], j["pen_v"] = pen
        if venc: j["vencedor"] = venc
        if sit == "espera": j["provisorio"] = obs
        if sit == "uma_fonte": j["conferido"] = f"uma fonte só ({obs})"
    for f, L in sim.confrontos(d).items():               # empate no placar sem informação de pênaltis: ninguém passa até alguém conferir
        for c in L:
            if c["venc"] is None and len(c["jogos"]) == sim.PERNAS[f] and all(j.get("gm") is not None for j in c["jogos"]):
                alerta(f"Copa do Brasil: {c['h']} x {c['a']} empatou e a fonte não disse quem passou nos pênaltis. Preencha pen_m e pen_v no dados.json.")
    feitos = [j for j in d["jogos"] if j.get("gm") is not None]
    if json.dumps(d, sort_keys=True, ensure_ascii=False) == antes and os.environ.get("GITHUB_EVENT_NAME") not in ("push", "workflow_dispatch"):
        print("Nada novo."); return
    d["data_base"] = f"{agora:%d/%m/%Y}"; prov = [j for j in feitos if j.get("provisorio")]
    d["nota_base"] = (f"{len(feitos)} de 157 jogos disputados" + (f"; {len(prov)} placar(es) provisório(s), aguardando a 2ª fonte" if prov else "")) if feitos else "nenhum jogo disputado ainda"
    fin = sim.confrontos(d).get(9)
    if fin and fin[0]["venc"] and not prov: d["encerrado"] = True
    with tempfile.TemporaryDirectory() as out:
        arq = os.path.join(out, "dados.json"); json.dump(d, open(arq, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        subprocess.run([sys.executable, os.path.join(PASTA, "simula.py"), arq, out, a.sorteios], check=True)
        shutil.copy(arq, DADOS); shutil.copy(os.path.join(out, "index.html"), os.path.join(PASTA, "index.html"))


if __name__ == "__main__":
    main()
