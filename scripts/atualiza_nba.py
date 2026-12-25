#!/usr/bin/env python3
"""Atualiza o simulador da NBA (pasta nba/) — criado em 14/12/2026.

Roda no GitHub Actions (.github/workflows/atualiza-nba.yml) e no computador:  python3 scripts/atualiza_nba.py

O que faz:
1. Baixa da ESPN o calendário completo da temporada regular de cada um dos 30 times (datas e placares).
2. Jogos encerrados ainda não gravados: confere o placar também no TheSportsDB (jogos do dia); com as duas fontes
   iguais, grava; com uma só, entra como PROVISÓRIO na simulação e vira definitivo depois de 6 horas (mesma regra
   dos outros simuladores, scripts/conferencia.py).
3. Linhas de aposta (spread da DraftKings, via placar da ESPN) dos jogos de hoje e dos próximos 2 dias.
4. Roda nba/simula.py e copia a página para nba/index.html.

Para testar sem internet: --pasta-amostras PASTA (times.json, sched_ID.json, sb_AAAAMMDD.json, tsdb_AAAA-MM-DD.json).
"""
import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from conferencia import alerta, decide  # noqa: E402
from atualiza_nfl import spread_mandante  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "nba")
DADOS = os.path.join(PASTA, "dados.json")
TEMPORADA = 2027                                   # temporada 2026-27 na ESPN
BRT = timezone(timedelta(hours=-3))
ESPN_TIMES = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams"
ESPN_SCHED = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{id}/schedule?season={ano}&seasontype=2"
ESPN_SB = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={dia}"
ESPN_PO = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20270412-20270630&limit=1000"
INICIO_PO = "2027-04-12"                            # play-in de 13 a 16/04/2027; playoffs a partir de 17/04/2027 (NBA.com)
TSDB_DIA = "https://www.thesportsdb.com/api/v1/json/123/eventsday.php?d={dia}&l=4387"
TSDB_FINAL = {"FT", "AOT", "OT", "Match Finished", "Final", "FT/OT", "After Over Time"}
TIMES = {
    "Boston Celtics": ("East", "Atlântico"), "Brooklyn Nets": ("East", "Atlântico"), "New York Knicks": ("East", "Atlântico"),
    "Philadelphia 76ers": ("East", "Atlântico"), "Toronto Raptors": ("East", "Atlântico"),
    "Chicago Bulls": ("East", "Central"), "Cleveland Cavaliers": ("East", "Central"), "Detroit Pistons": ("East", "Central"),
    "Indiana Pacers": ("East", "Central"), "Milwaukee Bucks": ("East", "Central"),
    "Atlanta Hawks": ("East", "Sudeste"), "Charlotte Hornets": ("East", "Sudeste"), "Miami Heat": ("East", "Sudeste"),
    "Orlando Magic": ("East", "Sudeste"), "Washington Wizards": ("East", "Sudeste"),
    "Denver Nuggets": ("West", "Noroeste"), "Minnesota Timberwolves": ("West", "Noroeste"), "Oklahoma City Thunder": ("West", "Noroeste"),
    "Portland Trail Blazers": ("West", "Noroeste"), "Utah Jazz": ("West", "Noroeste"),
    "Golden State Warriors": ("West", "Pacífico"), "LA Clippers": ("West", "Pacífico"), "Los Angeles Lakers": ("West", "Pacífico"),
    "Phoenix Suns": ("West", "Pacífico"), "Sacramento Kings": ("West", "Pacífico"),
    "Dallas Mavericks": ("West", "Sudoeste"), "Houston Rockets": ("West", "Sudoeste"), "Memphis Grizzlies": ("West", "Sudoeste"),
    "New Orleans Pelicans": ("West", "Sudoeste"), "San Antonio Spurs": ("West", "Sudoeste"),
}
APELIDOS = {"Los Angeles Clippers": "LA Clippers", "L.A. Clippers": "LA Clippers", "LA Lakers": "Los Angeles Lakers",
            "Philadelphia Sixers": "Philadelphia 76ers"}


def nome(n):
    n = APELIDOS.get(n, n)
    return n if n in TIMES else None


def baixa(url, amostra=None):
    if amostra is not None:
        return json.load(open(amostra, encoding="utf-8")) if os.path.exists(amostra) else {}
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def placar(c):
    s = c.get("score")
    if isinstance(s, dict):
        s = s.get("value", s.get("displayValue"))
    try:
        return int(float(s))
    except (TypeError, ValueError):
        return None


def calendario(am):
    """{id: jogo} de toda a temporada regular, com placar da ESPN nos encerrados."""
    times = baixa(ESPN_TIMES, os.path.join(am, "times.json") if am else None)
    ids = [x["team"]["id"] for x in times["sports"][0]["leagues"][0]["teams"]]
    jogos, desconhecidos = {}, set()
    for tid in ids:
        try:
            sch = baixa(ESPN_SCHED.format(id=tid, ano=TEMPORADA), os.path.join(am, f"sched_{tid}.json") if am else None)
        except Exception as e:  # noqa: BLE001
            print(f"AVISO: calendário do time {tid} indisponível ({e}).")
            continue
        for ev in sch.get("events", []):
            if ev["id"] in jogos:
                continue
            c = ev["competitions"][0]
            notas = " ".join((x.get("headline") or "") for x in (c.get("notes") or []))
            if "Cup" in notas and ("Championship" in notas or "Final" in notas):
                continue                                  # final da NBA Cup não conta na classificação
            lado = {x["homeAway"]: x for x in c["competitors"]}
            h, a = nome(lado["home"]["team"]["displayName"]), nome(lado["away"]["team"]["displayName"])
            if h is None or a is None:
                desconhecidos.update(x["team"]["displayName"] for x in lado.values() if nome(x["team"]["displayName"]) is None)
                continue
            q = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(BRT)
            st = (c.get("status") or ev.get("status") or {}).get("type", {})
            fim = bool(st.get("completed")) and str(st.get("name", "")).startswith("STATUS_FINAL")
            jogos[ev["id"]] = dict(id=ev["id"], data=f"{q:%d/%m/%Y}", inicio=f"{q:%Y-%m-%dT%H:%M}", mandante=h, visitante=a,
                                   espn=(placar(lado["home"]), placar(lado["away"])) if fim else None,
                                   adiado=str(st.get("name", "")) in ("STATUS_POSTPONED", "STATUS_CANCELED"))
    if desconhecidos:
        alerta("NBA: times da ESPN que não reconheci (acrescente em APELIDOS no scripts/atualiza_nba.py): " + ", ".join(sorted(desconhecidos)))
    return jogos


def calendario_playoffs(am):
    """{id: jogo} do play-in (fase "playin") e dos playoffs (fase "po") na ESPN."""
    sb = baixa(ESPN_PO, os.path.join(am, "po.json") if am else None)
    jogos = {}
    for ev in sb.get("events", []):
        c = ev["competitions"][0]
        lado = {x["homeAway"]: x for x in c["competitors"]}
        h, a = nome(lado["home"]["team"]["displayName"]), nome(lado["away"]["team"]["displayName"])
        if h is None or a is None:
            continue                                      # time a definir
        q = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(BRT)
        tipo = (ev.get("season") or {}).get("type")
        fase = "playin" if tipo == 5 or (tipo is None and f"{q:%Y-%m-%d}" <= "2027-04-16") else "po"
        st = (c.get("status") or ev.get("status") or {}).get("type", {})
        fim = bool(st.get("completed")) and str(st.get("name", "")).startswith("STATUS_FINAL")
        jogos[ev["id"]] = dict(id=ev["id"], data=f"{q:%d/%m/%Y}", inicio=f"{q:%Y-%m-%dT%H:%M}", mandante=h, visitante=a, fase=fase,
                               espn=(placar(lado["home"]), placar(lado["away"])) if fim else None, adiado=False)
    return jogos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta-amostras")
    ap.add_argument("--sorteios", default=None)
    a = ap.parse_args()
    am = a.pasta_amostras
    agora = datetime.fromisoformat(os.environ["AGORA_TESTE"]) if os.environ.get("AGORA_TESTE") else datetime.now(BRT)
    d = json.load(open(DADOS, encoding="utf-8")) if os.path.exists(DADOS) else {}
    d.setdefault("times", {t: dict(conf=c, div=dv) for t, (c, dv) in TIMES.items()})
    d.setdefault("jogos", []); d.setdefault("historico_previsoes", [])
    antes = json.dumps([d["jogos"], d.get("provisorios", []), d.get("playoffs")], sort_keys=True, ensure_ascii=False)
    estado = json.dumps(d.get("conferencia", {}), sort_keys=True)

    cal = calendario(am)
    if not cal:
        print("Calendário indisponível na ESPN. Nada a fazer."); return
    if f"{agora:%Y-%m-%d}" >= INICIO_PO:                 # modo playoffs: jogos do play-in e dos playoffs
        try:
            cal.update(calendario_playoffs(am))
        except Exception as e:  # noqa: BLE001
            print(f"AVISO: playoffs da ESPN indisponíveis ({e}).")
    velhos = {j["id"]: j for j in d["jogos"] + (d.get("playoffs") or {}).get("jogos", [])}
    # segunda fonte: TheSportsDB, só nos dias com jogo encerrado ainda não gravado
    pend = [g for g in cal.values() if g["espn"] and ((velhos.get(g["id"]) or {}).get("pm") is None
                                                      or (velhos.get(g["id"]) or {}).get("provisorio"))]
    dias = sorted({(datetime.fromisoformat(g["inicio"]) + timedelta(days=k)).strftime("%Y-%m-%d") for g in pend for k in (-1, 0, 1)})
    tsdb = {}
    limite = (agora - timedelta(days=4)).strftime("%Y-%m-%d")
    for dia in [x for x in dias if x >= limite][-5:]:
        if am is None:
            import time; time.sleep(2)                    # o TheSportsDB limita pedidos seguidos (erro 429)
        try:
            evs = baixa(TSDB_DIA.format(dia=dia), os.path.join(am, f"tsdb_{dia}.json") if am else None).get("events") or []
            print(f"TheSportsDB {dia}: {len(evs)} jogo(s); exemplo: {[(e.get('strHomeTeam'), e.get('strStatus')) for e in evs[:2]]}")
            for ev in evs:
                h, v = nome(ev.get("strHomeTeam") or ""), nome(ev.get("strAwayTeam") or "")
                if h and v and ev.get("strStatus") in TSDB_FINAL and ev.get("intHomeScore") not in (None, "") and ev.get("intAwayScore") not in (None, ""):
                    tsdb[(h, v, dia)] = (int(ev["intHomeScore"]), int(ev["intAwayScore"]))
        except Exception as e:  # noqa: BLE001
            print(f"AVISO: TheSportsDB indisponível em {dia} ({e}).")

    novos, prov, jogos = [], [], []
    hist = {str(h.get("id")): h for h in d["historico_previsoes"]}
    for gid, g in sorted(cal.items(), key=lambda kv: kv[1]["inicio"]):
        v_ = velhos.get(gid) or {}
        j = dict(id=gid, data=g["data"], inicio=g["inicio"], mandante=g["mandante"], visitante=g["visitante"], pm=None, pv=None)
        if g.get("fase"):
            j["fase"] = g["fase"]
        if v_.get("pm") is not None and not v_.get("provisorio"):
            j.update(pm=v_["pm"], pv=v_["pv"]); j.update({k: v_[k] for k in ("conferido",) if k in v_})
        elif g["espn"] and datetime.fromisoformat(g["inicio"]).replace(tzinfo=BRT) < agora - timedelta(days=3):
            # jogo antigo (carga inicial da temporada): entra direto pelo placar da ESPN
            j.update(pm=g["espn"][0], pv=g["espn"][1], conferido="ESPN (carga inicial)")
        elif g["espn"]:
            dia_et = (datetime.fromisoformat(g["inicio"]) - timedelta(hours=2)).strftime("%Y-%m-%d")
            dia_utc = (datetime.fromisoformat(g["inicio"]) + timedelta(hours=3)).strftime("%Y-%m-%d")   # o TheSportsDB usa a data UTC
            t2 = next((tsdb[k] for k in ((g["mandante"], g["visitante"], dd) for dd in (dia_utc, dia_et, g["inicio"][:10])) if k in tsdb), None)
            sit, pl, obs = decide(d, f"NBA|{gid}", {"ESPN": g["espn"], "TheSportsDB": t2}, agora)
            if sit in ("ok", "uma_fonte", "espera"):
                j.update(pm=pl[0], pv=pl[1])
                if sit == "uma_fonte":
                    j["conferido"] = f"uma fonte só ({obs})"
                if sit == "espera":
                    j["provisorio"] = obs; prov.append(j)
                else:
                    novos.append(j)
                    h = hist.get(gid)
                    if h is not None and h.get("resultado") is None:
                        h["resultado"] = 1 if pl[0] > pl[1] else 0
            elif sit == "conflito":
                alerta(f"NBA: placares diferentes para {g['visitante']} @ {g['mandante']} ({obs}); o jogo ficou de fora até conferir.")
        jogos.append(j)
    d["jogos"] = [j for j in jogos if not j.get("fase")]
    if any(j.get("fase") for j in jogos):
        d["playoffs"] = dict(jogos=[j for j in jogos if j.get("fase")])
    d["provisorios"] = [dict(id=j["id"], mandante=j["mandante"], visitante=j["visitante"], pm=j["pm"], pv=j["pv"]) for j in prov]
    for j in novos:
        print(f"+ {j['data']}: {j['visitante']} {j['pv']} x {j['pm']} {j['mandante']}" + (f" [{j['conferido']}]" if j.get("conferido") else ""))

    # linhas de aposta: hoje e próximos 2 dias
    linhas = []
    for k in range(0, 3):
        dia = (agora + timedelta(days=k)).strftime("%Y%m%d")
        try:
            sb = baixa(ESPN_SB.format(dia=dia), os.path.join(am, f"sb_{dia}.json") if am else None)
        except Exception as e:  # noqa: BLE001
            print(f"AVISO: placar da ESPN de {dia} indisponível ({e})."); continue
        for ev in sb.get("events", []):
            c = ev["competitions"][0]
            if (ev.get("status") or {}).get("type", {}).get("state") != "pre":
                continue
            lado = {x["homeAway"]: x for x in c["competitors"]}
            h, v = nome(lado["home"]["team"]["displayName"]), nome(lado["away"]["team"]["displayName"])
            sp, provd = spread_mandante(c.get("odds"))
            if h and v and sp is not None:
                q = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(BRT)
                linhas.append(dict(mandante=h, visitante=v, inicio=f"{q:%Y-%m-%dT%H:%M}", spread_mandante=sp, fonte=f"{provd} via ESPN, {agora:%d/%m}"))
    ck = lambda x: (x["mandante"], x["visitante"], x["spread_mandante"])
    mudou_linha = sorted(map(ck, linhas)) != sorted(map(ck, (d.get("linhas_mercado") or {}).get("jogos", [])))
    if mudou_linha:
        d["linhas_mercado"] = dict(fonte=f"DraftKings via ESPN, consultado em {agora:%d/%m/%Y %H:%M} (Brasília)" if linhas else "",
                                   jogos=linhas)
    mudou = json.dumps([d["jogos"], d["provisorios"], d.get("playoffs")], sort_keys=True, ensure_ascii=False) != antes
    # mudança no código ou execução manual: refaz a página mesmo sem dado novo (25/12/2026)
    if not (mudou or mudou_linha or os.environ.get("GITHUB_EVENT_NAME") in ("push", "workflow_dispatch")) and os.path.exists(os.path.join(PASTA, "index.html")):
        print("Nada novo.")
        if json.dumps(d.get("conferencia", {}), sort_keys=True) != estado:
            json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return
    feitos = sum(1 for j in jogos if j["pm"] is not None and not j.get("provisorio"))
    d["data_base"] = f"{agora:%d/%m/%Y}"
    d["nota_base"] = ""
    if prov:
        d["nota_base"] = f"{len(prov)} placar(es) provisório(s), aguardando a 2ª fonte"
    d["fonte"] = f"ESPN e TheSportsDB (placares conferidos nas duas fontes); {feitos} jogos gravados"
    json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with tempfile.TemporaryDirectory() as out:
        arq = os.path.join(out, "dados.json"); shutil.copy(DADOS, arq)
        subprocess.run([sys.executable, os.path.join(PASTA, "simula.py"), arq, out] + ([a.sorteios] if a.sorteios else []), check=True)
        t = json.load(open(arq, encoding="utf-8"))
        prov_ids = {j["id"] for j in prov}
        d["historico_previsoes"] = [h for h in t.get("historico_previsoes", [])]
        for h in d["historico_previsoes"]:
            if str(h.get("id")) in prov_ids:
                h["resultado"] = None
        json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        shutil.copy(os.path.join(out, "nba_simulacao.html"), os.path.join(PASTA, "index.html"))
    print(f"Página atualizada: {len(novos)} jogo(s) novo(s), {len(prov)} provisório(s), {len(linhas)} linha(s).")


if __name__ == "__main__":
    main()
