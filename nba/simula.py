#!/usr/bin/env python3
"""
Simulação da NBA 2026-27: fim da temporada regular, play-in e playoffs  (v1, 14/12/2026)

USO:  python3 simula.py dados.json pasta_saida [sorteios=50000]

dados.json (montado por scripts/atualiza_nba.py):
  data_base, nota_base, fonte,
  times: {time: {conf: "East"/"West", div}}
  jogos: [{id, data, inicio ('AAAA-MM-DDTHH:MM' de Brasília), mandante, visitante, pm, pv, provisorio?}]
         todos os 1230 jogos da temporada regular; pm/pv = pontos do mandante/visitante (None = a disputar)
  linhas_mercado: {fonte, jogos: [{mandante, visitante, inicio, spread_mandante, fonte}]}   (opcional)
  historico_previsoes: [{id, mandante, visitante, p_mandante, margem, margem_modelo, spread, gravado_em, resultado}]

Calendário 2026-27 (NBA.com): temporada regular até 11/04/2027; play-in de 13 a 16/04/2027; playoffs a partir de
17/04/2027; All-Star de 19 a 21/02/2027.

MODELO (v1)
- Força de cada time = saldo de pontos por jogo puxado para zero conforme o número de jogos: saldo / (J + 8).
  Margem do jogo = força do mandante − força do visitante + 2,3 de mando; resultado ~ Normal(margem, desvio 12,5)
  (no basquete não há empate).
- Mercado: jogos com linha (spread da DraftKings, via ESPN) usam margem = (1 − peso) × modelo + peso × (−spread);
  peso automático pelo Brier (começa em 50%, puxado por n/(n+40), limite 25%-85%), como nos outros simuladores.
- Classificação por conferência pela campanha (vitórias); desempate (simplificado do regulamento da NBA):
  confronto direto entre os empatados, campanha dentro da conferência e sorteio.
- 1º a 6º: playoffs direto. 7º a 10º: play-in (7x8 na casa do 7º, vencedor = 7º; 9x10 na casa do 9º;
  perdedor de 7x8 x vencedor de 9x10 na casa do primeiro, vencedor = 8º).
- Playoffs: 1x8, 4x5, 3x6, 2x7; semifinal de conferência 1/8 x 4/5 e 2/7 x 3/6; final de conferência; Finais entre
  os campeões do Leste e do Oeste, mando para a melhor campanha. Séries de melhor de 7 (2-2-1-1-1), com a força do
  fim da temporada regular. 50.000 temporadas sorteadas.
- Calibração: Brier das previsões gravadas antes de cada jogo (chutar 50% dá 0,25).
"""
import json, os, sys, csv, hashlib
from datetime import datetime, timezone, timedelta
from math import erf
import numpy as np

HFA = 2.3; SD = 12.5; K_REG = 8; SEED = 2027; PESO_PADRAO = 0.5; VERSAO = "v1 (14/12/2026)"
BRT = timezone(timedelta(hours=-3))
Phi = np.vectorize(lambda z: 0.5 * (1 + erf(z / 2 ** 0.5)))


def peso_do_mercado(hist):
    av = [h for h in hist if h.get("resultado") is not None and h.get("spread") is not None and h.get("margem_modelo") is not None]
    if not av:
        return PESO_PADRAO, dict(n=0)
    mod = np.array([h["margem_modelo"] for h in av], float); mk = -np.array([h["spread"] for h in av], float)
    y = np.array([h["resultado"] for h in av], float); ws = np.round(np.arange(0, 1.0001, 0.05), 2)
    b = [float(((Phi(((1 - w) * mod + w * mk) / SD) - y) ** 2).mean()) for w in ws]
    wo = float(ws[int(np.argmin(b))]); n = len(av)
    w = float(np.clip(PESO_PADRAO + (wo - PESO_PADRAO) * n / (n + 40), 0.25, 0.85))
    return round(w, 2), dict(n=n, brier_modelo=round(b[0], 3), brier_mercado=round(b[-1], 3), brier_mistura=round(min(b), 3))


def serie(rng, pa, pb, n):
    """Melhor de 7, A com mando (jogos 1, 2, 5, 7 em casa). pa = chance de A em casa, pb = chance de A fora."""
    casa = np.array([1, 1, 0, 0, 1, 0, 1], bool)
    p = np.where(casa[None, :], pa[:, None] if np.ndim(pa) else pa, pb[:, None] if np.ndim(pb) else pb)
    return (rng.random((n, 7)) < p).sum(1) >= 4


def p_serie(pa, pb):
    """Chance exata de A vencer a série (soma dos 7 jogos independentes, mesma coisa que parar no 4º triunfo)."""
    casa = [1, 1, 0, 0, 1, 0, 1]; dist = np.zeros(8); dist[0] = 1
    for c in casa:
        q = pa if c else pb; nd = np.zeros(8); nd[1:] += dist[:-1] * q; nd[:] += dist * (1 - q); dist = nd
    return float(dist[4:].sum())


def main():
    dp, out = sys.argv[1], sys.argv[2]
    N = int(sys.argv[3]) if len(sys.argv) > 3 else 50000
    os.makedirs(out, exist_ok=True)
    d = json.load(open(dp, encoding="utf-8"))
    T = d["times"]; times = sorted(T); n = len(times); idx = {t: i for i, t in enumerate(times)}
    conf = np.array([0 if T[t]["conf"] == "East" else 1 for t in times])
    feitos = [j for j in d["jogos"] if j.get("pm") is not None]
    falta = sorted([j for j in d["jogos"] if j.get("pm") is None], key=lambda j: j.get("inicio") or "9")
    W = np.zeros(n); G = np.zeros(n); PF = np.zeros(n); PA = np.zeros(n); CW = np.zeros(n); CG = np.zeros(n)
    H2H = np.zeros((n, n)); L10 = {t: [] for t in times}
    for j in sorted(feitos, key=lambda j: j.get("inicio") or ""):
        h, a = idx[j["mandante"]], idx[j["visitante"]]; hv = j["pm"] > j["pv"]
        W[h] += hv; W[a] += not hv; G[h] += 1; G[a] += 1
        PF[h] += j["pm"]; PA[h] += j["pv"]; PF[a] += j["pv"]; PA[a] += j["pm"]
        if conf[h] == conf[a]:
            CW[h] += hv; CW[a] += not hv; CG[h] += 1; CG[a] += 1
        H2H[h, a] += hv; H2H[a, h] += not hv
        L10[j["mandante"]].append("V" if hv else "D"); L10[j["visitante"]].append("D" if hv else "V")
    r = (PF - PA) / (G + K_REG)
    hist = d.get("historico_previsoes", [])
    PESO, info_peso = peso_do_mercado(hist)
    LM = d.get("linhas_mercado") or {}
    linha = {(x["mandante"], x["visitante"], x.get("inicio", "")[:10]): x for x in LM.get("jogos", [])}
    linha2 = {(x["mandante"], x["visitante"]): x for x in LM.get("jogos", [])}
    R = len(falta)
    Hh = np.array([idx[j["mandante"]] for j in falta], int); Aa = np.array([idx[j["visitante"]] for j in falta], int)
    mod = r[Hh] - r[Aa] + HFA
    sp = np.array([(linha.get((j["mandante"], j["visitante"], (j.get("inicio") or "")[:10])) or
                    (linha2.get((j["mandante"], j["visitante"])) if (j.get("inicio") or "")[:10] <= (datetime.now(BRT) + timedelta(days=3)).strftime("%Y-%m-%d") else None) or
                    {}).get("spread_mandante", np.nan) for j in falta], float) if R else np.zeros(0)
    mu = np.where(np.isnan(sp), mod, (1 - PESO) * mod + PESO * (-np.nan_to_num(sp)))
    p_jogo = Phi(mu / SD) if R else np.zeros(0)
    mesma = conf[Hh] == conf[Aa] if R else np.zeros(0, bool)

    # ---- temporadas sorteadas (em blocos, para caber na memória)
    rng = np.random.default_rng(SEED)
    seeds = np.zeros((N, n), int)              # 1..15 dentro da conferência
    Wf = np.zeros((N, n))
    BLOCO = 5000
    pares = {}
    for gi in range(R):
        pares.setdefault(frozenset((Hh[gi], Aa[gi])), []).append(gi)
    for b0 in range(0, N, BLOCO):
        nb = min(BLOCO, N - b0)
        hv = rng.random((nb, R)) < p_jogo[None, :] if R else np.zeros((nb, 0), bool)
        Wb = np.tile(W, (nb, 1)); CWb = np.tile(CW, (nb, 1))
        if R:
            np.add.at(Wb.T, Hh, hv.T); np.add.at(Wb.T, Aa, (~hv).T)
            np.add.at(CWb.T, Hh[mesma], hv[:, mesma].T); np.add.at(CWb.T, Aa[mesma], (~hv[:, mesma]).T)
        CGf = CG + np.bincount(Hh[mesma], minlength=n) + np.bincount(Aa[mesma], minlength=n) if R else CG
        Wf[b0:b0 + nb] = Wb
        sorteio = rng.random((nb, n))
        for ci in (0, 1):
            m = np.where(conf == ci)[0]
            for s in range(nb):
                w = Wb[s, m]
                ordem = sorted(range(len(m)), key=lambda k: -w[k])
                # desempate: grupos com o mesmo número de vitórias
                res = []; k = 0
                while k < len(ordem):
                    g = [ordem[k]]
                    while k + len(g) < len(ordem) and w[ordem[k + len(g)]] == w[g[0]]:
                        g.append(ordem[k + len(g)])
                    if len(g) > 1:
                        def chave(x):
                            tx = m[x]; hw = hg = 0.0
                            for y in g:
                                if y == x: continue
                                ty = m[y]; hw += H2H[tx, ty]; hg += H2H[tx, ty] + H2H[ty, tx]
                                for gi in pares.get(frozenset((tx, ty)), []):
                                    hg += 1; hw += hv[s, gi] if Hh[gi] == tx else (not hv[s, gi])
                            return (-(hw / hg if hg else 0.5), -(CWb[s, tx] / max(CGf[tx], 1)), sorteio[s, tx])
                        g = sorted(g, key=chave)
                    res += g; k += len(g)
                for pos, x in enumerate(res):
                    seeds[b0 + s, m[x]] = pos + 1

    # ---- play-in e playoffs
    ar = np.arange(N)
    def p_casa(a, b, neutro=False):
        return Phi((r[a] - r[b] + (0 if neutro else HFA)) / SD)
    def jogo_unico(a, b):                     # a em casa
        return np.where(rng.random(N) < p_casa(a, b), a, b)
    def serie_v(a, b):                        # a com mando
        return np.where(serie(rng, p_casa(a, b), 1 - p_casa(b, a), N), a, b)
    fase = {k: np.zeros(n) for k in ("top6", "playin", "playoffs", "r2", "cf", "final", "titulo")}
    campeoes = []
    for ci in (0, 1):
        m = np.where(conf == ci)[0]
        S = np.zeros((N, 11), int)
        for s_ in range(1, 11):
            S[:, s_] = m[np.argmax(seeds[:, m] == s_, axis=1)]
        for s_ in range(1, 7): np.add.at(fase["top6"], S[:, s_], 1)
        for s_ in range(7, 11): np.add.at(fase["playin"], S[:, s_], 1)
        w78 = jogo_unico(S[:, 7], S[:, 8]); l78 = np.where(w78 == S[:, 7], S[:, 8], S[:, 7])
        w910 = jogo_unico(S[:, 9], S[:, 10]); s8 = jogo_unico(l78, w910)
        P = {1: S[:, 1], 2: S[:, 2], 3: S[:, 3], 4: S[:, 4], 5: S[:, 5], 6: S[:, 6], 7: w78, 8: s8}
        for s_ in range(1, 9): np.add.at(fase["playoffs"], P[s_], 1)
        r1 = {a: serie_v(P[a], P[b]) for a, b in ((1, 8), (4, 5), (3, 6), (2, 7))}
        for x in r1.values(): np.add.at(fase["r2"], x, 1)
        def melhor(x, y):                     # mando para a melhor posição (seed menor)
            sx, sy = seeds[ar, x], seeds[ar, y]
            return np.where(sx <= sy, x, y), np.where(sx <= sy, y, x)
        a1, b1 = melhor(r1[1], r1[4]); a2, b2 = melhor(r1[2], r1[3])
        cf1 = serie_v(a1, b1); cf2 = serie_v(a2, b2)
        for x in (cf1, cf2): np.add.at(fase["cf"], x, 1)
        a3, b3 = melhor(cf1, cf2); ch = serie_v(a3, b3); np.add.at(fase["final"], ch, 1); campeoes.append(ch)
    e, w_ = campeoes
    mando_e = Wf[ar, e] >= Wf[ar, w_]
    fa = np.where(mando_e, e, w_); fb = np.where(mando_e, w_, e)
    tit = serie_v(fa, fb); np.add.at(fase["titulo"], tit, 1)
    fase = {k: v / N for k, v in fase.items()}

    # ---- classificação atual (mesmo desempate, só com jogos já disputados)
    seed_atual = {}
    for ci in (0, 1):
        m = [t for t in range(n) if conf[t] == ci]
        o = sorted(m, key=lambda t: (-(W[t] / max(G[t], 1)), -W[t], -(CW[t] / max(CG[t], 1)), -(PF[t] - PA[t]), times[t]))
        for k, t in enumerate(o): seed_atual[t] = k + 1
    w_med = Wf.mean(0)
    p_seed = np.stack([(seeds == s_).mean(0) for s_ in range(1, 16)], 1)
    tabela = []
    for t in range(n):
        nm = times[t]; l10 = L10[nm][-10:]
        tabela.append(dict(time=nm, conf=T[nm]["conf"], div=T[nm].get("div", ""), V=int(W[t]), D=int(G[t] - W[t]), J=int(G[t]),
                           pct=round(W[t] / G[t], 3) if G[t] else 0, saldo=round(float((PF[t] - PA[t]) / max(G[t], 1)), 1),
                           ult10=f'{l10.count("V")}-{l10.count("D")}', seq=(lambda s: (s[-1] + str(len(s) - len(s.rstrip(s[-1])))) if s else "")("".join(L10[nm])),
                           seed_atual=seed_atual[t], V_final=round(float(w_med[t]), 1), forca=round(float(r[t]), 2),
                           p_seed=[round(float(x) * 100, 1) for x in p_seed[t, :10]],
                           **{"p_" + k: round(float(v[t]) * 100, 1) for k, v in fase.items()}))
    # seeds projetados (pela média de vitórias) e séries projetadas do 1º round
    proj = {}
    for cf in ("East", "West"):
        o = sorted([x for x in tabela if x["conf"] == cf], key=lambda x: (-x["V_final"], x["seed_atual"]))
        proj[cf] = [x["time"] for x in o[:10]]
    series = {}
    for cf, o in proj.items():
        ss = []
        for a_, b_ in ((1, 8), (4, 5), (3, 6), (2, 7)):
            A, B = idx[o[a_ - 1]], idx[o[b_ - 1]]
            ss.append(dict(a=o[a_ - 1], b=o[b_ - 1], sa=a_, sb=b_, p_a=round(p_serie(float(p_casa(A, B)), float(1 - p_casa(B, A))) * 100, 1)))
        series[cf] = ss
    # próximos jogos (3 dias) e previsões gravadas
    agora = datetime.now(BRT); lim = (agora + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")
    prox = []
    for gi, j in enumerate(falta):
        if (j.get("inicio") or "9") > lim: break
        prox.append(dict(id=j.get("id"), inicio=j.get("inicio", ""), data=j.get("data", ""), mandante=j["mandante"], visitante=j["visitante"],
                         p_mandante=round(float(p_jogo[gi]) * 100, 1), p_visitante=round(100 - float(p_jogo[gi]) * 100, 1),
                         margem=round(float(mu[gi]), 1), margem_modelo=round(float(mod[gi]), 1),
                         spread=None if np.isnan(sp[gi]) else float(sp[gi])))
    ja = {str(h.get("id")) for h in hist}
    agora_txt = agora.strftime("%d/%m/%Y %H:%M")
    for j in prox:
        if (j["inicio"] or "9") <= (agora + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M") and str(j["id"]) not in ja:
            hist.append(dict(id=j["id"], inicio=j["inicio"], mandante=j["mandante"], visitante=j["visitante"], p_mandante=j["p_mandante"],
                             margem=j["margem"], margem_modelo=j["margem_modelo"], spread=j["spread"],
                             peso_mercado=PESO if j["spread"] is not None else 0, gravado_em=agora_txt, resultado=None))
    d["historico_previsoes"] = hist
    json.dump(d, open(dp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    aval = [h for h in hist if h.get("resultado") is not None]
    brier = round(float(np.mean([(h["p_mandante"] / 100 - h["resultado"]) ** 2 for h in aval])), 3) if aval else None

    D = dict(meta=dict(data_base=d.get("data_base", ""), nota=d.get("nota_base", ""), fonte=d.get("fonte", ""), N=N,
                       gerado=agora_txt, hfa=HFA, sd=SD, peso_mercado=PESO, mercado=info_peso, brier=brier, brier_n=len(aval),
                       jogos_feitos=len(feitos), jogos_faltam=R, versao=VERSAO, linhas_fonte=LM.get("fonte", "")),
             tabela=tabela, proj=proj, series=series, prox=prox)
    with open(os.path.join(out, "tabela.csv"), "w", newline="", encoding="utf-8") as f:
        cols = ["time", "conf", "V", "D", "seed_atual", "V_final", "p_top6", "p_playin", "p_playoffs", "p_r2", "p_cf", "p_final", "p_titulo"]
        wr = csv.writer(f); wr.writerow(cols); [wr.writerow([x[k] for k in cols]) for x in tabela]
    html = TEMPLATE.replace("__NSIM__", f"{N:,}".replace(",", ".")).replace("__DATA__", json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "comum")
    for nome in ("app.css",):
        try:
            v = hashlib.md5(open(os.path.join(base, nome), "rb").read()).hexdigest()[:8]
            html = html.replace(f'../comum/{nome}"', f'../comum/{nome}?v={v}"')
        except OSError:
            pass
    open(os.path.join(out, "nba_simulacao.html"), "w", encoding="utf-8").write(html)
    top = sorted(tabela, key=lambda x: -x["p_titulo"])[:5]
    print("Favoritos:", [(x["time"], x["p_titulo"]) for x in top], "soma títulos", round(sum(x["p_titulo"] for x in tabela), 1))


TEMPLATE = r'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Simulador da NBA 2026-27</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root { --accent:#c8102e; --g6:#1d428a; --app-bg:#f3f4f6 }
* { box-sizing:border-box }
body { margin:0; padding-left:max(16px,env(safe-area-inset-left,0px)); padding-right:max(16px,env(safe-area-inset-right,0px)) }
.wrap { max-width:1080px; margin:0 auto; display:grid; gap:14px }
.panel { display:grid; gap:12px; min-width:0 }
.panel h2 { margin:0 }
.sub { margin:0; color:var(--app-mut) }
.cards { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr)) }
.card { display:grid; gap:4px }
.card .lbl { text-transform:uppercase; font-weight:600 }
.card .big { display:flex; align-items:center; gap:10px }
.tm { display:inline-flex; align-items:center; gap:8px; min-width:0; font-weight:600 }
.tm img { width:26px; height:26px; object-fit:contain; flex:none }
.tm span { overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
.card .big .tm img { width:40px; height:40px }
.tbl-wrap { overflow-x:auto }
table { border-collapse:collapse; width:100%; font-variant-numeric:tabular-nums; font-size:.88rem }
th { text-align:right; text-transform:uppercase; letter-spacing:.06em; white-space:nowrap }
th.l, td.l { text-align:left }
td { text-align:right; white-space:nowrap }
td.pos { width:2.2em; text-align:center; font-weight:700; border-left:3px solid transparent }
tr.z1 td.pos { border-left-color:var(--accent) } tr.z2 td.pos { border-left-color:#d9a400 } tr.sep td { border-top:2px solid var(--app-mut) !important }
td.forte { font-weight:700 } td.mut { color:var(--app-mut) }
.leg { display:flex; flex-wrap:wrap; gap:12px; font-size:.75rem; color:var(--app-mut) }
.leg i { display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:5px; vertical-align:-1px }
.view { display:grid; gap:14px } .view[hidden] { display:none }
.duas { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr)); gap:14px }
.ser { display:grid; grid-template-columns:minmax(0,1fr) 84px minmax(0,1fr); align-items:center; gap:8px; padding:10px 0; border-top:1px solid var(--app-line) }
.ser:first-of-type { border-top:0 }
.ser .r { justify-content:flex-end }
.ser .p { text-align:center; font-weight:700; font-variant-numeric:tabular-nums; font-size:.85rem }
.ser .sd { color:var(--app-mut); font-size:.72rem; margin-right:2px }
.hm { min-width:34px } .hm b { font-weight:600 }
.vazio { color:var(--app-mut); font-size:.9rem }
.method { color:var(--app-mut); font-size:.82rem; display:grid; gap:6px }
.method p { margin:0 }
@media (max-width:520px) { .esc-cel { display:none } }
</style>
<link rel="stylesheet" href="../comum/app.css">
</head>
<body>
<script type="application/json" id="br-data">__DATA__</script>
<div class="wrap">
  <header><h1>NBA 2026-27</h1><p class="sub" id="base"></p></header>
  <nav class="app-tabs" role="tablist" id="abas">
    <button type="button" data-v="class">Classificação</button>
    <button type="button" data-v="jogos">Jogos</button>
    <button type="button" data-v="chances">Chances</button>
    <button type="button" data-v="po">Playoffs</button>
  </nav>
  <section class="view" id="v-class"><div class="duas" id="classif"></div></section>
  <section class="view" id="v-jogos" hidden><section class="panel"><h2>Próximos jogos</h2><div class="jg-lista" id="jogos"></div></section></section>
  <section class="view" id="v-chances" hidden><div class="cards" id="cards"></div><div class="duas" id="chances"></div></section>
  <section class="view" id="v-po" hidden><div class="duas" id="series"></div></section>
  <details class="method">
    <summary>Como a simulação funciona</summary>
    <p id="m1"></p>
    <p>Força de cada time: saldo de pontos por jogo, puxado para zero no começo da temporada (com 20 jogos, vale 71% do saldo; com 60, 88%). Margem do jogo = diferença de força + 2,3 pontos de mando; o resultado segue uma curva normal com desvio de 12,5 pontos.</p>
    <p id="m-mercado"></p>
    <p>Classificação por conferência pela campanha. Desempate simplificado do regulamento da NBA: confronto direto entre os empatados, campanha dentro da conferência e sorteio. 1º a 6º vão direto aos playoffs; 7º a 10º jogam o play-in (7 x 8: vencedor é o 7º; 9 x 10; perdedor de 7 x 8 contra vencedor de 9 x 10 pela 8ª vaga). Séries de melhor de 7, com mando de quadra para a melhor campanha (2-2-1-1-1).</p>
    <p>Calendário 2026-27 (NBA.com): temporada regular até 11/04/2027; play-in de 13 a 16/04/2027; playoffs a partir de 17/04/2027.</p>
    <p id="m-brier"></p>
    <p>É uma estimativa estatística, não uma previsão: lesões, descanso de titulares e trocas não entram no modelo.</p>
  </details>
</div>
<script>
(function () {
  const D = JSON.parse(document.getElementById('br-data').textContent); const M = D.meta;
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, txt, pai) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; if (pai) pai.appendChild(e); return e; };
  const pct = (p) => p == null ? '—' : p >= 99.95 ? '>99,9%' : p > 0 && p < 0.05 ? '<0,1%' : p === 0 ? '—' : p.toLocaleString('pt-BR', { maximumFractionDigits: 1, minimumFractionDigits: 1 }) + '%';
  const ptn = (x) => Number(x).toLocaleString('pt-BR');
  let ESC = {}; const T = Object.fromEntries(D.tabela.map((r) => [r.time, r]));
  const apelido = (t) => t === 'Portland Trail Blazers' ? 'Trail Blazers' : t.split(' ').pop();
  function tm(t, pai, curto) {
    const s = el('span', 'tm', null, pai);
    if (ESC[t]) { const im = el('img', null, null, s); im.src = ESC[t]; im.alt = ''; im.loading = 'lazy'; }
    el('span', null, curto ? apelido(t) : t, s); s.title = t; return s;
  }
  $('base').textContent = `Atualizado em ${M.gerado} · ${ptn(M.jogos_feitos)} jogos disputados, ${ptn(M.jogos_faltam)} a disputar${M.nota ? ' · ' + M.nota : ''}`;
  $('m1').textContent = `Modelo ${M.versao}. A temporada regular é sorteada ${ptn(M.N)} vezes; em cada uma, a classificação final define o play-in e a chave dos playoffs, que também são sorteados.`;
  $('m-mercado').textContent = `Mercado: nos jogos com linha de aposta, a margem é ${Math.round(100 - 100 * M.peso_mercado)}% do modelo e ${Math.round(100 * M.peso_mercado)}% da linha (spread) com o sinal trocado; o peso se ajusta sozinho conforme quem acerta mais (entre 25% e 85%, começa em 50%).` + (M.linhas_fonte ? ` Fonte: ${M.linhas_fonte}.` : '');
  $('m-brier').textContent = M.brier_n ? `Acerto do modelo: ${ptn(M.brier_n)} jogos, Brier ${M.brier.toLocaleString('pt-BR', { minimumFractionDigits: 3 })} (chutar 50% dá 0,25).` : 'Acerto do modelo: as chances dos próximos jogos são gravadas antes de cada jogo; o Brier aparece quando houver resultados.';

  function cards() {
    const box = $('cards'); box.replaceChildren();
    const fav = D.tabela.slice().sort((a, b) => b.p_titulo - a.p_titulo);
    const c = el('div', 'card', null, box); el('div', 'lbl', 'Favorito ao título', c); tm(fav[0].time, el('div', 'big', null, c)); el('div', 'small', `${pct(fav[0].p_titulo)} de chance`, c);
    for (const cf of ['East', 'West']) {
      const f = D.tabela.filter((r) => r.conf === cf).sort((a, b) => b.p_final - a.p_final)[0];
      const k = el('div', 'card', null, box); el('div', 'lbl', `Favorito no ${cf === 'East' ? 'Leste' : 'Oeste'}`, k); tm(f.time, el('div', 'big', null, k)); el('div', 'small', `${pct(f.p_final)} de chegar às Finais`, k);
    }
  }
  function classif() {
    const box = $('classif'); box.replaceChildren();
    for (const cf of ['East', 'West']) {
      const p = el('section', 'panel', null, box); el('h2', null, cf === 'East' ? 'Conferência Leste' : 'Conferência Oeste', p);
      const lg = el('div', 'leg', null, p); const a = el('span', null, null, lg); el('i', null, null, a).style.background = 'var(--accent)'; a.append('Playoffs (1º-6º)');
      const b = el('span', null, null, lg); el('i', null, null, b).style.background = '#d9a400'; b.append('Play-in (7º-10º)');
      const tw = el('div', 'tbl-wrap', null, p); const t = el('table', null, null, tw);
      const hr = el('tr', null, null, el('thead', null, null, t));
      [['#', ''], ['Time', 'l'], ['V-D', ''], ['Últ. 10', 'esc-cel'], ['Saldo', 'esc-cel'], ['Fim proj.', 'esc-cel'], ['Playoffs', '']].forEach(([x, c]) => el('th', c, x, hr));
      const tb = el('tbody', null, null, t);
      for (const r of D.tabela.filter((x) => x.conf === cf).sort((x, y) => x.seed_atual - y.seed_atual)) {
        const tr = el('tr', r.seed_atual <= 6 ? 'z1' : r.seed_atual <= 10 ? 'z2' : '', null, tb);
        if (r.seed_atual === 11) tr.classList.add('sep');
        el('td', 'pos', String(r.seed_atual), tr); tm(r.time, el('td', 'l', null, tr), true);
        el('td', 'forte', `${r.V}-${r.D}`, tr); el('td', 'mut esc-cel', r.ult10, tr);
        el('td', 'esc-cel', (r.saldo > 0 ? '+' : '') + r.saldo.toLocaleString('pt-BR'), tr);
        el('td', 'mut esc-cel', `${r.V_final.toLocaleString('pt-BR')}-${(82 - r.V_final).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}`, tr);
        el('td', 'forte', pct(r.p_playoffs), tr);
      }
    }
  }
  function jogos() {
    const box = $('jogos'); box.replaceChildren();
    if (!D.prox.length) { el('p', 'vazio', 'Nenhum jogo nos próximos 3 dias.', box); return; }
    const DIAS = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb']; let dia = null;
    for (const j of D.prox) {
      const dt = new Date(j.inicio + ':00-03:00');
      const fd = `${DIAS[dt.getDay()]} ${String(dt.getDate()).padStart(2, '0')}/${String(dt.getMonth() + 1).padStart(2, '0')}`;
      if (fd !== dia) { dia = fd; el('div', 'jg-dia', fd, box); }
      const row = el('div', 'jg ' + (j.p_visitante >= j.p_mandante ? 'fav-a' : 'fav-c'), null, box);
      const a = el('div', 't', null, row); tm(j.visitante, a, true);
      const m = el('div', 'm', null, row); el('span', null, `${dt.getHours()}h${dt.getMinutes() ? String(dt.getMinutes()).padStart(2, '0') : ''} · @`, m);
      const pb = el('div', 'pb', null, m); el('b', 'a', null, pb).style.width = j.p_visitante + '%'; el('b', 'c', null, pb).style.width = j.p_mandante + '%';
      const pp = el('div', 'pp', null, m); el('span', null, Math.round(j.p_visitante) + '%', pp); el('span', null, '', pp); el('span', null, Math.round(j.p_mandante) + '%', pp);
      const h = el('div', 't r', null, row); const s = tm(j.mandante, h, true); s.style.flexDirection = 'row-reverse';
      row.title = j.spread != null ? `Linha: ${j.spread < 0 ? j.mandante : j.visitante} −${Math.abs(j.spread)}` : '';
    }
  }
  function chances() {
    const box = $('chances'); box.replaceChildren();
    for (const cf of ['East', 'West']) {
      const p = el('section', 'panel', null, box); el('h2', null, cf === 'East' ? 'Leste' : 'Oeste', p);
      el('p', 'sub', `Em ${ptn(M.N)} temporadas sorteadas: chance de cada fase.`, p);
      const tw = el('div', 'tbl-wrap', null, p); const t = el('table', null, null, tw);
      const hr = el('tr', null, null, el('thead', null, null, t));
      [['Time', 'l'], ['Top 6', ''], ['Play-in', 'esc-cel'], ['Playoffs', ''], ['2ª rod.', 'esc-cel'], ['Final conf.', ''], ['Finais', ''], ['Título', '']].forEach(([x, c]) => el('th', c, x, hr));
      const tb = el('tbody', null, null, t);
      for (const r of D.tabela.filter((x) => x.conf === cf).sort((x, y) => y.p_titulo - x.p_titulo || y.p_playoffs - x.p_playoffs)) {
        const tr = el('tr', null, null, tb); tm(r.time, el('td', 'l', null, tr), true);
        el('td', null, pct(r.p_top6), tr); el('td', 'mut esc-cel', pct(r.p_playin), tr); el('td', null, pct(r.p_playoffs), tr);
        el('td', 'esc-cel', pct(r.p_r2), tr); el('td', null, pct(r.p_cf), tr); el('td', null, pct(r.p_final), tr); el('td', 'forte', pct(r.p_titulo), tr);
      }
    }
  }
  function series() {
    const box = $('series'); box.replaceChildren();
    for (const cf of ['East', 'West']) {
      const p = el('section', 'panel', null, box); el('h2', null, `1ª rodada projetada · ${cf === 'East' ? 'Leste' : 'Oeste'}`, p);
      el('p', 'sub', 'Seeds pela média de vitórias nas temporadas sorteadas; 7º e 8º saem do play-in (aqui, os favoritos). A porcentagem é a chance de cada time vencer a série.', p);
      for (const s of D.series[cf]) {
        const row = el('div', 'ser', null, p);
        const a = el('div', 'tm', null, row); el('span', 'sd', s.sa + 'º', a); tm(s.a, a, true);
        el('div', 'p', `${Math.round(s.p_a)}% · ${Math.round(100 - s.p_a)}%`, row);
        const b = el('div', 'tm r', null, row); tm(s.b, b, true); el('span', 'sd', s.sb + 'º', b);
      }
      const pi = el('p', 'sub', null, p); pi.textContent = `Play-in projetado: ${D.proj[cf].slice(6, 10).map((t, i) => `${i + 7}º ${apelido(t)}`).join(' · ')}.`;
    }
  }
  let aba = 'class'; try { aba = localStorage.getItem('nba-aba') || 'class'; } catch (e) {}
  function mostra(v) {
    aba = v; try { localStorage.setItem('nba-aba', v); } catch (e) {}
    for (const b of $('abas').children) b.setAttribute('aria-selected', String(b.dataset.v === v));
    for (const k of ['class', 'jogos', 'chances', 'po']) $('v-' + k).hidden = k !== v;
  }
  for (const b of $('abas').children) b.addEventListener('click', () => mostra(b.dataset.v));
  function render() { cards(); classif(); jogos(); chances(); series(); }
  fetch('escudos/escudos.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : {})).then((m) => { ESC = m || {}; render(); }).catch(() => {});
  render(); mostra(['class', 'jogos', 'chances', 'po'].includes(aba) ? aba : 'class');
})();
</script>
</body>
</html>
'''

if __name__ == "__main__":
    main()
