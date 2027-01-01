#!/usr/bin/env python3
"""Atualiza o simulador do college football (cfb/): placares, horários, linhas e campanhas (01/01/2027).

Roda no GitHub Actions (.github/workflows/atualiza-cfb.yml):  python3 scripts/atualiza_cfb.py
Fontes: placar público da ESPN (placar, horário, linha da DraftKings, campanha) e TheSportsDB (2ª fonte do placar).
Regras de conferência iguais às dos outros simuladores (scripts/conferencia.py): duas fontes concordam = definitivo;
uma fonte = provisório na página e, depois de 6 horas, definitivo marcado como "uma fonte só"; discordam = alerta.
Os times são casados pelo espn_id. As semifinais e a final ganham os times sozinhas, com os resultados definitivos.
Teste sem internet: --pasta-amostras PASTA (espn.json e tsdb_AAAA-MM-DD.json).
"""
import argparse
import importlib.util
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
from atualiza_nfl import spread_mandante  # noqa: E402
from conferencia import alerta, decide  # noqa: E402

PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cfb")
DADOS = os.path.join(PASTA, "dados.json")
ESPN = "https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?groups=80&limit=300&dates={dia}"
TSDB = "https://www.thesportsdb.com/api/v1/json/123/eventsday.php?d={dia}&l=4479"
TSDB_FINAL = {"FT", "AOT", "AET", "OT", "Match Finished", "Final", "FT/OT"}
BRT = timezone(timedelta(hours=-3))


def baixa(url, amostra=None):
    if amostra is not None:
        return json.load(open(amostra, encoding="utf-8")) if os.path.exists(amostra) else {}
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
        return json.load(r)


def norma(s):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()).strip()


def campanha(t, tipos):
    for r in t.get("records") or []:
        if r.get("type") in tipos or r.get("name") in tipos:
            m = re.match(r"(\d+)-(\d+)$", r.get("summary") or "")
            if m:
                return int(m[1]), int(m[2])
    return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--pasta-amostras"); a = ap.parse_args(); am = a.pasta_amostras
    spec = importlib.util.spec_from_file_location("cfb_simula", os.path.join(PASTA, "simula.py")); sim = importlib.util.module_from_spec(spec); spec.loader.exec_module(sim)
    d = json.load(open(DADOS, encoding="utf-8")); T = d["times"]; antes = json.dumps(d, sort_keys=True, ensure_ascii=False)
    agora = datetime.fromisoformat(os.environ["AGORA_TESTE"]) if os.environ.get("AGORA_TESTE") else datetime.now(BRT)
    por_id = {str(x["espn_id"]): t for t, x in T.items()}
    sim.preenche(d)
    jogos = d["chave"] + d["bowls"]; pend = [j for j in jogos if j.get("pm") is None]
    if not pend:
        d["encerrado"] = True; json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("Temporada encerrada."); return
    # um dia por vez (data dos EUA = Brasília − 2h), só os dias com jogo em aberto
    eventos, falhas = [], []
    for dia in sorted({f"{datetime.fromisoformat(j['inicio']) - timedelta(hours=2):%Y%m%d}" for j in pend}) if not am else ["amostra"]:
        try:
            eventos += baixa(ESPN.format(dia=dia), os.path.join(am, "espn.json") if am else None).get("events") or []
        except Exception as e:  # noqa: BLE001
            falhas.append(f"{dia}: {e}")
    if falhas:
        alerta("College football: a ESPN falhou em " + "; ".join(falhas))
    print(f"ESPN: {len(eventos)} jogos")
    if not eventos:
        alerta("College football: a ESPN não devolveu nenhum jogo no período.")

    def processa(pend):
        achou = {}
        for ev in eventos:
            c = ev["competitions"][0]; lado = {t["homeAway"]: t for t in c["competitors"]}
            h, v = (por_id.get(str(lado[k]["team"].get("id"))) for k in ("home", "away"))
            for t, k in ((h, "home"), (v, "away")):
                r = campanha(lado[k], ("total", "overall"))
                if t and r and sum(r) > T[t]["W"] + T[t]["L"]:
                    T[t]["W"], T[t]["L"] = r
            for j in pend:
                if not h or not v or {j["mandante"], j["visitante"]} != {h, v}:
                    continue
                inv = j["mandante"] != h; st = ev["status"]["type"]
                if ev.get("date"):
                    j["inicio"] = f"{datetime.fromisoformat(ev['date'].replace('Z', '+00:00')).astimezone(BRT):%Y-%m-%dT%H:%M}"
                if st.get("completed") and st.get("name", "").startswith("STATUS_FINAL"):
                    p = (int(lado["home"]["score"]), int(lado["away"]["score"]))
                    nomes = {j["mandante"]: norma(lado["away" if inv else "home"]["team"].get("displayName")),
                             j["visitante"]: norma(lado["home" if inv else "away"]["team"].get("displayName"))}
                    achou[j["id"]] = (p[::-1] if inv else p, nomes)
                elif st.get("state") == "pre":
                    sp, prov = spread_mandante(c.get("odds"))
                    if sp is not None:
                        sp = -sp if inv and sp else sp
                        if sp != j.get("spread") or "ESPN" not in (j.get("fonte_linha") or ""):
                            j["spread"] = sp; j["fonte_linha"] = f"{prov} via ESPN, {agora:%d/%m/%Y}"
        cache, novos, prov = {}, 0, {}
        for j in pend:
            if j["id"] not in achou:
                continue
            placar, nomes = achou[j["id"]]; ini = datetime.fromisoformat(j["inicio"]); seg = None
            for dia in {f"{ini + timedelta(hours=k):%Y-%m-%d}" for k in (0, 3)}:          # TheSportsDB usa o dia em UTC
                if dia not in cache:
                    try:
                        cache[dia] = baixa(TSDB.format(dia=dia), os.path.join(am, f"tsdb_{dia}.json") if am else None).get("events") or []
                    except Exception as e:  # noqa: BLE001
                        print(f"AVISO: TheSportsDB indisponível em {dia} ({e})."); cache[dia] = []
                    print(f"TheSportsDB {dia}: {len(cache[dia])} jogos")
                for e in cache[dia]:
                    eh = lambda nome, t: norma(nome) in (nomes[t], norma(t))                # noqa: E731
                    if e.get("strStatus") not in TSDB_FINAL or e.get("intHomeScore") in (None, "") or e.get("intAwayScore") in (None, ""):
                        continue
                    p = (int(e["intHomeScore"]), int(e["intAwayScore"]))
                    if eh(e.get("strHomeTeam"), j["mandante"]) and eh(e.get("strAwayTeam"), j["visitante"]): seg = p
                    elif eh(e.get("strHomeTeam"), j["visitante"]) and eh(e.get("strAwayTeam"), j["mandante"]): seg = p[::-1]
            sit, p, obs = decide(d, j["id"], {"ESPN": placar, "TheSportsDB": seg}, agora)
            print(f"{j['nome']}: {j['mandante']} {placar[0]} x {placar[1]} {j['visitante']} -> {sit} {obs}")
            if sit in ("ok", "uma_fonte"):
                j["pm"], j["pv"] = p; novos += 1
                if sit == "uma_fonte": j["conferido"] = f"uma fonte só ({obs})"
            elif sit == "espera":
                prov[j["id"]] = (p, obs)
            elif sit == "conflito":
                alerta(f"College football: placares diferentes para {j['mandante']} x {j['visitante']} ({obs}); o jogo ficou de fora até conferir.")
        return novos, prov

    novos, prov = processa(pend)
    if novos:                                            # semifinal/final recém-definida: já pega linha e horário
        sim.preenche(d); ids = set(prov)
        n2, p2 = processa([j for j in jogos if j.get("pm") is None and j["id"] not in ids]); prov.update(p2); novos += n2
    d["encerrado"] = all(j.get("pm") is not None for j in jogos)
    d["provisorios"] = sorted(prov)
    if json.dumps(d, sort_keys=True, ensure_ascii=False) == antes and os.environ.get("GITHUB_EVENT_NAME") not in ("push", "workflow_dispatch"):
        print("Nada novo."); return
    d["data_base"] = f"{agora:%d/%m/%Y}"; d["nota_base"] = f"placares e linhas conferidos em {agora:%d/%m/%Y às %Hh%M}"
    lf = sorted({re.sub(r", \d\d/\d\d/\d{4}$", "", j["fonte_linha"]) for j in jogos if j.get("pm") is None and j.get("fonte_linha")})
    d["fonte"] = (f"placares e campanhas: ESPN, com conferência no TheSportsDB; ranking do comitê: ESPN; "
                  "força: SP+, SRS e FPI (cfb.thesportswire.net, semana 16)" + ("; linhas: " + " e ".join(lf) if lf else ""))
    with tempfile.TemporaryDirectory() as out:
        t = json.loads(json.dumps(d))                    # provisórios só na cópia usada na página
        for j in t["chave"] + t["bowls"]:
            if j["id"] in prov:
                (j["pm"], j["pv"]), j["provisorio"] = prov[j["id"]]
        tmp = os.path.join(out, "dados.json"); json.dump(t, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
        subprocess.run([sys.executable, os.path.join(PASTA, "simula.py"), tmp, out], check=True)
        json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        shutil.copy(os.path.join(out, "index.html"), os.path.join(PASTA, "index.html"))
    print(f"Página atualizada: {novos} placar(es) novo(s), {len(prov)} provisório(s).")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001 — a causa vai para a issue de alerta
        import traceback
        q = traceback.extract_tb(e.__traceback__)[-1]
        alerta(f"College football: {type(e).__name__}: {str(e)[:300]} ({os.path.basename(q.filename)}, linha {q.lineno}, {q.name})")
        raise
