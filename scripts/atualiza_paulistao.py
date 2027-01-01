#!/usr/bin/env python3
"""Atualiza o simulador do Paulistão Série A1 2027 (pasta paulistao/) — criado em 01/01/2027.

Roda no GitHub Actions (.github/workflows/atualiza-paulistao.yml) e no computador:  python3 scripts/atualiza_paulistao.py

A tabela da 1ª fase (64 jogos, FPF, 22/12/2026) já está no paulistao/dados.json. O football-data.org não tem o
Paulistão, então as duas fontes são a ESPN (bra.camp.paulista) e o TheSportsDB (liga 5767). O que o script faz:
1. ESPN, dia a dia (dos jogos atrasados até os próximos 9 dias): data e horário, placares e jogos do mata-mata.
2. Placar encerrado: confere no TheSportsDB. As duas iguais, grava; só uma, entra como PROVISÓRIO e vira definitivo depois
   de 6 horas; diferentes, fica de fora e abre alerta (mesma regra dos outros simuladores, scripts/conferencia.py).
3. Recalcula classificação, mandante, visitante e últimos 10 (completados com os 10 jogos de referência).
4. Cotações 1X2 dos próximos 7 dias (DraftKings, via ESPN), quando houver.
5. Mata-mata: quartas (21/02), semifinal (28/02) e final (prevista 07/03) entram sozinhas quando a ESPN publicar.
6. Escudos que faltam em paulistao/escudos: baixa do TheSportsDB.
7. Roda paulistao/simula.py e copia a página para paulistao/index.html.

Nomes diferentes nas fontes: acrescente em scripts/apelidos_paulistao.json.
Para testar sem internet: --amostras PASTA (ucl_AAAAMMDD.json e odds_ID.json da ESPN, tsdb_AAAA-MM-DD.json).
"""
import argparse
import copy
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atualiza_champions as AC  # noqa: E402  (busca na ESPN, cotações)
from atualiza_brasileirao import recalcula  # noqa: E402
from conferencia import alerta, decide  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "paulistao")
DADOS = os.path.join(PASTA, "dados.json")
MAPA = os.path.join(PASTA, "escudos", "escudos.json")
APELIDOS = os.path.join(RAIZ, "scripts", "apelidos_paulistao.json")
BRT = timezone(timedelta(hours=-3))
AC.ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/bra.camp.paulista/scoreboard?dates={dia}"
AC.ESPN_ODDS = "https://sports.core.api.espn.com/v2/sports/soccer/leagues/bra.camp.paulista/events/{ev}/competitions/{comp}/odds"
TSDB = "https://www.thesportsdb.com/api/v1/json/123/"
TSDB_FINAL = {"FT", "AET", "PEN", "AP", "Match Finished", "Final", "After Penalties", "After Extra Time"}
FIM_FASE1 = date(2027, 2, 16)            # depois disso, par fora da tabela da 1ª fase é mata-mata


def nome(n, clubes, apelidos):
    """Só nomes exatos ou da lista de apelidos: vários clubes do Paulistão têm xarás (Botafogo, Juventus, Guarani...)."""
    return apelidos.get(n) or (n if n in clubes else None)


def fase_ko(dia, slug, d):
    s = (slug or "").lower()
    if "quarter" in s: return "quartas"
    if "semi" in s: return "semi"
    if "final" in s: return "final"
    js = d["mata_mata"]["jogos"]; n = lambda f: sum(j["fase"] == f for j in js)
    return "quartas" if n("quartas") < 4 and dia < date(2027, 2, 26) else "semi" if n("semi") < 2 and dia < date(2027, 3, 4) else "final"


def le_espn(dias, clubes, apelidos, amostras):
    """{(mandante, visitante, dia): jogo} com o que a ESPN publica em cada dia."""
    out, desconhecidos, falhas = {}, set(), 0
    for dia in dias:
        try:
            sb = AC.placar_espn_dia(dia, amostras)
        except Exception as e:  # noqa: BLE001
            falhas += 1; print(f"AVISO: ESPN de {dia:%d/%m} indisponível ({e})."); continue
        for ev in sb.get("events", []):
            c = ev["competitions"][0]; lado = {t["homeAway"]: t for t in c["competitors"]}
            nm = {k: lado[k]["team"].get("displayName") or "" for k in ("home", "away")}
            h, v = (nome(nm[k], clubes, apelidos) or nome(lado[k]["team"].get("shortDisplayName"), clubes, apelidos) for k in ("home", "away"))
            if not h or not v:
                desconhecidos.update(nm[k] for k, x in (("home", h), ("away", v)) if not x); continue
            q = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(BRT); tp = ev["status"]["type"]
            fim = bool(tp.get("completed")) and tp.get("state") == "post"
            j = dict(mandante=h, visitante=v, dia=q.date(), data=f"{q:%d/%m/%Y}", inicio=f"{q:%Y-%m-%dT%H:%M}" if c.get("timeValid", True) else "",
                     pre=tp.get("state") == "pre", adiado=tp.get("name") in ("STATUS_POSTPONED", "STATUS_SUSPENDED", "STATUS_CANCELED"),
                     slug=(ev.get("season") or {}).get("slug"), placar=None)
            if fim and not j["adiado"]:
                j["placar"] = (int(lado["home"]["score"]), int(lado["away"]["score"]))
                pm, pv = lado["home"].get("shootoutScore"), lado["away"].get("shootoutScore")
                if pm is not None and pv is not None and int(pm) != int(pv):
                    j["pen"] = (int(pm), int(pv))
                j["venc"] = h if lado["home"].get("winner") else v if lado["away"].get("winner") else None
            out[(h, v, q.date())] = j
    if dias and falhas == len(dias):
        sys.exit("ERRO: ESPN indisponível em todos os dias consultados.")
    nossos = [x for x in desconhecidos if x and x.upper() not in ("TBD", "A DEFINIR") and "winner" not in x.lower() and "seed" not in x.lower()]
    if nossos:
        alerta("Paulistão: times que não reconheci (adicione em scripts/apelidos_paulistao.json): " + ", ".join(sorted(nossos)))
    return list(out.values())


def le_tsdb(dias, clubes, apelidos, amostras):
    """{(mandante, visitante): (placar, dia)} dos jogos encerrados no TheSportsDB."""
    res = {}
    for dia in sorted(dias)[-12:]:
        try:
            if amostras:
                arq = os.path.join(amostras, f"tsdb_{dia:%Y-%m-%d}.json"); r = json.load(open(arq)) if os.path.exists(arq) else {}
            else:
                time.sleep(2)                                   # o TheSportsDB limita pedidos seguidos
                r = AC.baixa_json(f"{TSDB}eventsday.php?d={dia:%Y-%m-%d}&l=5767")
        except Exception as e:  # noqa: BLE001
            print(f"AVISO: TheSportsDB indisponível em {dia} ({e})."); continue
        evs = r.get("events") or []
        print(f"TheSportsDB {dia}: {len(evs)} jogo(s).")
        for ev in evs:
            h, v = nome(ev.get("strHomeTeam"), clubes, apelidos), nome(ev.get("strAwayTeam"), clubes, apelidos)
            if not h or not v:
                print(f"  nome não reconhecido no TheSportsDB: {ev.get('strHomeTeam')} x {ev.get('strAwayTeam')}"); continue
            if ev.get("strStatus") in TSDB_FINAL and ev.get("intHomeScore") not in (None, "") and ev.get("intAwayScore") not in (None, ""):
                res[(h, v)] = ((int(ev["intHomeScore"]), int(ev["intAwayScore"])), dia)
    return res


def escudos_que_faltam(clubes, apelidos):
    """Baixa do TheSportsDB os escudos que a ESPN não tem. Devolve True se entrou algum."""
    from baixa_escudos import baixa, grava_png, quadrado, slug
    from PIL import Image
    mapa = json.load(open(MAPA, encoding="utf-8")) if os.path.exists(MAPA) else {}
    mudou = False
    busca = {"Juventus": ["CA Juventus", "Juventus SP", "Clube Atletico Juventus"], "Primavera": ["EC Primavera"], "Noroeste": ["Noroeste", "EC Noroeste"]}
    for c in sorted(set(clubes) - set(mapa)):
        for termo in busca.get(c, [c]):
            try:
                time.sleep(2)
                r = AC.baixa_json(TSDB + "searchteams.php?t=" + termo.replace(" ", "%20"))
                t = next((t for t in r.get("teams") or [] if t.get("strBadge") and nome(t.get("strTeam"), clubes, apelidos) == c
                          and any("Paulista" in str(t.get(k) or "") for k in t if k.startswith("strLeague"))), None)
                if not t: continue
                im = Image.open(io.BytesIO(baixa(t["strBadge"])))
                grava_png(quadrado(im), os.path.join(PASTA, "escudos", slug(c) + ".png"))
                mapa[c] = f"escudos/{slug(c)}.png"; mudou = True; print(f"+ escudo: {c}"); break
            except Exception as e:  # noqa: BLE001
                print(f"AVISO: escudo de {c} não veio ({e}).")
    if mudou:
        json.dump(dict(sorted(mapa.items())), open(MAPA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return mudou


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--amostras", help="pasta com respostas salvas no lugar da internet (teste)")
    ap.add_argument("--sorteios", default=None)
    a = ap.parse_args()
    d = json.load(open(DADOS, encoding="utf-8"))
    if d.get("encerrado"):
        print("Paulistão encerrado: nada a atualizar."); return
    clubes = set(d["clubes"]); apelidos = json.load(open(APELIDOS, encoding="utf-8"))
    agora = datetime.fromisoformat(os.environ["AGORA_TESTE"]) if os.environ.get("AGORA_TESTE") else datetime.now(BRT)
    hoje = agora.date(); conf_antes = json.dumps(d.get("conferencia", {}), sort_keys=True)
    ko = d.setdefault("mata_mata", {}).setdefault("jogos", [])
    foto = lambda: json.dumps([d["jogos_restantes"], ko, d.get("provisorios", [])], sort_keys=True, ensure_ascii=False)
    antes = foto()
    pend = {(j["mandante"], j["visitante"]): j for j in d["jogos_restantes"]}
    dt = lambda j: datetime.strptime(j["data"], "%d/%m/%Y").date()

    # ---- 1. ESPN
    atrasados = [dt(j) for j in d["jogos_restantes"] + [x for x in ko if x.get("gm") is None or x.get("provisorio")] if j.get("data") and dt(j) < hoje]
    ini = min([hoje - timedelta(days=1)] + [x - timedelta(days=1) for x in atrasados])
    dias = [ini + timedelta(days=k) for k in range((hoje - ini).days + 10)]
    jogos = le_espn(dias, clubes, apelidos, a.amostras)
    if jogos:
        print(f"ESPN: {len(jogos)} jogo(s) entre {dias[0]:%d/%m} e {dias[-1]:%d/%m}.")
    feitos = {(r["mandante"], r["visitante"]) for r in d["resultados"]}
    espn1 = {}
    for j in sorted(jogos, key=lambda x: x["dia"]):
        k = (j["mandante"], j["visitante"])
        if k in pend and (j["slug"] in (None, "1st-phase", "first-phase", "regular-season") or j["dia"] <= FIM_FASE1):
            p = pend[k]
            if j["adiado"]: p["adiado"] = True
            elif p.pop("adiado", None): pass
            if j["pre"] and j["inicio"] and p.get("inicio") != j["inicio"]:
                print(f"Horário: {k[0]} x {k[1]}: {p.get('inicio') or p['data']} -> {j['inicio']}")
                p.update(data=j["data"], inicio=j["inicio"])
            if j["placar"]: espn1[k] = j["placar"]
        elif j["dia"] > FIM_FASE1 and not (k in feitos and "1st" in str(j["slug"])) and not d["jogos_restantes"]:
            x = next((y for y in ko if (y["mandante"], y["visitante"]) == k and abs((dt(y) - j["dia"]).days) <= 10), None)
            if x is None:
                x = dict(fase=fase_ko(j["dia"], j["slug"], d), mandante=k[0], visitante=k[1], gm=None, gv=None); ko.append(x)
                print(f"Mata-mata: {x['fase']} {k[0]} x {k[1]} em {j['data']}")
            if x.get("gm") is None or x.get("provisorio"):
                x.update(data=j["data"], inicio=j["inicio"] or x.get("inicio", "")); x["_espn"] = j
    # ---- 2. placares: segunda fonte e conferência
    def dia_utc(j):
        return (datetime.fromisoformat(j["inicio"]) + timedelta(hours=3)).date() if j.get("inicio") else dt(j)
    passados = {k: j for k, j in pend.items() if dt(j) <= hoje and not j.get("adiado")}
    ko_ab = [x for x in ko if (x.get("gm") is None or x.get("provisorio")) and dt(x) <= hoje]
    fora = {dia_utc(j) for j in [pend[k] for k in espn1] + [x for x in ko_ab if (x.get("_espn") or {}).get("placar")]
            + [j for j in passados.values() if j.get("inicio") and datetime.fromisoformat(j["inicio"]).replace(tzinfo=BRT) + timedelta(hours=2) < agora]}
    ts = le_tsdb(fora, clubes, apelidos, a.amostras) if fora else {}
    novos, prov = [], []
    for k, j in passados.items():
        t2 = ts.get(k); sit, placar, obs = decide(d, f"{k[0]}|{k[1]}", {"ESPN": espn1.get(k), "TheSportsDB": t2[0] if t2 else None}, agora)
        if sit in ("ok", "uma_fonte", "espera"):
            r = dict(rodada=j["rodada"], data=j["data"], inicio=j["inicio"], mandante=k[0], visitante=k[1], gm=placar[0], gv=placar[1])
            if sit == "espera": r["provisorio"] = obs; prov.append(r)
            else:
                if sit == "uma_fonte": r["conferido"] = f"uma fonte só ({obs})"
                novos.append(r)
        elif sit == "conflito":
            alerta(f"Paulistão: placares diferentes para {k[0]} x {k[1]} ({obs}); o jogo ficou de fora até conferir.")
    for r in novos:
        pend.pop((r["mandante"], r["visitante"]))
        print(f"+ R{r['rodada']} {r['data']}: {r['mandante']} {r['gm']} x {r['gv']} {r['visitante']} [{r.get('conferido', 'conferido em 2 fontes')}]")
    d["resultados"].extend(novos); d["provisorios"] = prov
    d["jogos_restantes"] = sorted(pend.values(), key=lambda j: (j["rodada"], j.get("inicio") or j["data"][6:] + "-" + j["data"][3:5] + "-" + j["data"][:2] + "T99", j["mandante"]))
    for h in d.get("historico_previsoes", []):
        for r in novos:
            if (h["mandante"], h["visitante"]) == (r["mandante"], r["visitante"]) and not h.get("placar"): h["placar"] = f"{r['gm']}x{r['gv']}"
    for x in ko_ab:
        e = x.get("_espn") or {}; k = (x["mandante"], x["visitante"]); t2 = ts.get(k)
        sit, placar, obs = decide(d, f"KO|{x['fase']}|{k[0]}|{k[1]}", {"ESPN": e.get("placar"), "TheSportsDB": t2[0] if t2 else None}, agora)
        x.pop("provisorio", None)
        if sit in ("ok", "uma_fonte", "espera"):
            x.update(gm=placar[0], gv=placar[1])
            if sit == "espera": x["provisorio"] = obs
            if sit == "uma_fonte": x["conferido"] = f"uma fonte só ({obs})"
            if e.get("pen"): x["pen_m"], x["pen_v"] = e["pen"]
            if e.get("venc"): x["vencedor"] = e["venc"]
            print(f"+ {x['fase']}: {k[0]} {x['gm']} x {x['gv']} {k[1]} [{sit}]")
        elif sit == "conflito":
            x.update(gm=None, gv=None); alerta(f"Paulistão: placares diferentes para {k[0]} x {k[1]} ({obs}); o jogo ficou de fora até conferir.")
    for x in ko: x.pop("_espn", None)
    ko.sort(key=lambda x: (["quartas", "semi", "final"].index(x["fase"]), x.get("inicio") or "9"))
    # ---- 3. cotações
    cp = {(r["mandante"], r["visitante"]) for r in prov}
    futuros = {k: j for k, j in pend.items() if k not in cp}
    futuros.update({(x["mandante"], x["visitante"]): dict(x, rodada=x["fase"]) for x in ko if x.get("gm") is None})
    linhas = AC.busca_cotacoes(futuros, clubes, apelidos, agora, a.amostras)
    mudou_linha = AC.grava_linhas(d, linhas, futuros, agora)
    novo_escudo = False if a.amostras else escudos_que_faltam(clubes, apelidos)
    manual = os.environ.get("GITHUB_EVENT_NAME") in ("push", "workflow_dispatch")
    if not (novos or foto() != antes or mudou_linha or manual) and os.path.exists(os.path.join(PASTA, "index.html")):
        print("Nada novo: tabela, placares e cotações iguais." + (" Escudos atualizados." if novo_escudo else ""))
        if json.dumps(d.get("conferencia", {}), sort_keys=True) != conf_antes:
            json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return

    # ---- 4. classificação e página
    def prepara(x, resultados):
        x["classificacao"], x["casa"], x["fora"], x["ultimos10"] = recalcula(x, resultados)
        n = len(resultados); falta = {j["rodada"] for j in x["jogos_restantes"]}
        completas = next((r for r in range(8, 0, -1) if not any(f <= r for f in falta)), 0)
        x["data_base"] = f"{agora:%d/%m/%Y}"; x["rodada_base"] = f"{completas}ª" if completas else "antes da 1ª rodada" if not n else "1ª"
        x["nota_base"] = (f"{n} de 64 jogos disputados; placares conferidos na ESPN e no TheSportsDB" if n else
                          "nenhum jogo disputado ainda: força de cada time pelos 10 jogos de referência de 2026")
        if n and not completas: x["nota_base"] = "1ª rodada em andamento; " + x["nota_base"]
        pv = [r for r in resultados + ko if r.get("provisorio")]
        if pv: x["nota_base"] += "; placar provisório, aguardando a 2ª fonte: " + ", ".join(f"{r['mandante']} {r['gm']} x {r['gv']} {r['visitante']}" for r in pv)
        so1 = [r for r in resultados + ko if r.get("conferido")]
        if so1: x["nota_base"] += f"; {len(so1)} conferido(s) em uma fonte só"
        x["fonte"] = "FPF (tabela), ESPN e TheSportsDB (atualização automática no GitHub)"

    prepara(d, d["resultados"])
    sys.path.insert(0, PASTA)
    from simula import vencedor_real
    fin = [x for x in ko if x["fase"] == "final"]
    acabou = (len(fin) >= (2 if d.get("final_formato") == "ida_volta" else 1) and not any(x.get("provisorio") for x in ko) and vencedor_real(fin))
    with tempfile.TemporaryDirectory() as out:
        t = copy.deepcopy(d)
        if prov:
            t["jogos_restantes"] = [j for j in t["jogos_restantes"] if (j["mandante"], j["visitante"]) not in cp]
            prepara(t, t["resultados"] + prov)
        arq = os.path.join(out, "dados.json"); json.dump(t, open(arq, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        subprocess.run([sys.executable, os.path.join(PASTA, "simula.py"), arq, out] + ([a.sorteios] if a.sorteios else []), check=True)
        d["historico_previsoes"] = json.load(open(arq, encoding="utf-8")).get("historico_previsoes", [])
        if acabou: d["encerrado"] = True; print(f"Paulistão encerrado: {acabou} campeão.")
        json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        shutil.copy(os.path.join(out, "paulistao_simulacao.html"), os.path.join(PASTA, "index.html"))
    print(f"Página atualizada: {len(novos)} jogo(s) novo(s), {len(prov)} provisório(s).")


if __name__ == "__main__":
    main()
