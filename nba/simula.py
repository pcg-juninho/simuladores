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
- Modo playoffs (14/12/2026): quando a temporada regular acaba, os seeds reais ficam fixos e os jogos reais do play-in
  e dos playoffs ("playoffs" -> "jogos" no dados.json, fase "playin" ou "po") entram por cima do sorteio: jogo de
  play-in disputado tem o vencedor real; série em andamento parte do placar real (ex.: 2 a 1) e só os jogos que faltam
  são sorteados; série encerrada tem o classificado real.
"""
import json, os, sys, csv, hashlib
from datetime import datetime, timezone, timedelta
from math import erf
import numpy as np


def arredonda_soma(x, alvo, lo=None, hi=None):
    """Números cheios (17/12/2026): arredonda cada média para inteiro mantendo a soma da liga igual a `alvo`
    (maior resto; respeita os limites lo/hi de cada time). Assim cada vitória projetada de um time
    corresponde a uma derrota projetada de outro."""
    x = np.asarray(x, float); n_ = len(x)
    lo = np.full(n_, -10**9) if lo is None else np.asarray(lo, int)
    hi = np.full(n_, 10**9) if hi is None else np.asarray(hi, int)
    b = np.clip(np.floor(x + 1e-9), lo, hi).astype(int)
    falta = int(alvo) - int(b.sum())
    while falta:
        if falta > 0:
            ok = b < hi
            if not ok.any(): break
            k = int(np.argmax(np.where(ok, x - b, -np.inf))); b[k] += 1; falta -= 1
        else:
            ok = b > lo
            if not ok.any(): break
            k = int(np.argmax(np.where(ok, b - x, -np.inf))); b[k] -= 1; falta += 1
    if falta: print(f"AVISO arredonda_soma: sobrou {falta} sem time com espaço")
    return b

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
        sorteio = np.tile(np.random.default_rng(SEED).random(n), (nb, 1)) if R == 0 else rng.random((nb, n))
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
    # jogos reais do play-in e dos playoffs (modo playoffs)
    PO = [x for x in (d.get("playoffs") or {}).get("jogos", []) if x["mandante"] in idx and x["visitante"] in idx]
    PI_FEITOS = [(idx[x["mandante"]], idx[x["visitante"]], x["pm"], x["pv"]) for x in PO if x.get("fase") == "playin" and x.get("pm") is not None]
    SERIES_REAIS = {}
    for x in sorted([x for x in PO if x.get("fase") == "po"], key=lambda x: x.get("inicio", "")):
        k = frozenset((idx[x["mandante"]], idx[x["visitante"]]))
        SERIES_REAIS.setdefault(k, [])
        if x.get("pm") is not None:
            SERIES_REAIS[k].append((idx[x["mandante"]], idx[x["visitante"]], x["pm"], x["pv"]))
    p_real = {}
    def jogo_unico(a, b):                     # a em casa
        w = np.where(rng.random(N) < p_casa(a, b), a, b)
        for H, A_, pm, pv in PI_FEITOS:
            m = ((a == H) & (b == A_)) | ((a == A_) & (b == H))
            w = np.where(m, H if pm > pv else A_, w)
        return w
    def serie_v(a, b):                        # a com mando (jogos 1, 2, 5 e 7 em casa)
        casa = np.array([1, 1, 0, 0, 1, 0, 1], bool)
        pa, pb = p_casa(a, b), 1 - p_casa(b, a)
        jog = rng.random((N, 7)) < np.where(casa[None, :], pa[:, None], pb[:, None])
        venc_a = jog.sum(1) >= 4
        for par, js in SERIES_REAIS.items():
            x, y = tuple(par) if len(par) == 2 else (next(iter(par)),) * 2
            m = ((a == x) & (b == y)) | ((a == y) & (b == x))
            if not m.any():
                continue
            wa = np.zeros(N)
            for H, A_, pm, pv in js:
                wa += np.where(a == H, pm > pv, pv > pm)
            k_ = len(js)
            venc_a = np.where(m, wa + (jog[:, k_:].sum(1) if k_ < 7 else 0) >= 4, venc_a)
        w = np.where(venc_a, a, b)
        for par in SERIES_REAIS:
            x, y = tuple(par)
            m = ((a == x) & (b == y)) | ((a == y) & (b == x))
            if m.any():
                p_real[(x, y)] = float((w[m] == x).mean())
        return w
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
    # números cheios (17/12/2026): vitórias finais inteiras; a soma da liga fecha com o total de jogos (82 × 30 / 2)
    G_tot = np.full(n, 82); w_int = arredonda_soma(w_med, int(G_tot.sum() // 2), W.astype(int), (G_tot - (G - W)).astype(int))
    tabela = []
    for t in range(n):
        nm = times[t]; l10 = L10[nm][-10:]
        tabela.append(dict(time=nm, conf=T[nm]["conf"], div=T[nm].get("div", ""), V=int(W[t]), D=int(G[t] - W[t]), J=int(G[t]),
                           pct=round(W[t] / G[t], 3) if G[t] else 0, saldo=round(float((PF[t] - PA[t]) / max(G[t], 1)), 1),
                           ult10=f'{l10.count("V")}-{l10.count("D")}', seq=(lambda s: (s[-1] + str(len(s) - len(s.rstrip(s[-1])))) if s else "")("".join(L10[nm])),
                           seed_atual=seed_atual[t], V_final=int(w_int[t]), D_final=int(82 - w_int[t]), V_medio=round(float(w_med[t]), 1), forca=round(float(r[t]), 2),
                           p_seed=[round(float(x) * 100, 1) for x in p_seed[t, :10]],
                           **{"p_" + k: round(float(v[t]) * 100, 1) for k, v in fase.items()}))
    # seeds projetados (pela média de vitórias) e séries projetadas do 1º round
    proj = {}
    for cf in ("East", "West"):
        o = sorted([x for x in tabela if x["conf"] == cf], key=lambda x: (-x["V_final"], -x["V_medio"], x["seed_atual"]))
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

    seeds_reais = {}
    if R == 0:
        for ci, cf in ((0, "East"), (1, "West")):
            m = np.where(conf == ci)[0]
            seeds_reais[cf] = [times[int(m[np.argmax(seeds[0, m] == s_)])] for s_ in range(1, 11)]
    series_out = []
    for par, js in SERIES_REAIS.items():
        x, y = sorted(par, key=lambda t: (seeds[0, t], times[t]))     # x = melhor seed (mando)
        wx = sum(1 for H, A_, pm, pv in js if (H == x and pm > pv) or (A_ == x and pv > pm)); wy = len(js) - wx
        px = p_real.get((x, y), 1 - p_real.get((y, x), 0.5)) if ((x, y) in p_real or (y, x) in p_real) else None
        series_out.append(dict(a=times[x], b=times[y], wa=wx, wb=wy, p_a=None if px is None else round(px * 100, 1)))
    po_out = dict(ativo=R == 0, seeds=seeds_reais, series=series_out,
                  playin=[dict(mandante=x["mandante"], visitante=x["visitante"], pm=x.get("pm"), pv=x.get("pv"), inicio=x.get("inicio", ""))
                          for x in PO if x.get("fase") == "playin"],
                  proximos=[dict(mandante=x["mandante"], visitante=x["visitante"], inicio=x.get("inicio", ""), fase=x.get("fase"))
                            for x in PO if x.get("pm") is None][:8])
    D = dict(meta=dict(data_base=d.get("data_base", ""), nota=d.get("nota_base", ""), fonte=d.get("fonte", ""), N=N,
                       gerado=agora_txt, hfa=HFA, sd=SD, peso_mercado=PESO, mercado=info_peso, brier=brier, brier_n=len(aval),
                       jogos_feitos=len(feitos), jogos_faltam=R, versao=VERSAO, linhas_fonte=LM.get("fonte", "")),
             tabela=tabela, proj=proj, series=series, prox=prox, po=po_out,
             sim=dict(times=times, conf=[int(x) for x in conf], W=[int(x) for x in W], G=[int(x) for x in G], CW=[int(x) for x in CW],
                      CG=[int(x) for x in CG], pf=[round(float(PF[t] / max(G[t], 1)), 1) for t in range(n)],
                      pa=[round(float(PA[t] / max(G[t], 1)), 1) for t in range(n)],
                      h2h=[[int(a_), int(b_), int(H2H[a_, b_])] for a_ in range(n) for b_ in range(n) if H2H[a_, b_]],
                      jogos=[[j.get("id"), j.get("inicio", ""), int(Hh[gi]), int(Aa[gi]), round(float(p_jogo[gi]), 3), round(float(mu[gi]), 1)]
                             for gi, j in enumerate(falta)]))
    with open(os.path.join(out, "tabela.csv"), "w", newline="", encoding="utf-8") as f:
        cols = ["time", "conf", "V", "D", "seed_atual", "V_final", "p_top6", "p_playin", "p_playoffs", "p_r2", "p_cf", "p_final", "p_titulo"]
        wr = csv.writer(f); wr.writerow(cols); [wr.writerow([x[k] for k in cols]) for x in tabela]
    html = TEMPLATE.replace("__NSIM__", f"{N:,}".replace(",", ".")).replace("__DATA__", json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "comum")
    for nome in ("liga.css", "liga.js", "app.css", "palpites.js"):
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
.card .big { min-width:0 } .card .big .tm span { white-space:normal; overflow-wrap:anywhere; line-height:1.15 }
html[data-liga=nba] .filters :is(select,button) { height:44px }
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
#series .ser { grid-template-columns:minmax(0,1fr) 70px minmax(0,1fr) } #series .ser button { font-size:.84rem; font-weight:600 }
#series .ser button .tm { min-width:0 } #series .ser button .tm img { width:22px; height:22px }
.ser .p { text-align:center; font-weight:700; font-variant-numeric:tabular-nums; font-size:.85rem }
.scores { display:flex; gap:6px; align-items:center; justify-content:center; padding:4px 8px 8px; font-size:.85rem; color:var(--muted) }
.scores input { width:58px; padding:5px 6px; border:1px solid var(--line); border-radius:8px; background:var(--card); color:inherit; font:inherit; text-align:center; font-variant-numeric:tabular-nums }
.ser .sd { flex:none; color:var(--app-mut); font-size:.72rem; margin-right:2px }
.hm { min-width:34px } .hm b { font-weight:600 }
.vazio { color:var(--app-mut); font-size:.9rem }
[data-t] { cursor:pointer } button [data-t] { cursor:inherit }
tr.sel td { background:color-mix(in srgb, var(--accent) 14%, transparent) } .ser.sel { outline:2px solid var(--accent); outline-offset:2px; border-radius:12px }
.filters { display:flex; gap:8px; align-items:center } .filters label { min-width:0 } .filters select { width:100%; font:inherit; color:var(--app-fg) } .filters button { font:inherit; font-size:.9rem; color:var(--app-fg); cursor:pointer; flex:none } .filters [hidden] { display:none }
.method { color:var(--app-mut); font-size:.82rem; display:grid; gap:6px }
.method p { margin:0 }
@media (max-width:520px) { .esc-cel { display:none } }
.sim-tools { display:flex; flex-wrap:wrap; gap:8px }
.sim-grid { display:grid; grid-template-columns:minmax(0,1.15fr) minmax(0,1fr); gap:14px; align-items:start }
@media (max-width:880px) { .sim-grid { grid-template-columns:minmax(0,1fr) } }
tr.sel td.pos { box-shadow:none }
.sim-lado { display:grid; gap:14px; position:sticky; top:52px } @media (max-width:880px) { .sim-lado { position:static } }
.sj { display:grid; grid-template-columns:minmax(0,1fr) auto minmax(0,1fr); gap:6px; align-items:center; padding:8px 0; border-top:1px solid var(--app-line) }
.sj-dia { font-size:.72rem; font-weight:700; letter-spacing:.05em; text-transform:uppercase; color:var(--app-mut); padding:12px 0 4px }
.sj button.lado { all:unset; cursor:pointer; display:flex; align-items:center; gap:8px; padding:7px 9px; border-radius:10px; background:var(--app-bg); min-width:0; font-weight:600; font-size:.86rem }
.sj button.lado.r { flex-direction:row-reverse; text-align:right }
.sj button.lado img { width:26px; height:26px; object-fit:contain; flex:none }
.sj button.lado .nm { display:grid; min-width:0 } .sj button.lado .nm b { overflow:hidden; text-overflow:ellipsis; white-space:nowrap } .sj button.lado .nm small { color:var(--app-mut); font-weight:600; font-size:.72rem }
.sj button.lado.ven { background:var(--accent); color:var(--no-accent,#fff) } .sj button.lado.ven small { color:inherit; opacity:.85 }
.sj .pl { display:flex; align-items:center; gap:4px } .sj .pl input { width:44px; font:inherit; font-size:.9rem; text-align:center; padding:6px 2px; border-radius:8px; border:1px solid var(--app-line); background:var(--app-card); color:var(--app-fg) }
.sj .pl span { color:var(--app-mut); font-size:.8rem }
.sj .hr { grid-column:1 / -1; font-size:.72rem; color:var(--app-mut) }
.st td.pos { width:2em } .st tr.pi td { color:var(--app-mut) }
@media (max-width:620px) {
  .cards { grid-template-columns:minmax(0,1fr) }
  .panel { padding:14px 12px !important }
  .sj { gap:5px } .sj .pl { gap:3px } .sj .pl input { width:40px }
  .sj button.lado { display:grid; grid-template-columns:auto minmax(0,1fr); gap:3px 6px; padding:7px 8px } .sj button.lado.r { grid-template-columns:minmax(0,1fr) auto }
  .sj button.lado .nm { display:contents } .sj button.lado .nm b { grid-column:1 / -1; grid-row:2; font-size:.8rem } .sj button.lado .nm small { grid-row:1; align-self:center }
  .sj button.lado img { width:24px; height:24px; grid-row:1 } .sj button.lado.r img { grid-column:2 } .sj button.lado.r .nm small { grid-column:1 }
  #series .ser { grid-template-columns:minmax(0,1fr) 38px minmax(0,1fr); gap:2px; font-size:.82rem } #series .ser .tm { font-size:.82rem } #series .ser button { padding:6px 3px !important; gap:4px !important } #series .ser .p { font-size:.78rem }
  #series .ser button .tm { gap:5px } #series .ser button .tm img { width:20px; height:20px }
  .jg { grid-template-columns:minmax(0,1fr) 80px minmax(0,1fr) !important; gap:5px !important } .jg .t { font-size:.78rem !important; gap:5px !important }
  html[data-liga=nba] .lg-barra .app-tabs button { font-size:.8rem !important; padding-inline:6px !important }
  html[data-liga=nba] .lg-barra .app-tabs { gap:0 !important }
  html[data-liga=nba] .filters { gap:6px } html[data-liga=nba] .filters select { padding-inline:8px 2px !important; font-size:.84rem !important } html[data-liga=nba] .filters button { padding-inline:10px !important; font-size:.84rem !important }
  html[data-liga=nba] #v-chances th { white-space:normal; letter-spacing:.02em; vertical-align:bottom } html[data-liga=nba] #v-chances :is(td,th) { padding-inline:3px !important } #v-chances td { font-size:.8rem } #v-chances .tm { gap:5px } #v-chances td .tm img { width:22px; height:22px }
}
.sj .pl input { appearance:textfield; -moz-appearance:textfield } .sj .pl input::-webkit-inner-spin-button, .sj .pl input::-webkit-outer-spin-button { appearance:none; margin:0 }
@media (max-width:620px) { .filters { flex-wrap:wrap } .filters label { flex:1 1 0 } .filters:has(#l-per:not([hidden])) #l-time { flex:1 0 100% } }
@media (max-width:380px) {
  html[data-liga=nba] .lg-barra .app-tabs button { font-size:.74rem !important; padding-inline:4px !important }
  .jg .t { flex-direction:column; align-items:flex-start !important; gap:2px !important } .jg .t.r { align-items:flex-end !important } .jg .t .tm { flex-direction:column !important; align-items:flex-start !important; gap:2px } .jg .t.r .tm { align-items:flex-end !important }
  #series .ser .tm { font-size:.72rem } #series .ser button .tm img { width:17px; height:17px } #series .ser button .tm { gap:3px }
  .sj button.lado .nm b { font-size:.72rem } .sj .pl input { width:36px } .sj button.lado { padding:6px }
  #v-chances td { font-size:.74rem } #v-chances td .tm img { width:18px; height:18px } table :is(td,th) { padding-inline:4px !important }
}
@media (max-width:345px) {
  html[data-liga=nba] .lg-barra .app-tabs button { font-size:.7rem !important; padding-inline:3px !important } .lg-topo { font-size:.74rem }
  #v-chances :is(td,th):nth-child(6) { display:none } .tbl-wrap .tm img { width:20px; height:20px } .tbl-wrap .tm { gap:5px }
  #series .ser { grid-template-columns:minmax(0,1fr) 32px minmax(0,1fr) } #series .ser .tm { font-size:.66rem } #series .ser .sd { font-size:.62rem; margin:0 } #series .ser button { padding-inline:1px !important; gap:2px !important }
  .sj button.lado .nm b { font-size:.64rem }
}
</style>
<script>(function () { /* claro ou escuro conforme o sistema, e troca na hora se o sistema mudar (25/12/2026) */
  var r = document.documentElement, m = window.matchMedia('(prefers-color-scheme: dark)');
  function tema() { r.dataset.theme = m.matches ? 'dark' : 'light'; }
  r.dataset.liga = "nba"; tema(); if (m.addEventListener) m.addEventListener('change', tema); else m.addListener(tema); })();</script>
<link rel="stylesheet" href="../comum/app.css">
<link rel="stylesheet" href="../comum/liga.css">
<link rel="icon" type="image/png" href="../logos/icones/nba.png">
</head>
<body>
<script>/* sem @ com PIN, o palpite não fica guardado: a página recarregada começa em branco (01/01/2027) */
try { if (!localStorage.getItem('palpites-usuario') || !/^[0-9]{4}$/.test(localStorage.getItem('palpites-pin') || '')) for (const k of ["nba-sim:2027", "nba-po:2027"]) localStorage.removeItem(k); } catch (e) {}</script>
<script type="application/json" id="br-data">__DATA__</script>
<div class="wrap">
  <header><a class="app-home" href="../"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>Tabelas e simuladores</a><h1>NBA 2026-27</h1><p class="sub" id="base"></p></header>
  <nav class="app-tabs" role="tablist" id="abas">
    <button type="button" data-v="class">Tabela</button>
    <button type="button" data-v="jogos">Jogos</button>
    <button type="button" data-v="chances">Chances</button>
    <button type="button" data-v="sim">Simulador</button>
    <button type="button" data-v="po">Playoffs</button>
  </nav>
  <div class="filters" role="search">
    <label id="l-time">Time<select id="s-time" aria-label="Time"><option value="">Todos os times</option></select></label>
    <label id="l-per">Período<select id="s-per" aria-label="Período"></select></label>
    <button type="button" id="f-limpa">Limpar</button>
  </div>
  <section class="view" id="v-class"><div class="duas" id="classif"></div></section>
  <section class="view" id="v-jogos" hidden><section class="panel"><h2>Próximos jogos</h2><div class="jg-lista" id="jogos"></div><button type="button" class="btn" id="j-mais" hidden>Mostrar mais jogos</button></section></section>
  <section class="view" id="v-chances" hidden><div class="cards" id="cards"></div><div class="duas" id="chances"></div></section>
  <section class="view" id="v-sim" hidden>
    <section class="panel">
      <h2>Simulador</h2>
      <details class="app-info"><summary>Como usar</summary><p class="sub">Toque no vencedor de cada jogo (a porcentagem é a chance no modelo) ou digite o placar; a classificação muda na hora. Ao tocar num time, o placar é preenchido sozinho: o placar projetado quando o vencedor é o favorito; na zebra, vitória por 3 pontos. Toque de novo para limpar. "Sortear resultados" sorteia de novo todos os jogos do filtro escolhido (período e time), pelas chances de cada um: a cada toque sai uma temporada diferente. "Completar com a projeção" só preenche os jogos sem palpite. Para guardar os palpites e ver em qualquer aparelho, entre com um @ e um PIN de 4 números (criado na primeira vez, sem e-mail) no campo do Simulador; cada mudança é salva sozinha. Desempate simplificado: confronto direto entre os empatados, campanha na conferência.</p></details>
      <div class="sim-tools">
        <button type="button" class="btn pri" id="s-proj">Completar com a projeção</button>
        <button type="button" class="btn" id="s-sort">Sortear resultados</button>
        <button type="button" class="btn" id="s-limpa">Limpar tudo</button>
        <button type="button" class="btn" id="s-link">Copiar link do palpite</button>
      </div>
      <p class="sub" id="s-cont"></p>
    </section>
    <div class="sim-grid">
      <section class="panel"><div id="s-jogos"></div><button type="button" class="btn" id="s-mais" hidden>Mostrar mais jogos</button></section>
      <div class="sim-lado" id="s-tab"></div>
    </div>
  </section>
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
  let ESC = {}, FT = ''; try { FT = sessionStorage.getItem('nba-filtro') || ''; } catch (e) {}
  const T = Object.fromEntries(D.tabela.map((r) => [r.time, r]));
  const apelido = (t) => t === 'Portland Trail Blazers' ? 'Trail Blazers' : t.split(' ').pop();
  // campanha atual (V-D) embaixo do nome na lista de jogos (27/12/2026)
  function campanha(s, t) {
    const r = T[t], nm = s.lastChild; if (!r || r.V == null || !nm) return;
    const n = el('span', 'n'); s.replaceChild(n, nm);
    if (nm.nodeType === 3) el('span', null, nm.textContent, n); else n.appendChild(nm);
    el('small', null, `${r.V}-${r.D}`, n);
  }
  function tm(t, pai, curto) {
    const s = el('span', 'tm', null, pai);
    if (ESC[t]) { const im = el('img', null, null, s); im.src = ESC[t]; im.alt = ''; im.loading = 'lazy'; }
    el('span', null, curto ? apelido(t) : t, s); s.title = 'Filtrar ' + t; s.dataset.t = t;
    if (FT === t) { const tr = pai.closest && pai.closest('tr'); if (tr) tr.classList.add('sel'); }
    return s;
  }
  $('base').textContent = `Atualizado em ${M.gerado} · ${ptn(M.jogos_feitos)} jogos disputados, ${ptn(M.jogos_faltam)} a disputar${M.nota ? ' · ' + M.nota : ''}`;
  $('m1').textContent = `Modelo ${M.versao}. A temporada regular é sorteada ${ptn(M.N)} vezes; em cada uma, a classificação final define o play-in e a chave dos playoffs, que também são sorteados.`;
  $('m-mercado').textContent = `Mercado: nos jogos com linha de aposta, a margem é ${Math.round(100 - 100 * M.peso_mercado)}% do modelo e ${Math.round(100 * M.peso_mercado)}% da linha (spread) com o sinal trocado; o peso se ajusta sozinho conforme quem acerta mais (entre 25% e 85%, começa em 50%).` + (M.linhas_fonte ? ` Fonte: ${M.linhas_fonte}.` : '');
  $('m-brier').textContent = M.brier_n ? `Acerto do modelo: ${ptn(M.brier_n)} jogos, Brier ${M.brier.toLocaleString('pt-BR', { minimumFractionDigits: 3 })} (chutar 50% dá 0,25).` : 'Acerto do modelo: as chances dos próximos jogos são gravadas antes de cada jogo; o Brier aparece quando houver resultados.';

  const confs = () => (FT && T[FT] && T[FT].conf === 'West' ? ['West', 'East'] : ['East', 'West']);   // a do time filtrado primeiro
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
    for (const cf of confs()) {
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
        el('td', 'mut esc-cel', `${r.V_final}-${r.D_final}`, tr);
        el('td', 'forte', pct(r.p_playoffs), tr);
      }
    }
  }
  function jogos() {
    const box = $('jogos'); box.replaceChildren();
    $('v-jogos').querySelector('h2').textContent = FT ? `Próximos jogos · ${FT}` : 'Próximos jogos';
    let lista;
    if (JG.length) {                           // time e período da barra de filtros (com linha de aposta nos próximos 3 dias)
      const ja = new Map(D.prox.map((j) => [j.inicio + j.mandante, j]));
      const todos = filtrados(); $('j-mais').hidden = todos.length <= limJ;
      lista = todos.slice(0, limJ).map((g) => ja.get(g.ini + S.times[g.h]) ||
        { inicio: g.ini, mandante: S.times[g.h], visitante: S.times[g.a], p_mandante: Math.round(g.p * 1000) / 10, p_visitante: Math.round((1 - g.p) * 1000) / 10 });
    } else lista = D.prox.filter((j) => !FT || j.mandante === FT || j.visitante === FT);
    if (!lista.length) { el('p', 'vazio', JG.length ? 'Nenhum jogo para este filtro. Escolha um período maior.' : 'Nenhum jogo marcado.', box); return; }
    const DIAS = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb']; let dia = null;
    for (const j of lista) {
      const dt = new Date(j.inicio + ':00-03:00');
      const fd = `${DIAS[dt.getDay()]} ${String(dt.getDate()).padStart(2, '0')}/${String(dt.getMonth() + 1).padStart(2, '0')}`;
      if (fd !== dia) { dia = fd; el('div', 'jg-dia', fd, box); }
      const row = el('div', 'jg ' + (j.p_visitante >= j.p_mandante ? 'fav-a' : 'fav-c'), null, box);
      const a = el('div', 't', null, row); campanha(tm(j.visitante, a, true), j.visitante);
      const m = el('div', 'm', null, row); el('span', null, `${dt.getHours()}h${dt.getMinutes() ? String(dt.getMinutes()).padStart(2, '0') : ''} · @`, m);
      const pb = el('div', 'pb', null, m); el('b', 'a', null, pb).style.width = j.p_visitante + '%'; el('b', 'c', null, pb).style.width = j.p_mandante + '%';
      const pp = el('div', 'pp', null, m); el('span', null, Math.round(j.p_visitante) + '%', pp); el('span', null, '', pp); el('span', null, (100 - Math.round(j.p_visitante)) + '%', pp);
      const h = el('div', 't r', null, row); const s = tm(j.mandante, h, true); s.style.flexDirection = 'row-reverse'; campanha(s, j.mandante);
      row.title = j.spread != null ? `Linha: ${j.spread < 0 ? j.mandante : j.visitante} −${Math.abs(j.spread)}` : '';
    }
  }
  function chances() {
    const box = $('chances'); box.replaceChildren();
    for (const cf of confs()) {
      const p = el('section', 'panel', null, box); el('h2', null, cf === 'East' ? 'Leste' : 'Oeste', p);
      el('p', 'sub', `Em ${ptn(M.N)} temporadas sorteadas: chance de cada fase.`, p);
      const tw = el('div', 'tbl-wrap', null, p); const t = el('table', null, null, tw);
      const hr = el('tr', null, null, el('thead', null, null, t));
      [['Time', 'l'], ['Top 6', 'esc-cel'], ['Play-in', 'esc-cel'], ['Playoffs', ''], ['2ª rod.', 'esc-cel'], ['Final conf.', ''], ['Finais', ''], ['Título', '']].forEach(([x, c]) => el('th', c, x, hr));
      const tb = el('tbody', null, null, t);
      for (const r of D.tabela.filter((x) => x.conf === cf).sort((x, y) => y.p_titulo - x.p_titulo || y.p_playoffs - x.p_playoffs)) {
        const tr = el('tr', null, null, tb); tm(r.time, el('td', 'l', null, tr), true);
        el('td', 'esc-cel', pct(r.p_top6), tr); el('td', 'mut esc-cel', pct(r.p_playin), tr); el('td', null, pct(r.p_playoffs), tr);
        el('td', 'esc-cel', pct(r.p_r2), tr); el('td', null, pct(r.p_cf), tr); el('td', null, pct(r.p_final), tr); el('td', 'forte', pct(r.p_titulo), tr);
      }
    }
  }
  // ---- chave real dos playoffs (modo playoffs, depois de 11/04/2027)
  // antes dos playoffs a chave usa os seeds projetados (média de vitórias), sem jogos reais: dá para simular a chave toda
  const PO0 = D.po || {}; const PKEY = 'nba-po:2027';
  const PO = PO0.ativo ? PO0 : { ...PO0, seeds: { East: D.proj.East, West: D.proj.West }, series: [], playin: [] };
  let picks = {}; try { picks = JSON.parse(localStorage.getItem(PKEY) || '{}') || {}; } catch (e) {}
  const salvaP = () => { try { localStorage.setItem(PKEY, JSON.stringify(picks)); } catch (e) {} };
  let poModo = null;                       // 'proj' = completa vazios com o favorito; 'sorteio' = sorteia tudo
  const Phi = (z) => { const t = 1 / (1 + 0.3275911 * Math.abs(z / Math.SQRT2)); const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-z * z / 2); return z >= 0 ? 0.5 * (1 + y) : 0.5 * (1 - y); };
  const pCasa = (a, b) => Phi((T[a].forca - T[b].forca + M.hfa) / M.sd);
  const real = (a, b) => (PO.series || []).find((x) => (x.a === a && x.b === b) || (x.a === b && x.b === a));
  function pSerie(a, b, wa, wb) {             // a com mando; chance de a vencer a partir de wa x wb
    const casa = [1, 1, 0, 0, 1, 0, 1]; let dist = [1];
    for (let g = wa + wb; g < 7; g++) { const q = casa[g] ? pCasa(a, b) : 1 - pCasa(b, a); const nd = new Array(dist.length + 1).fill(0); dist.forEach((v, i) => { nd[i + 1] += v * q; nd[i] += v * (1 - q); }); dist = nd; }
    return dist.reduce((s, v, i) => s + (wa + i >= 4 ? v : 0), 0);
  }
  // vencedor pelo placar: série = quem chega a 4 vitórias; play-in = quem faz mais pontos
  function vencedorSc(tipo, h, v, sc) {
    if (sc[h] == null || sc[v] == null) return null;
    if (tipo === 'jogo') return sc[h] === sc[v] ? null : sc[h] > sc[v] ? h : v;
    return sc[h] === 4 && sc[v] < 4 ? h : sc[v] === 4 && sc[h] < 4 ? v : null;
  }
  function chave() {
    const box = $('series'); box.replaceChildren();
    // botões da chave, como na NFL e na Champions (21/12/2026)
    const ferr = el('section', 'panel', null, box); el('h2', null, 'Simulador dos playoffs', ferr);
    const tools = el('div', 'sim-tools', null, ferr);
    for (const [txt, cls, modo] of [['Completar vazios com a projeção', 'btn pri', 'proj'], ['Sortear resultados', 'btn', 'sorteio'], ['Limpar tudo', 'btn', 'limpa']]) {
      const b = el('button', cls, txt, tools); b.type = 'button';
      if (modo === 'sorteio') b.title = 'Cada toque sorteia de novo todos os confrontos, pelas chances de cada um';
      b.addEventListener('click', () => { if (modo !== 'proj') picks = {}; poModo = modo === 'limpa' ? null : modo; salvaP(); chave(); });
    }
    if (!PO.ativo) { ferr.insertBefore(el('p', 'sub', 'A temporada regular ainda não acabou: a chave parte dos seeds projetados e mostra a chance de cada série. Toque no time que vence cada confronto para simular a chave toda (inclusive o play-in); o palpite fica salvo com o @ e o PIN, e quando os playoffs começarem a chave real passa a valer.'), tools); }
    const seedDe = {}; for (const cf of ['East', 'West']) (PO.seeds[cf] || []).forEach((t, i) => { seedDe[t] = i + 1; });
    function confronto(pai, id, a, b, tipo) {  // tipo: 'jogo' (play-in) ou 'serie'
      const card = el('div', 'ser' + (FT && (a === FT || b === FT) ? ' sel' : ''), null, pai);
      if (!a || !b) { el('div', 'tm', a ? apelido(a) : 'A definir', card); el('div', 'p', '', card); el('div', 'tm r', b ? apelido(b) : 'A definir', card); return null; }
      const [h, v] = tipo === 'final' ? (T[a].V >= T[b].V ? [a, b] : [b, a]) : (seedDe[a] <= seedDe[b] ? [a, b] : [b, a]);
      let fixo = null, txt, ph;
      if (tipo === 'jogo') {
        const g = (PO.playin || []).find((x) => (x.mandante === h && x.visitante === v) || (x.mandante === v && x.visitante === h));
        if (g && g.pm != null) { fixo = g.pm > g.pv ? g.mandante : g.visitante; txt = `${g.pm > g.pv ? g.pm : g.pv} x ${g.pm > g.pv ? g.pv : g.pm}`; }
        ph = pCasa(h, v);
      } else {
        const r = real(h, v); const wa = r ? (r.a === h ? r.wa : r.wb) : 0, wb = r ? (r.a === h ? r.wb : r.wa) : 0;
        if (wa === 4) fixo = h; if (wb === 4) fixo = v;
        ph = pSerie(h, v, wa, wb); txt = r ? `${wa}-${wb}` : '';
      }
      const sc = PO.ativo && !fixo ? (picks[id + '#'] || {}) : {};
      const vs = vencedorSc(tipo, h, v, sc); if (vs) picks[id] = vs;
      let pk = fixo || picks[id]; if (pk !== h && pk !== v) { pk = null; delete picks[id]; }
      if (!pk && poModo) { pk = poModo === 'proj' ? (ph >= 0.5 ? h : v) : (Math.random() < ph ? h : v); picks[id] = pk; }
      for (const [t, p, dir] of [[h, ph, false], [v, 1 - ph, true]]) {
        const lado = el('button', 'tm' + (dir ? ' r' : ''), null, card); lado.type = 'button';
        lado.style.cssText = `all:unset;cursor:${fixo ? 'default' : 'pointer'};display:inline-flex;align-items:center;gap:6px;min-width:0;${dir ? 'justify-content:flex-end;' : ''}padding:6px 8px;border-radius:10px;${pk === t ? 'background:var(--accent);color:var(--no-accent,#fff);' : ''}`;
        const parts = [el('span', 'sd', (seedDe[t] || '') + 'º'), null]; const nm = document.createElement('span'); tm(t, nm, true);
        if (dir) lado.append(nm, parts[0]); else lado.append(parts[0], nm);
        if (!fixo) lado.addEventListener('click', () => { if (picks[id] === t) delete picks[id]; else picks[id] = t; delete picks[id + '#']; salvaP(); chave(); });
        if (!dir) el('div', 'p', fixo ? (txt || 'fim') : `${txt ? txt + ' · ' : ''}${Math.round(p * 100)}%`, card);
      }
      if (PO.ativo && !fixo) {              // placar: série até 4 vitórias; play-in, pontos do jogo
        const row = el('div', 'scores', null, card); const cur = picks[id + '#'] || {};
        [h, v].forEach((t, k) => {
          if (k) el('span', null, '×', row);
          const i = el('input', null, null, row); i.type = 'number'; i.min = '0'; i.max = tipo === 'jogo' ? '300' : '4'; i.inputMode = 'numeric';
          i.setAttribute('aria-label', (tipo === 'jogo' ? 'Pontos de ' : 'Vitórias de ') + apelido(t)); if (cur[t] != null) i.value = String(cur[t]);
          i.addEventListener('change', () => {
            const x = i.value === '' ? null : Math.max(0, Math.min(+i.max, Math.round(+i.value)));
            const nv = { ...(picks[id + '#'] || {}) }; if (x == null) delete nv[t]; else nv[t] = x;
            if (Object.keys(nv).length) picks[id + '#'] = nv; else delete picks[id + '#'];
            chave(); salvaP();
          });
        });
      }
      return pk;
    }
    const camp = {};
    for (const cf of confs()) {
      const S = PO.seeds[cf] || []; const P = (k) => S[k - 1]; const c = cf[0];
      const pn = el('section', 'panel', null, box); el('h2', null, cf === 'East' ? 'Leste' : 'Oeste', pn);
      el('h3', null, 'Play-in', pn);
      const w78 = confronto(pn, c + 'pi78', P(7), P(8), 'jogo');
      const w910 = confronto(pn, c + 'pi910', P(9), P(10), 'jogo');
      const l78 = w78 ? (w78 === P(7) ? P(8) : P(7)) : null;
      const s8 = confronto(pn, c + 'pi8', l78, w910, 'jogo');
      const sd = { 1: P(1), 2: P(2), 3: P(3), 4: P(4), 5: P(5), 6: P(6), 7: w78, 8: s8 };
      if (w78) seedDe[w78] = 7; if (s8) seedDe[s8] = 8;
      el('h3', null, '1ª rodada', pn);
      const r1 = {}; for (const [a, b] of [[1, 8], [4, 5], [3, 6], [2, 7]]) r1[a] = confronto(pn, c + 'r1-' + a, sd[a], sd[b], 'serie');
      el('h3', null, 'Semifinal de conferência', pn);
      const s1 = confronto(pn, c + 'r2-1', r1[1], r1[4], 'serie'), s2 = confronto(pn, c + 'r2-2', r1[2], r1[3], 'serie');
      el('h3', null, 'Final de conferência', pn);
      camp[cf] = confronto(pn, c + 'cf', s1, s2, 'serie');
    }
    const fn = el('section', 'panel', null, box); el('h2', null, 'Finais da NBA', fn);
    const ch = confronto(fn, 'final', camp.East, camp.West, 'final');
    if (poModo) { poModo = null; salvaP(); }
    el('p', 'sub', ch ? `Campeão nesta chave: ${ch}` : 'Toque no time que avança em cada confronto; jogos e séries já decididos ficam fixos com o resultado real. A porcentagem é a chance de cada time seguir (nas séries, a partir do placar real da série).', fn);
  }
  function series() { chave(); }
  // ---- simulador com placares
  const S = D.sim; const NT = S.times.length; const IDX = Object.fromEntries(S.times.map((t, i) => [t, i]));
  const SKEY = 'nba-sim:2027';
  let palp = {}; try { palp = JSON.parse(localStorage.getItem(SKEY) || '{}') || {}; } catch (e) {}
  try { const h = decodeURIComponent(location.hash.slice(1)); if (h.startsWith('p=')) { palp = {}; for (const x of h.slice(2).split(',')) { const [id, v, m] = x.split('.'); if (id && +v !== +m) palp[parseInt(id, 36)] = [+v, +m]; } history.replaceState(null, '', location.pathname); localStorage.setItem(SKEY, JSON.stringify(palp)); localStorage.setItem('nba-aba', 'sim'); } } catch (e) {}
  const salva = () => { try { localStorage.setItem(SKEY, JSON.stringify(palp)); } catch (e) {} };
  const JG = S.jogos.map((g) => ({ id: g[0], ini: g[1], h: g[2], a: g[3], p: g[4], mu: g[5] }));
  for (const k of Object.keys(palp)) if (!JG.some((g) => String(g.id) === String(k))) delete palp[k];
  function proj(g) {                         // [visitante, mandante]
    const tot = Math.round((S.pf[g.h] + S.pa[g.a] + S.pf[g.a] + S.pa[g.h]) / 2), dif = Math.max(1, Math.round(Math.abs(g.mu)));
    const perd = Math.round((tot - dif) / 2), ven = perd + dif; return g.mu >= 0 ? [perd, ven] : [ven, perd];
  }
  function pelo(g, mandanteVence) {
    const pr = proj(g); if ((pr[1] > pr[0]) === mandanteVence) return pr;
    const tot = pr[0] + pr[1], perd = Math.round((tot - 3) / 2); return mandanteVence ? [perd, perd + 3] : [perd + 3, perd];
  }
  const gauss = () => { let u = 0, v = 0; while (!u) u = Math.random(); while (!v) v = Math.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); };
  function sorteia(g) {
    let m = Math.round(g.mu + 12.5 * gauss()); if (m === 0) m = Math.random() < 0.5 ? 1 : -1;
    const tot = Math.round((S.pf[g.h] + S.pa[g.a] + S.pf[g.a] + S.pa[g.h]) / 2 + 12 * gauss()), perd = Math.round((tot - Math.abs(m)) / 2);
    return m > 0 ? [perd, perd + m] : [perd - m, perd];
  }
  function classSim() {
    const W = S.W.slice(), G = S.G.slice(), CW = S.CW.slice(), CG = S.CG.slice(); const H = {};
    for (const [a, b, n] of S.h2h) H[a + '-' + b] = n;
    let n = 0;
    for (const g of JG) {
      const r = palp[g.id]; if (!r) continue; n++;
      const mv = r[1] > r[0], w = mv ? g.h : g.a, l = mv ? g.a : g.h;
      W[w]++; G[w]++; G[l]++; H[w + '-' + l] = (H[w + '-' + l] || 0) + 1;
      if (S.conf[g.h] === S.conf[g.a]) { CW[w]++; CG[w]++; CG[l]++; }
    }
    const out = {};
    for (const ci of [0, 1]) {
      const m = [...Array(NT).keys()].filter((t) => S.conf[t] === ci);
      const pct = (t) => W[t] / Math.max(G[t], 1);
      m.sort((x, y) => pct(y) - pct(x) || W[y] - W[x]);
      const res = []; let k = 0;
      while (k < m.length) {
        let g = [m[k]]; while (k + g.length < m.length && pct(m[k + g.length]) === pct(g[0])) g.push(m[k + g.length]);
        if (g.length > 1) {
          const ch = (x) => { let w = 0, j = 0; for (const y of g) if (y !== x) { w += H[x + '-' + y] || 0; j += (H[x + '-' + y] || 0) + (H[y + '-' + x] || 0); } return [j ? w / j : 0.5, CW[x] / Math.max(CG[x], 1)]; };
          g = g.slice().sort((x, y) => { const a = ch(x), b = ch(y); return b[0] - a[0] || b[1] - a[1] || S.times[x].localeCompare(S.times[y]); });
        }
        res.push(...g); k += g.length;
      }
      out[ci] = res.map((t) => ({ t, V: W[t], D: G[t] - W[t] }));
    }
    return [out, n];
  }
  for (const t of S.times) { const o = el('option', null, t, $('s-time')); o.value = t; }
  const MES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
  const meses = [...new Set(JG.map((g) => g.ini.slice(0, 7)))];
  [['7', 'Próximos 7 dias'], ['30', 'Próximos 30 dias'], ...meses.map((m) => [m, `${MES[+m.slice(5) - 1]}/${m.slice(0, 4)}`]), ['tudo', 'Temporada inteira']].forEach(([v, t]) => { const o = el('option', null, t, $('s-per')); o.value = v; });
  let limite = 80, limJ = 60;
  try { const v = sessionStorage.getItem('nba-periodo'); if (v && [...$('s-per').options].some((o) => o.value === v)) $('s-per').value = v; } catch (e) {}
  $('j-mais').onclick = () => { limJ += 100; jogos(); };
  $('s-mais').onclick = () => { limite += 120; simJogos(); };
  function filtrados() {
    const t = $('s-time').value, p = $('s-per').value, agora = new Date();
    return JG.filter((g) => {
      if (t && S.times[g.h] !== t && S.times[g.a] !== t) return false;
      if (p === 'tudo') return true;
      if (p.length === 7) return g.ini.startsWith(p);
      return new Date(g.ini + ':00-03:00') - agora < (+p) * 864e5;
    });
  }
  function simJogos() {
    const box = $('s-jogos'); box.replaceChildren(); const lista = filtrados();
    const DIAS = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb']; let dia = null;
    for (const g of lista.slice(0, limite)) {
      const dt = new Date(g.ini + ':00-03:00'); const fd = `${DIAS[dt.getDay()]} ${String(dt.getDate()).padStart(2, '0')}/${String(dt.getMonth() + 1).padStart(2, '0')}`;
      if (fd !== dia) { dia = fd; el('div', 'sj-dia', fd, box); }
      const r = palp[g.id]; const row = el('div', 'sj', null, box);
      const bt = (t, p, mandante) => {
        const b = el('button', 'lado' + (mandante ? ' r' : '') + (r && ((r[1] > r[0]) === mandante) ? ' ven' : ''), null, row); b.type = 'button';
        if (ESC[S.times[t]]) { const im = el('img', null, null, b); im.src = ESC[S.times[t]]; im.alt = ''; }
        const nm = el('span', 'nm', null, b); el('b', null, apelido(S.times[t]), nm); el('small', null, (mandante ? 100 - Math.round((1 - p) * 100) : Math.round(p * 100)) + '%', nm);
        b.addEventListener('click', () => { const ja = r && ((r[1] > r[0]) === mandante); if (ja) delete palp[g.id]; else palp[g.id] = pelo(g, mandante); salva(); simJogos(); simTab(); });
      };
      bt(g.a, 1 - g.p, false);
      const pl = el('div', 'pl', null, row);
      const iv = el('input', null, null, pl); el('span', null, '@', pl); const im = el('input', null, null, pl);
      for (const [inp, k] of [[iv, 0], [im, 1]]) { inp.type = 'number'; inp.inputMode = 'numeric'; inp.min = 0; inp.max = 200; inp.value = r ? r[k] : ''; inp.placeholder = String(proj(g)[k]);
        inp.addEventListener('change', () => {
          const v = parseInt(iv.value, 10), m = parseInt(im.value, 10);
          if (Number.isFinite(v) && Number.isFinite(m) && v !== m) palp[g.id] = [v, m];
          else if (iv.value === '' && im.value === '') delete palp[g.id];
          else return;                       // placar incompleto (ou empate): espera o outro número
          salva(); simJogos(); simTab();
        }); }
      bt(g.h, g.p, true);
      el('div', 'hr', `${dt.getHours()}h${dt.getMinutes() ? String(dt.getMinutes()).padStart(2, '0') : ''} · projeção ${apelido(S.times[g.a])} ${proj(g)[0]} x ${proj(g)[1]} ${apelido(S.times[g.h])}`, row);
    }
    if (!lista.length) el('p', 'vazio', 'Nenhum jogo para este filtro.', box);
    $('s-mais').hidden = lista.length <= limite;
  }
  function simTab() {
    const [cl, n] = classSim(); $('s-cont').textContent = `${n} de ${JG.length} jogos preenchidos. Os vazios ficam de fora da sua classificação.`;
    const box = $('s-tab'); box.replaceChildren();
    for (const ci of confs().map((c) => (c === 'West' ? 1 : 0))) {
      const p = el('section', 'panel', null, box); el('h2', null, `Sua classificação · ${ci ? 'Oeste' : 'Leste'}`, p);
      const t = el('table', 'st', null, el('div', 'tbl-wrap', null, p)); const hr = el('tr', null, null, el('thead', null, null, t));
      [['#', ''], ['Time', 'l'], ['V-D', ''], ['Situação', 'esc-cel']].forEach(([x, c]) => el('th', c, x, hr));
      const tb = el('tbody', null, null, t);
      cl[ci].forEach((x, i) => {
        const tr = el('tr', i < 6 ? 'z1' : i < 10 ? 'z2 pi' : '', null, tb); if (i === 10) tr.classList.add('sep');
        el('td', 'pos', String(i + 1), tr); tm(S.times[x.t], el('td', 'l', null, tr), true); el('td', 'forte', `${x.V}-${x.D}`, tr);
        el('td', 'mut esc-cel', i < 6 ? 'playoffs' : i < 10 ? 'play-in' : '', tr);
      });
      const r = cl[ci].map((x) => apelido(S.times[x.t]));
      el('p', 'sub', `Play-in: ${r[6]} x ${r[7]} (vencedor é o 7º) e ${r[8]} x ${r[9]}; perdedor do primeiro x vencedor do segundo pela 8ª vaga. 1ª rodada: ${r[0]} x 8º, ${r[3]} x ${r[4]}, ${r[2]} x ${r[5]}, ${r[1]} x 7º.`, p);
    }
  }
  $('s-proj').onclick = () => { for (const g of filtrados()) if (!palp[g.id]) palp[g.id] = proj(g); salva(); simJogos(); simTab(); };
  $('s-sort').onclick = () => { for (const g of filtrados()) palp[g.id] = sorteia(g); salva(); simJogos(); simTab(); };   // a cada clique, um sorteio novo
  $('s-limpa').onclick = () => { palp = {}; salva(); simJogos(); simTab(); };
  $('s-link').onclick = () => {
    const txt = location.origin + location.pathname + '#p=' + Object.entries(palp).map(([id, r]) => `${(+id).toString(36)}.${r[0]}.${r[1]}`).join(',');
    try { navigator.clipboard.writeText(txt).then(() => { $('s-link').textContent = 'Link copiado'; setTimeout(() => { $('s-link').textContent = 'Copiar link do palpite'; }, 1800); }); } catch (e) { prompt('Copie o link:', txt); }
  };

  let aba = 'class'; try { aba = localStorage.getItem('nba-aba') || 'class'; } catch (e) {}
  if (PO.ativo) {                            // temporada regular encerrada: abre nos playoffs, sem o simulador de jogos
    document.querySelector('#abas [data-v="sim"]').style.display = 'none'; if (aba === 'sim' || aba === 'class') aba = 'po';
  }
  function mostra(v) {
    aba = v; try { localStorage.setItem('nba-aba', v); } catch (e) {}
    for (const b of $('abas').children) b.setAttribute('aria-selected', String(b.dataset.v === v));
    for (const k of ['class', 'jogos', 'chances', 'po', 'sim']) $('v-' + k).hidden = k !== v;
    $('l-per').hidden = !JG.length || (v !== 'jogos' && v !== 'sim');       // o período só existe onde há lista de jogos
  }
  for (const b of $('abas').children) b.addEventListener('click', () => mostra(b.dataset.v));
  function render() { cards(); classif(); jogos(); chances(); series(); simJogos(); simTab(); }
  // clicar no escudo ou no nome de um time filtra o time em todas as abas (clicar de novo tira o filtro)
  function filtra(t) {
    FT = t || ''; try { sessionStorage.setItem('nba-filtro', FT); } catch (e) {}
    if (FT && !S.times.includes(FT)) FT = '';
    $('s-time').value = FT; limite = 80; limJ = 60;
    render();
  }
  document.addEventListener('click', (e) => {
    const s = e.target.closest && e.target.closest('[data-t]'); if (!s || s.closest('button')) return;
    filtra(FT === s.dataset.t ? '' : s.dataset.t);
  });
  $('s-per').onchange = () => { limite = 80; limJ = 60; try { sessionStorage.setItem('nba-periodo', $('s-per').value); } catch (e) {} jogos(); simJogos(); };
  $('f-limpa').onclick = () => { $('s-per').value = '7'; try { sessionStorage.removeItem('nba-periodo'); } catch (e) {} filtra(''); };
  $('s-time').onchange = () => filtra($('s-time').value);
  fetch('escudos/escudos.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : {})).then((m) => { ESC = m || {}; render(); }).catch(() => {});
  filtra(FT); mostra(['class', 'jogos', 'chances', 'po', 'sim'].includes(aba) ? aba : 'class');
})();
</script>
<script>window.PALPITES = {"simulador": "nba", "chaves": ["nba-sim:2027", "nba-po:2027"], "ancora": "#s-link"};</script>
<script src="../comum/palpites.js"></script>
<script src="../comum/liga.js"></script>  <!-- liga.js também busca a versão nova da página ao abrir -->
<script>(function () { /* modo playoffs: o login dos palpites vai para a aba Playoffs (a chave) */
  var d = JSON.parse(document.getElementById('br-data').textContent); if (!(d.po && d.po.ativo)) return;
  var p = document.querySelector('.palp'); if (!p) return; var s = document.createElement('section'); s.className = 'panel';
  s.appendChild(p); document.getElementById('v-po').prepend(s); })();</script>
</body>
</html>
'''

if __name__ == "__main__":
    main()
