#!/usr/bin/env python3
"""
Simulação do Paulistão Série A1 2027  (v1, 01/01/2027; base: simulador do Brasileirão 2027, v7)

USO:  python3 simula.py dados.json pasta_saida [sorteios=50000]

FORMATO: 16 clubes, tabela única, 8 jogos para cada um (não há grupos e nem todos se enfrentam). Os 8 primeiros vão às
quartas e os 2 últimos caem para a A2. Quartas (1º x 8º, 2º x 7º, 3º x 6º, 4º x 5º) e semifinal (melhor x 4ª e 2ª x 3ª
melhor campanha, somando todas as fases) em jogo único na casa da melhor campanha; empate vai para os pênaltis.
Final: a FPF ainda não confirmou se é jogo único ou ida e volta; "final_formato" no dados.json = "ida_volta" (como em
2026, volta na casa da melhor campanha) ou "jogo_unico". Desempate: pontos, vitórias, saldo, gols pró (depois, cartões
e sorteio, que o modelo trata como sorteio).

MODELO: o mesmo do Brasileirão (Padrão dos Simuladores, ver brasileirao/simula.py), com estas diferenças:
- "base" = 10 jogos de referência por clube: 70% campanha nacional de 2026 (com desconto por divisão) + 30% Paulistão 2026.
- Motivação: líder, top 4 (mando nas quartas), G8 (classificação) e Z2 (rebaixamento).
- Mata-mata sorteado em cada uma das N temporadas, a partir da classificação daquela temporada. Pênaltis: 50%.
  Jogos reais do mata-mata ("mata_mata": {"jogos": [...]}) entram com o placar real.
- Com a 1ª fase encerrada (sem jogos_restantes), só o mata-mata é sorteado e a página abre na aba Mata-mata.

dados.json: clubes, base, resultados, jogos_restantes, classificacao, casa, fora, ultimos10, linhas_mercado,
historico_previsoes (como no Brasileirão) e
  mata_mata.jogos: [{"fase": "quartas|semi|final", "data", "inicio", "mandante", "visitante", "gm", "gv", "pen_m", "pen_v"}]

SAÍDAS (pasta_saida): tabela_jogo_a_jogo.csv, jogos_restantes.csv, paulistao_simulacao.html, resumo.json
"""
import json, sys, os, csv, math, itertools
from datetime import datetime, timezone, timedelta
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


def campanha_cheia(Vm, Pm, GPm, GCm, V0, E0, D0, GP0, GC0, J):
    """Campanha final em números cheios (17/12/2026), coerente na liga inteira: vitórias somadas = derrotas
    somadas, empates em pares e gols marcados somados = gols sofridos somados. Pontos = 3V + E.
    Cada time fica com a combinação V/E/D (possível nos jogos que faltam) mais perto da sua média de pontos,
    vitórias e empates; depois o mínimo de ajustes para a conta da liga fechar."""
    Vm, Pm = np.asarray(Vm, float), np.asarray(Pm, float); Em = Pm - 3 * Vm
    n_ = len(Vm); V0, E0, D0 = (np.asarray(a, int) for a in (V0, E0, D0)); resta = J - V0 - E0 - D0
    V_tot = int(round(float(Vm.sum()))); E_tot = n_ * J - 2 * V_tot
    def custo(t, dv, de):
        v, e = V0[t] + dv, E0[t] + de
        return (3 * v + e - Pm[t]) ** 2 + 0.5 * (v - Vm[t]) ** 2 + 0.5 * (e - Em[t]) ** 2
    ops = [[(dv, de) for dv in range(resta[t] + 1) for de in range(resta[t] - dv + 1)] for t in range(n_)]
    esc = [min(ops[t], key=lambda o: custo(t, *o)) for t in range(n_)]
    def dist():
        sv = sum(V0[t] + esc[t][0] for t in range(n_)); se = sum(E0[t] + esc[t][1] for t in range(n_))
        return abs(sv - V_tot) + abs(se - E_tot), sv, se
    d, sv, se = dist()
    while d:
        melhor = None
        for t in range(n_):
            c0 = custo(t, *esc[t])
            for o in ops[t]:
                nd = abs(sv + o[0] - esc[t][0] - V_tot) + abs(se + o[1] - esc[t][1] - E_tot)
                if nd < d:
                    r = (custo(t, *o) - c0) / (d - nd)
                    if melhor is None or r < melhor[0]: melhor = (r, t, o)
        if melhor is None: print("AVISO campanha_cheia: conta da liga não fechou"); break
        esc[melhor[1]] = melhor[2]; d, sv, se = dist()
    V = V0 + np.array([o[0] for o in esc]); E = E0 + np.array([o[1] for o in esc])
    G_tot = int(round((float(np.sum(GPm)) + float(np.sum(GCm))) / 2))
    GP = arredonda_soma(GPm, G_tot, np.asarray(GP0, int)); GC = arredonda_soma(GCm, G_tot, np.asarray(GC0, int))
    return V, E, J - V - E, GP, GC

W_TEMP_G, W_U10_G = 0.55, 0.45      # gols: temporada x últimos 10
W_TEMP_P, W_U10_P = 0.50, 0.50      # pontos por jogo: temporada x últimos 10
EXP_Q = 0.20                        # peso do fator campanha/forma
SHRINK = 0.30
LAMBDA_SOFT = 2.5                   # acima disso, metade do excesso (evita goleadas irreais)
DECAY = 0.9                         # atualização da janela dos últimos 10
MOT_ALTO = (1.06, 0.94)             # (ataque, defesa) de quem briga por título ou contra o rebaixamento
MOT_NADA = (0.95, 1.05)             # (ataque, defesa) de quem não disputa mais nada
FAIXAS = {"lider": 1, "g4": 4, "g8": 8, "z2": 14}   # nº de vagas acima da linha
NJ = 8                              # jogos de cada time na 1ª fase
SEED = 2027
PESO_PADRAO = 0.5; HF_REF = 1.40; HF_K = 60
_G4 = ("Corinthians", "Palmeiras", "Santos", "São Paulo")
CLASSICOS = {frozenset(p): "classico_local" for p in itertools.combinations(_G4, 2)}
CONF_MAX = 0.05                     # efeito máximo do confronto/rivalidade no gol esperado (±5%)


class Liga:
    def __init__(self, d):
        cl = d["classificacao"]; u = d["ultimos10"]; b = d.get("base") or {}
        self.clubes = sorted(cl); n = len(self.clubes)
        self.idx = {c: i for i, c in enumerate(self.clubes)}
        g = lambda blk, k: np.array([blk[c][k] for c in self.clubes], dtype=float)
        gb = lambda k: np.array([(b.get(c) or {}).get(k, 0) for c in self.clubes], dtype=float)
        self.P, self.J, self.V = g(cl, "P"), g(cl, "J"), g(cl, "V")
        self.GP, self.GC = g(cl, "GP"), g(cl, "GC")
        self.Pb, self.Jb, self.GPb, self.GCb = gb("P"), gb("J"), gb("GP"), gb("GC")       # jogos de referência (v7)
        self.fP, self.fGP, self.fGC = g(u, "P"), g(u, "GP"), g(u, "GC")
        self.mu = (self.GP + self.GPb).sum() / (self.J + self.Jb).sum()
        self.ppg = (self.P + self.Pb).sum() / (self.J + self.Jb).sum()
        jc = sum(v["J"] for v in (d.get("casa") or {}).values()); jf = sum(v["J"] for v in (d.get("fora") or {}).values())
        if jc and jf:
            gh = sum(v["GP"] for v in d["casa"].values()) / jc; ga = sum(v["GP"] for v in d["fora"].values()) / jf
            hf = (gh / max(ga, 0.1) * jc + HF_REF * HF_K) / (jc + HF_K)
        else:
            hf = HF_REF
        self.hf = hf
        self.muH, self.muA = self.mu * math.sqrt(hf), self.mu / math.sqrt(hf)

    def forcas(self, st):
        return forcas(self.mu, self.ppg, st["P"] + self.Pb, st["J"] + self.Jb, st["GP"] + self.GPb, st["GC"] + self.GCb,
                      st["fP"], st["fGP"], st["fGC"])


def forcas(mu, ppg, P, J, GP, GC, fP, fGP, fGC):
    """Funciona com vetores (20,) ou matrizes (sims, 20)."""
    J = np.maximum(J, 1)
    att = W_TEMP_G * GP / J + W_U10_G * fGP / 10
    dfn = W_TEMP_G * GC / J + W_U10_G * fGC / 10
    att = ((1 - SHRINK) * att + SHRINK * mu) / mu
    dfn = ((1 - SHRINK) * dfn + SHRINK * mu) / mu
    q = (W_TEMP_P * P / J + W_U10_P * fP / 10) / ppg
    q = np.maximum(q, 0.15)
    return att * q ** EXP_Q, dfn * q ** (-EXP_Q)


def p1x2(lh, la):
    k = np.arange(16); f = np.cumprod(np.r_[1, k[1:]]).astype(float)
    J = np.outer(np.exp(-lh) * lh ** k / f, np.exp(-la) * la ** k / f)
    return float(np.tril(J, -1).sum()), float(np.trace(J)), float(np.triu(J, 1).sum())


def poisson_do_mercado(ph, pe, pa):
    """Gols esperados (mandante, visitante) de Poisson independentes que reproduzem as chances 1X2 do mercado."""
    g = np.arange(0.10, 4.01, 0.02); k = np.arange(11)
    lg = np.array([np.exp(-l) * l ** k / np.cumprod(np.r_[1, k[1:]]) for l in g])
    J = lg[:, None, :, None] * lg[None, :, None, :]
    gh, ga = np.meshgrid(k, k, indexing="ij")
    PH = (J * (gh > ga)).sum((2, 3)); PE = (J * (gh == ga)).sum((2, 3)); PA = (J * (gh < ga)).sum((2, 3))
    i, j = np.unravel_index(np.argmin((PH - ph) ** 2 + (PE - pe) ** 2 + (PA - pa) ** 2), PH.shape)
    return float(g[i]), float(g[j])


def peso_do_mercado(hist):
    """Peso do mercado: menor Brier entre modelo e mercado nas previsões avaliadas, puxado para 50% (n/(n+50))."""
    av = [x for x in hist if x.get("placar") and x.get("p_modelo") and x.get("p_mercado")]
    if not av:
        return PESO_PADRAO, dict(n=0)
    O = []
    for x in av:
        a, b = (int(v) for v in x["placar"].lower().split("x")); O.append([a > b, a == b, a < b])
    O = np.array(O, float); PM = np.array([x["p_modelo"] for x in av]) / 100; PK = np.array([x["p_mercado"] for x in av]) / 100
    ws = np.round(np.arange(0, 1.0001, 0.05), 2)
    b = [float((((1 - w) * PM + w * PK - O) ** 2).sum(1).mean()) for w in ws]
    wo = float(ws[int(np.argmin(b))]); n = len(av)
    w = float(np.clip(PESO_PADRAO + (wo - PESO_PADRAO) * n / (n + 50), 0.25, 0.85))
    return round(w, 2), dict(n=n, brier_modelo=round(b[0], 3), brier_mercado=round(b[-1], 3), brier_mistura=round(min(b), 3), peso_otimo=wo)


def suave(lam):
    return np.where(lam > LAMBDA_SOFT, LAMBDA_SOFT + (lam - LAMBDA_SOFT) * 0.5, lam)


def snapshot(st, clubes, criterio=None):
    """criterio: posição usada quando tudo empata (no começo, a projeção)."""
    n = len(clubes); SG = st["GP"] - st["GC"]
    ordem = sorted(range(n), key=lambda t: (-st["P"][t], -st["V"][t], -SG[t], -st["GP"][t], criterio[t] if criterio is not None else 0, clubes[t]))
    out = []
    for i, t in enumerate(ordem):
        P, J, V = int(st["P"][t]), int(st["J"][t]), int(st["V"][t]); E = P - 3 * V
        out.append(dict(pos=i + 1, clube=clubes[t], P=P, J=J, V=V, E=E, D=J - V - E,
                        GP=int(st["GP"][t]), GC=int(st["GC"][t]), SG=int(SG[t])))
    return out


def disputa(P, rem):
    """P: pontos (..., n); rem: jogos restantes de cada time (n,). Devolve, por faixa, se o time ainda pode
    ficar dos dois lados da linha (em jogo), e o nível de motivação (2 alto, 1 normal, 0 nada)."""
    maxp = P + 3 * rem
    podem_passar = (maxp[..., None, :] >= P[..., :, None]).sum(-1) - 1     # outros que podem alcançar o time
    ja_acima = (P[..., None, :] > maxp[..., :, None]).sum(-1)              # outros já fora de alcance acima
    em_jogo = {f: (ja_acima < k) & (podem_passar >= k) for f, k in FAIXAS.items()}
    nivel = np.where(em_jogo["g8"] | em_jogo["z2"], 2, np.where(em_jogo["lider"] | em_jogo["g4"], 1, 0))
    return em_jogo, nivel, ja_acima, podem_passar


def rotulo(em_jogo, ja_acima, podem_passar, t):
    if em_jogo["g8"][t]: return "Vaga nas quartas"
    if em_jogo["z2"][t]: return "Fugir do Z2"
    if em_jogo["g4"][t]: return "Top 4 (mando)"
    if em_jogo["lider"][t]: return "1º lugar"
    if podem_passar[t] < 8: return "Classificado"
    if ja_acima[t] >= 14: return "Rebaixado"
    return "Fora das quartas"


def motiva(att, dfn, nivel):
    fa = np.where(nivel >= 1, MOT_ALTO[0], MOT_NADA[0])
    fd = np.where(nivel >= 1, MOT_ALTO[1], MOT_NADA[1])
    return att * fa, dfn * fd


PESO_FASE = {"final": 3.0, "semifinal": 2.5, "quartas": 2.0, "grupo": 1.0}
RIVAL_R = {"classico_local": 0.25, "rivalidade_interestadual": 0.15}


def confronto(c):
    """Devolve (vantagem e do mandante, fator de rivalidade r, resumo para a página)."""
    if not c:
        return 0.0, 0.0, None
    sc = lambda v, e, n, k: (v + 0.5 * e + 0.5 * k) / (n + k)
    g = c["geral"]; s_g = sc(g["V"], g["E"], g["J"], 10)
    cs = c.get("casa"); s_c = sc(cs["V"], cs["E"], cs["J"], 6) if cs and cs["J"] else s_g
    num = den = 0.0; v = e_ = d = 0
    for i, r in enumerate(c.get("recentes", [])):
        quem, pl = r[0], r[1:]; a, b = (int(x) for x in pl.split("-"))
        gm, gv = (a, b) if quem == "H" else (b, a)
        res = 1.0 if gm > gv else 0.5 if gm == gv else 0.0
        v += res == 1.0; e_ += res == 0.5; d += res == 0.0
        w = 0.935 ** i; num += w * res; den += w
    s_r = (num + 1.5) / (den + 3)
    dn = dd = 0.0; dv = dl = 0
    for x in c.get("decisivos", []):
        f = x["fase"].lower(); w = next((p for k, p in PESO_FASE.items() if k in f), 1.5)
        w *= 1.5 if x["ano"] >= 2015 else 0.6 if x["ano"] < 1990 else 1.0
        dn += w * (x["vencedor"] == "H"); dd += w; dv += x["vencedor"] == "H"; dl += x["vencedor"] == "A"
    s_d = (dn + 1.0) / (dd + 2)
    e = 0.30 * (s_g - .5) + 0.20 * (s_c - .5) + 0.30 * (s_r - .5) + 0.20 * (s_d - .5)
    r = RIVAL_R.get(c.get("rivalidade"), 0.0)
    resumo = dict(geral=f'{g["V"]}V {g["E"]}E {g["D"]}D', jogos=g["J"],
                  casa=(f'{cs["V"]}V {cs["E"]}E {cs["D"]}D' if cs and cs["J"] else None),
                  recentes=f"{v}V {e_}E {d}D", n_recentes=v + e_ + d,
                  decisivos=f"{dv} x {dl}" if (dv + dl) else None, n_decisivos=dv + dl,
                  rivalidade=c.get("rivalidade", "nenhuma"),
                  vantagem=round(max(-CONF_MAX, min(CONF_MAX, math.exp(e) - 1)) * 100, 1))
    return e, r, resumo


def ajusta_confronto(lh, la, e, r):
    lh0, la0 = lh, la
    lh, la = lh * np.exp(e), la * np.exp(-e)
    if r:
        gm = np.sqrt(lh * la); lh, la = lh ** (1 - r) * gm ** r, la ** (1 - r) * gm ** r
    lh = np.clip(lh, lh0 * (1 - CONF_MAX), lh0 * (1 + CONF_MAX))
    la = np.clip(la, la0 * (1 - CONF_MAX), la0 * (1 + CONF_MAX))
    return lh, la


def aplica(st, h, a, gh, ga):
    """st: dict de arrays (..., 20); h, a: índices; gh, ga: gols (escalares ou vetores das sims)."""
    ph = np.where(gh > ga, 3, np.where(gh == ga, 1, 0)); pa = np.where(ga > gh, 3, np.where(gh == ga, 1, 0))
    for t, gp, gc, p in ((h, gh, ga, ph), (a, ga, gh, pa)):
        st["P"][..., t] += p; st["J"][..., t] += 1; st["V"][..., t] += (p == 3)
        st["GP"][..., t] += gp; st["GC"][..., t] += gc
        st["fP"][..., t] = st["fP"][..., t] * DECAY + p
        st["fGP"][..., t] = st["fGP"][..., t] * DECAY + gp
        st["fGC"][..., t] = st["fGC"][..., t] * DECAY + gc


DATAS_KO = {"quartas": "21/02/2027", "semi": "28/02/2027", "final": "final prevista para 07/03/2027"}


def vencedor_real(jogos):
    """Quem passou, pelos jogos reais do confronto (1 jogo, ou 2 na final em ida e volta); None se ainda não acabou."""
    if not jogos or any(j.get("gm") is None for j in jogos):
        return None
    a, b = jogos[-1]["mandante"], jogos[-1]["visitante"]
    g = {a: 0, b: 0}
    for j in jogos:
        g[j["mandante"]] += j["gm"]; g[j["visitante"]] += j["gv"]
    if g[a] != g[b]:
        return a if g[a] > g[b] else b
    u = jogos[-1]
    if u.get("pen_m") is None or u.get("pen_m") == u.get("pen_v"):
        return u.get("vencedor")
    return a if u["pen_m"] > u["pen_v"] else b


def ordem_real(L, clubes, d):
    """Posição (0 a 15) de cada clube na classificação real. Empate total (pontos, vitórias, saldo e gols) depende de
    cartões e sorteio: entre as ordens possíveis, fica a que combina com os confrontos reais das quartas."""
    n = len(clubes); ch = lambda t: (-L.P[t], -L.V[t], -(L.GP[t] - L.GC[t]), -L.GP[t])
    base = sorted(range(n), key=lambda t: (ch(t), clubes[t]))
    grupos = [list(g) for _, g in itertools.groupby(base, key=ch)]
    qf = [(j["mandante"], j["visitante"]) for j in (d.get("mata_mata") or {}).get("jogos", []) if j["fase"] == "quartas"]
    melhor, nota = base, -1
    if qf and all(len(g) <= 4 for g in grupos):
        for c in itertools.islice(itertools.product(*[itertools.permutations(g) for g in grupos]), 20000):
            o = [t for g in c for t in g]; pares = {(clubes[o[i]], clubes[o[7 - i]]) for i in range(4)}
            k = len(pares & set(qf))
            if k > nota: melhor, nota = o, k
            if nota == len(qf): break
    pos = np.empty(n, int); pos[melhor] = np.arange(n)
    return pos


def mata_mata(L, S, order, ranks, d, lmk, PESO, rng, N):
    """Quartas, semifinal e final em cada uma das N temporadas. Devolve as chances por fase (%) e os próximos jogos reais."""
    clubes = L.clubes; n = len(clubes); linha = np.arange(N)
    reais = (d.get("mata_mata") or {}).get("jogos", [])
    att, dfn = L.forcas(S)
    mk = {k: poisson_do_mercado(*(x[c] / 100 for c in ("p_mandante", "p_empate", "p_visitante"))) for k, x in lmk.items()}
    def lams(h, a):
        lh = L.muH * att[linha, h] * dfn[linha, a]; la = L.muA * att[linha, a] * dfn[linha, h]
        lh, la = suave(lh), suave(la)
        for par in CLASSICOS:                                  # clássico: forças mais próximas, no máximo ±5%
            i, j = (L.idx[c] for c in par); m = ((h == i) & (a == j)) | ((h == j) & (a == i))
            if m.any(): lh[m], la[m] = ajusta_confronto(lh[m], la[m], 0.0, RIVAL_R["classico_local"])
        return lh, la
    def jogo(fase, h, a):
        """gols de cada lado; jogo real já disputado entra com o placar real, jogo com cotação mistura o mercado"""
        lh, la = lams(h, a)
        for j in reais:
            k = (j["mandante"], j["visitante"])
            if j["fase"] == fase and j.get("gm") is None and k in mk:
                m = (h == L.idx[k[0]]) & (a == L.idx[k[1]])
                lh[m] = (1 - PESO) * lh[m] + PESO * mk[k][0]; la[m] = (1 - PESO) * la[m] + PESO * mk[k][1]
        gh, ga = rng.poisson(lh), rng.poisson(la)
        for j in reais:
            if j["fase"] == fase and j.get("gm") is not None:
                m = (h == L.idx[j["mandante"]]) & (a == L.idx[j["visitante"]]); gh[m], ga[m] = j["gm"], j["gv"]
        for t, gp, gc in ((h, gh, ga), (a, ga, gh)):           # soma na campanha geral (define mando e cruzamento)
            S["P"][linha, t] += np.where(gp > gc, 3, np.where(gp == gc, 1, 0)); S["V"][linha, t] += gp > gc
            S["GP"][linha, t] += gp; S["GC"][linha, t] += gc
        return gh, ga
    def passa(fase, x, y, gx, gy):
        v = np.where(gx > gy, x, np.where(gy > gx, y, np.where(rng.random(N) < 0.5, x, y)))
        for par in {frozenset((j["mandante"], j["visitante"])) for j in reais if j["fase"] == fase}:
            js = sorted((j for j in reais if j["fase"] == fase and {j["mandante"], j["visitante"]} == par), key=lambda j: j.get("inicio") or "")
            if fase == "final" and d.get("final_formato", "ida_volta") == "ida_volta" and len(js) < 2: continue
            w = vencedor_real(js)
            if w:
                i, k = (L.idx[c] for c in par); m = ((x == i) & (y == k)) | ((x == k) & (y == i)); v[m] = L.idx[w]
        return v
    def campanha(ts):
        """ordena os times de cada temporada pela campanha em todas as fases (art. 16, § 4º)"""
        k = np.stack([S["P"][linha, t] * 1e9 + S["V"][linha, t] * 1e7 + (S["GP"][linha, t] - S["GC"][linha, t] + 500) * 1e4
                      + S["GP"][linha, t] * 10 - ranks[linha, t] / 100 for t in ts], 1)
        o = np.argsort(-k, axis=1); T_ = np.stack(ts, 1)
        return [T_[linha, o[:, i]] for i in range(len(ts))]
    def pares(fase, calc):
        """confrontos reais já publicados valem no lugar dos calculados (desempates por cartão não entram na conta)"""
        js = [j for j in reais if j["fase"] == fase]
        if len(js) != len(calc): return calc
        return [tuple(np.full(N, L.idx[j[k]]) for k in ("mandante", "visitante")) for j in js]
    qf = []
    for h, a in pares("quartas", [(order[:, i], order[:, 7 - i]) for i in range(4)]):
        gh, ga = jogo("quartas", h, a); qf.append(passa("quartas", h, a, gh, ga))
    c = campanha(qf); sf = []
    for h, a in pares("semi", [(c[0], c[3]), (c[1], c[2])]):
        gh, ga = jogo("semi", h, a); sf.append(passa("semi", h, a, gh, ga))
    m1, m2 = campanha(sf)
    fr = [j for j in reais if j["fase"] == "final"]
    if fr:                                                     # mando real da final (na ida, a melhor campanha é visitante)
        u = sorted(fr, key=lambda j: j.get("inicio") or "9")[-1]; ida = len(fr) == 1 and d.get("final_formato", "ida_volta") == "ida_volta"
        m1, m2 = (np.full(N, L.idx[u[k]]) for k in (("visitante", "mandante") if ida else ("mandante", "visitante")))
    if d.get("final_formato", "ida_volta") == "ida_volta":
        g2, g1 = jogo("final", m2, m1); v1, v2 = jogo("final", m1, m2); camp = passa("final", m1, m2, g1 + v1, g2 + v2)
    else:
        g1, g2 = jogo("final", m1, m2); camp = passa("final", m1, m2, g1, g2)
    f = lambda ts: [round(float(x) * 100, 1) for x in sum(np.bincount(t, minlength=n) for t in ts) / N]
    prox = []
    a_, d_ = L.forcas({k: getattr(L, k) for k in ("P", "J", "GP", "GC", "fP", "fGP", "fGC")})
    for j in reais:
        if j.get("gm") is not None or j["mandante"] not in L.idx or j["visitante"] not in L.idx: continue
        h, a = L.idx[j["mandante"]], L.idx[j["visitante"]]
        lh, la = float(suave(L.muH * a_[h] * d_[a])), float(suave(L.muA * a_[a] * d_[h]))
        if frozenset((j["mandante"], j["visitante"])) in CLASSICOS: lh, la = (float(x) for x in ajusta_confronto(lh, la, 0.0, RIVAL_R["classico_local"]))
        k = (j["mandante"], j["visitante"])
        if k in mk: lh, la = (1 - PESO) * lh + PESO * mk[k][0], (1 - PESO) * la + PESO * mk[k][1]
        p = p1x2(lh, la)
        prox.append(dict(fase=j["fase"], data=j.get("data", ""), inicio=j.get("inicio", ""), mandante=k[0], visitante=k[1],
                         p_mandante=round(p[0] * 100, 1), p_empate=round(p[1] * 100, 1), p_visitante=round(p[2] * 100, 1)))
    return dict(semi=f(qf), final=f(sf), campeao=f([camp])), prox


def main():
    dados_path, out = sys.argv[1], sys.argv[2]
    N = int(sys.argv[3]) if len(sys.argv) > 3 else 50000
    os.makedirs(out, exist_ok=True)
    d = json.load(open(dados_path, encoding="utf-8"))
    L = Liga(d); clubes = L.clubes; n = len(clubes); idx = L.idx
    jr = sorted(d["jogos_restantes"], key=lambda j: j["rodada"])
    if set(clubes) ^ set(d["ultimos10"]): sys.exit("ERRO: nomes divergentes em ultimos10")
    rest = {c: 0 for c in clubes}
    for j in jr:
        for k in ("mandante", "visitante"):
            if j[k] not in rest: sys.exit(f"ERRO: clube desconhecido em jogos_restantes: {j[k]}")
            rest[j[k]] += 1
    erros = {c: int(L.J[idx[c]]) + rest[c] for c in clubes if int(L.J[idx[c]]) + rest[c] != NJ}
    if erros: sys.exit(f"ERRO: J + jogos restantes != {NJ}: {erros}")
    rodadas = sorted({j["rodada"] for j in jr})
    keys = ("P", "J", "V", "GP", "GC", "fP", "fGP", "fGC")

    # ---------------- JOGO A JOGO ----------------
    st = {k: getattr(L, k).copy() for k in keys}
    jogos = []
    evol = {}; st0 = {k: v.copy() for k, v in st.items()}
    conf = {(c["mandante"], c["visitante"]): c for c in d.get("confrontos", [])}
    for j in jr:                              # v7: clássicos sem histórico -> só a rivalidade
        rv = CLASSICOS.get(frozenset((j["mandante"], j["visitante"])))
        if rv and (j["mandante"], j["visitante"]) not in conf:
            conf[(j["mandante"], j["visitante"])] = dict(geral=dict(J=0, V=0, E=0, D=0), rivalidade=rv)
    PESO, info_peso = peso_do_mercado(d.get("historico_previsoes", []))
    LM = d.get("linhas_mercado") or {}
    lmk = {(x["mandante"], x["visitante"]): x for x in LM.get("jogos", [])}
    mk = []
    for j in jr:
        x = lmk.get((j["mandante"], j["visitante"]))
        mk.append((poisson_do_mercado(x["p_mandante"] / 100, x["p_empate"] / 100, x["p_visitante"] / 100), x) if x else None)
    def mercado(gi, lh, la):
        if not mk[gi]: return lh, la
        (mh, ma), _ = mk[gi]
        return (1 - PESO) * lh + PESO * mh, (1 - PESO) * la + PESO * ma
    cf = [confronto(conf.get((j["mandante"], j["visitante"]))) for j in jr]
    rem_por_rodada = {r: np.array([sum(1 for j in jr if j["rodada"] >= r and c in (j["mandante"], j["visitante"]))
                                   for c in clubes], dtype=float) for r in rodadas}
    em0, niv0, ac0, pp0 = disputa(L.P.copy(), rem_por_rodada[rodadas[0]] if rodadas else np.zeros(n))
    briga = {c: rotulo(em0, ac0, pp0, t) for t, c in enumerate(clubes)}
    NOMES_NIVEL = {2: "alto", 1: "normal", 0: "nada em jogo"}
    for r in rodadas:
        att, dfn = L.forcas(st)
        emj, nivel, ac, pp = disputa(st["P"], rem_por_rodada[r])
        att, dfn = motiva(att, dfn, nivel)
        res_rodada = []
        for gi, j in enumerate(jr):
            if j["rodada"] != r: continue
            h, a = idx[j["mandante"]], idx[j["visitante"]]
            lh, la = ajusta_confronto(L.muH * att[h] * dfn[a], L.muA * att[a] * dfn[h], cf[gi][0], cf[gi][1])
            lh_mod, la_mod = float(suave(lh)), float(suave(la))
            lh, la = mercado(gi, lh_mod, la_mod)
            rng = np.random.default_rng([SEED, gi])
            gh = rng.poisson(lh, N); ga = rng.poisson(la, N)
            vm, em, vv = int((gh > ga).sum()), int((gh == ga).sum()), int((gh < ga).sum())
            k = int(np.argmax([vm, em, vv]))
            mask = (gh > ga) if k == 0 else (gh == ga) if k == 1 else (gh < ga)
            codes = np.minimum(gh[mask], 15) * 16 + np.minimum(ga[mask], 15)
            cnt = np.bincount(codes, minlength=256)
            sh, sa = divmod(int(cnt.argmax()), 16)
            jogos.append(dict(rodada=r, mandante=j["mandante"], visitante=j["visitante"],
                              xg_mandante=round(float(lh), 2), xg_visitante=round(float(la), 2),
                              sim_vit_mandante=vm, sim_empates=em, sim_vit_visitante=vv,
                              p_mandante=round(vm / N * 100, 1), p_empate=round(em / N * 100, 1),
                              p_visitante=round(vv / N * 100, 1),
                              resultado=["Mandante", "Empate", "Visitante"][k],
                              placar_projetado=f"{sh}x{sa}", vezes_placar=int(cnt.max()),
                              briga_mandante=rotulo(emj, ac, pp, h), briga_visitante=rotulo(emj, ac, pp, a),
                              motiv_mandante=NOMES_NIVEL[int(nivel[h])], motiv_visitante=NOMES_NIVEL[int(nivel[a])],
                              confronto=cf[gi][2], data=j.get("data", ""), inicio=j.get("inicio", ""),
                              p_modelo=[round(x_ * 100, 1) for x_ in p1x2(lh_mod, la_mod)],
                              mercado=({k_: mk[gi][1][k_] for k_ in ("p_mandante", "p_empate", "p_visitante", "fonte")} if mk[gi] else None)))
            res_rodada.append((h, a, sh, sa))
        for h, a, sh, sa in res_rodada:   # jogos da mesma rodada usam a força do início da rodada
            aplica(st, h, a, sh, sa)
        evol[str(r)] = snapshot(st, clubes)

    # ---------------- CHANCES: N temporadas ----------------
    rng = np.random.default_rng(SEED)
    S = {k: np.tile(getattr(L, k), (N, 1)) for k in keys}
    for r in rodadas:
        att, dfn = L.forcas(S)
        _, nivel, _, _ = disputa(S["P"], rem_por_rodada[r])
        att, dfn = motiva(att, dfn, nivel)
        ag = [(idx[j["mandante"]], idx[j["visitante"]], gi) for gi, j in enumerate(jr) if j["rodada"] == r]
        draws = []
        for h, a, gi in ag:
            lh, la = ajusta_confronto(L.muH * att[:, h] * dfn[:, a], L.muA * att[:, a] * dfn[:, h], cf[gi][0], cf[gi][1])
            lh, la = mercado(gi, suave(lh), suave(la))
            draws.append((h, a, rng.poisson(lh), rng.poisson(la)))
        for h, a, gh, ga in draws:
            aplica(S, h, a, gh, ga)
    # 1ª fase já encerrada: a ordem real (empates totais resolvidos pelos confrontos reais das quartas)
    desemp = rng.random((N, n)) if jr else np.tile(-ordem_real(L, clubes, d), (N, 1)).astype(float) / 100
    key = (S["P"] * 1e9 + S["V"] * 1e7 + (S["GP"] - S["GC"] + 500) * 1e4 + S["GP"] * 10
           + desemp)
    order = np.argsort(-key, axis=1)
    ranks = np.empty_like(order); ranks[np.arange(N)[:, None], order] = np.arange(n)[None, :]
    prob = np.stack([np.bincount(ranks[:, t], minlength=n) for t in range(n)]) / N
    fase1 = {k: S[k].copy() for k in keys}
    ko, prox_ko = mata_mata(L, S, order, ranks, d, lmk, PESO, rng, N)
    S = fase1
    pts_med = S["P"].mean(0)
    hist = {}
    for t, c in enumerate(clubes):
        v = S["P"][:, t].astype(int); lo = int(v.min())
        hist[c] = {"min": lo, "n": [int(x) for x in np.bincount(v - lo)]}
    pos_med = (prob * np.arange(1, n + 1)[None, :]).sum(1)
    m = {k: S[k].mean(0) for k in ("P", "V", "GP", "GC")}

    # ---------------- tabela final = média das N temporadas ----------------
    # números cheios (17/12/2026): V/E/D, gols e pontos inteiros, coerentes na liga (vitórias = derrotas, gols pró = contra)
    E0 = L.P - 3 * L.V; D0 = L.J - L.V - E0
    Vi, Ei, Di, GPi, GCi = campanha_cheia(m["V"], m["P"], m["GP"], m["GC"], L.V, E0, D0, L.GP, L.GC, NJ)
    Pi = 3 * Vi + Ei
    ordem = sorted(range(n), key=lambda t: (-int(Pi[t]), -int(Vi[t]), -int(GPi[t] - GCi[t]), -float(m["P"][t]), pos_med[t], clubes[t]))
    tabela = []
    for i, t in enumerate(ordem):
        c = clubes[t]; Pm = int(Pi[t])
        tabela.append(dict(pos=i + 1, clube=c, P_atual=int(L.P[t]), P_final=Pm, ganhos=Pm - int(L.P[t]),
                           J=NJ, V=int(Vi[t]), E=int(Ei[t]), D=int(Di[t]), GP=int(GPi[t]),
                           GC=int(GCi[t]), SG=int(GPi[t] - GCi[t]),
                           P_jogo_a_jogo=int(st["P"][t]),
                           u10_P=int(round(L.fP[t])), briga=briga[c],
                           pts_medio=round(float(pts_med[t]), 1), pos_media=round(float(pos_med[t]), 1),
                           prob_titulo=ko["campeao"][t], ko_final=ko["final"][t], ko_semi=ko["semi"][t],
                           prob_lider=round(float(prob[t, 0]) * 100, 1),
                           prob_g4=round(float(prob[t, :4].sum()) * 100, 1),
                           prob_g8=round(float(prob[t, :8].sum()) * 100, 1),
                           prob_z2=round(float(prob[t, 14:].sum()) * 100, 1),
                           probs_pos=[round(float(x) * 100, 1) for x in prob[t]]))
    # classificação de hoje: sem jogos (ou com empate total) vale a ordem da projeção
    crit = np.empty(n, int); crit[ordem] = np.arange(n)
    if not jr:
        crit = ordem_real(L, clubes, d)
    evol = {str(rodadas[0] - 1 if rodadas else NJ): snapshot(st0, clubes, crit), **evol}
    cols = ["pos", "clube", "briga", "P_atual", "P_final", "ganhos", "J", "V", "GP", "GC", "SG", "P_jogo_a_jogo", "u10_P",
            "pts_medio", "pos_media", "prob_lider", "prob_g4", "prob_g8", "prob_z2", "ko_semi", "ko_final", "prob_titulo"]
    with open(os.path.join(out, "tabela_jogo_a_jogo.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(cols)
        for r in tabela: w.writerow([r[k] for k in cols])
    with open(os.path.join(out, "jogos_restantes.csv"), "w", newline="", encoding="utf-8") as f:
        c2 = [k for k in (jogos[0] if jogos else {"rodada": 0}) if k != "confronto"] + ["vantagem_confronto", "rivalidade"]
        w = csv.writer(f); w.writerow(c2)
        for r in jogos:
            cfr = r.get("confronto") or {}
            w.writerow([r.get(k, "") for k in c2[:-2]] + [cfr.get("vantagem", ""), cfr.get("rivalidade", "")])
    # ---------------- calibração (Brier) ----------------
    hp = d.setdefault("historico_previsoes", [])
    ja = {(h["mandante"], h["visitante"]) for h in hp}
    for j in jogos:
        if j["rodada"] in rodadas[:2] and (j["mandante"], j["visitante"]) not in ja:
            mk_j = j.get("mercado")
            hp.append(dict(rodada=j["rodada"], mandante=j["mandante"], visitante=j["visitante"],
                           p_mandante=j["p_mandante"], p_empate=j["p_empate"], p_visitante=j["p_visitante"],
                           p_modelo=j["p_modelo"], p_mercado=[mk_j["p_mandante"], mk_j["p_empate"], mk_j["p_visitante"]] if mk_j else None,
                           peso_mercado=PESO if mk_j else 0,
                           registrado_em=datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y"), placar=None))
    bs = []
    for h in hp:
        if not h.get("placar"): continue
        a, b = (int(x) for x in h["placar"].lower().split("x"))
        o = (1, 0, 0) if a > b else (0, 1, 0) if a == b else (0, 0, 1)
        pr = (h["p_mandante"] / 100, h["p_empate"] / 100, h["p_visitante"] / 100)
        bs.append(sum((p - y) ** 2 for p, y in zip(pr, o)))
    brier = dict(n=len(bs), brier=round(sum(bs) / len(bs), 3) if bs else None, peso_mercado=PESO, mercado=info_peso,
                 n_linhas=sum(1 for x in mk if x), linhas_fonte=LM.get("fonte", ""))
    json.dump(d, open(dados_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    resumo = dict(data_base=d["data_base"], rodada_base=d["rodada_base"], sorteios_por_jogo=N,
                  favorito=max(tabela, key=lambda r: r["prob_titulo"])["clube"], prob_favorito=max(r["prob_titulo"] for r in tabela),
                  g8=[r["clube"] for r in tabela[:8]], z2=[r["clube"] for r in tabela[14:]],
                  tabela=[(r["pos"], r["clube"], r["P_final"]) for r in tabela], brier=brier)
    json.dump(resumo, open(os.path.join(out, "resumo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "paulistao_simulacao.html"), "w", encoding="utf-8").write(
        _versao_comum(render_html(d, tabela, jogos, N, L, evol, hist, brier, prox_ko)))
    print(json.dumps(resumo, ensure_ascii=False))



def render_html(d, tabela, jogos, N, L, evol, hist, brier, prox_ko):
    agora = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M")
    D = dict(meta=dict(data_base=d["data_base"], rodada_base=d["rodada_base"], nota=d.get("nota_base", ""),
                       fonte=d.get("fonte", ""), N=N, fase_encerrada=not d["jogos_restantes"], gerado=agora, mu=round(L.mu, 2), muH=round(L.muH, 2), muA=round(L.muA, 2)),
             tabela=tabela, jogos=jogos, evol=evol, hist=hist, brier=brier,
             forca={c: [round(float(a), 4), round(float(b), 4)] for c, a, b in zip(L.clubes, *L.forcas({k: getattr(L, k) for k in ("P", "J", "GP", "GC", "fP", "fGP", "fGC")}))},
             ko=dict(reais=(d.get("mata_mata") or {}).get("jogos", []), proximos=prox_ko, datas=DATAS_KO,
                     final=d.get("final_formato", "ida_volta")))
    data = json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return TEMPLATE.replace("__NSIM__", f"{N:,}".replace(",", ".")).replace("__DATA__", data)


def _versao_comum(html):
    """Cache: acrescenta ?v=<hash> aos arquivos de comum/ (14/12/2026), para o navegador não usar a versão antiga."""
    import hashlib
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "comum")
    for nome in ("liga.css", "liga.js", "app.css", "app.js", "palpites.js"):
        try:
            v = hashlib.md5(open(os.path.join(base, nome), "rb").read()).hexdigest()[:8]
            html = html.replace(f'../comum/{nome}"', f'../comum/{nome}?v={v}"')
        except OSError:
            pass
    return html

TEMPLATE = r'''<meta name="viewport" content="width=device-width, initial-scale=1">
<meta charset="utf-8">
<title>Simulador do Paulistão 2027</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Inter:wght@400;500;600&display=swap">
<style>
/* Layout: painel de placar — barra de filtros fixa no topo, cartões de resumo, gráficos em grade, tabela e jogos abaixo */
:root {
  --bg:#f3f5f2; --surface:#ffffff; --fg:#14211b; --muted:#5d6b64; --line:#dbe2dd; --faint:#c9d3cd;
  --accent:#0f7a4a; --gold:#b8860b; --g6:#1f63c6; --z4:#c2362b; --heat:15,122,74; --sel:#e8f3ec;
  --display:"Barlow Condensed","Arial Narrow",system-ui,sans-serif; --body:Inter,system-ui,-apple-system,"Segoe UI",sans-serif;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg:#0e1612; --surface:#15201a; --fg:#e6eee9; --muted:#93a39a; --line:#26342c; --faint:#33443a;
  --accent:#3fbf7f; --gold:#e0b53e; --g6:#6aa2f0; --z4:#f0756a; --heat:63,191,127; --sel:#1d3326; color-scheme:dark } }
:root[data-theme="dark"] { --bg:#0e1612; --surface:#15201a; --fg:#e6eee9; --muted:#93a39a; --line:#26342c; --faint:#33443a;
  --accent:#3fbf7f; --gold:#e0b53e; --g6:#6aa2f0; --z4:#f0756a; --heat:63,191,127; --sel:#1d3326; color-scheme:dark }
* { box-sizing:border-box }
[hidden] { display:none !important }
body { background:var(--bg); color:var(--fg); font-family:var(--body); line-height:1.5;
  padding-left:max(16px,env(safe-area-inset-left,0px)); padding-right:max(16px,env(safe-area-inset-right,0px)); padding-block:24px 48px }
body::before { content:""; position:fixed; inset:0 0 auto; height:env(safe-area-inset-top,0px); z-index:10; background:var(--bg) }
.wrap { max-width:1120px; margin:0 auto; display:grid; gap:24px }
h1,h2,h3 { font-family:var(--display); font-weight:700; letter-spacing:.01em; text-wrap:balance; margin:0 }
h1 { font-size:clamp(2rem,6vw,3.2rem); line-height:1 }
h2 { font-size:1.4rem; text-transform:uppercase }
h3 { font-size:1.1rem; text-transform:uppercase; color:var(--muted) }
.eyebrow { font-size:.75rem; letter-spacing:.12em; text-transform:uppercase; color:var(--accent); font-weight:600 }
header { display:grid; gap:8px }
.sub { color:var(--muted); margin:0; max-width:75ch; font-size:.9rem }
.filters { position:sticky; top:env(safe-area-inset-top,0px); z-index:5; background:var(--bg); padding-block:10px;
  display:flex; flex-wrap:wrap; gap:12px; align-items:end; border-bottom:1px solid var(--line) }
.filters label { display:grid; gap:4px; font-size:.7rem; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); font-weight:600 }
.filters select, .filters button { font:inherit; font-size:.95rem; text-transform:none; letter-spacing:0; color:var(--fg); background:var(--surface);
  border:1px solid var(--line); border-radius:8px; padding:8px 10px; min-width:0 }
.filters label { flex:1 1 150px; max-width:260px }
.filters select { width:100% }
@media (max-width:520px) { .state { display:none } .filters { gap:8px } }
.filters button { cursor:pointer }
.filters button:hover { border-color:var(--accent) }
:focus-visible { outline:2px solid var(--accent); outline-offset:2px }
.state { font-size:.85rem; color:var(--muted); margin-left:auto }
.cards { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,160px),1fr)); gap:12px }
.card { background:var(--surface); border:1px solid var(--line); border-radius:10px; padding:14px 16px; display:grid; gap:4px; min-width:0; align-content:start }
.card .lbl { font-size:.7rem; letter-spacing:.1em; text-transform:uppercase; color:var(--muted); font-weight:600 }
.card .big { font-family:var(--display); font-size:2rem; line-height:1.05; font-weight:700 }
.card .small { font-size:.85rem; color:var(--muted) }
.card.gold .big { color:var(--gold) } .card.blue .lbl { color:var(--g6) } .card.red .lbl { color:var(--z4) }
.grid2 { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr)); gap:16px }
.panel { background:var(--surface); border:1px solid var(--line); border-radius:10px; padding:14px 16px; display:grid; gap:10px; min-width:0; align-content:start }
.chart { position:relative; min-height:200px; min-width:0 }
.chart svg { display:block; width:100%; height:auto; overflow:visible }
.chart text { fill:var(--muted); font-size:11px; font-family:var(--body) }
.tip { position:absolute; pointer-events:none; background:var(--surface); border:1px solid var(--line); box-shadow:0 4px 16px rgba(0,0,0,.15);
  border-radius:8px; padding:6px 10px; font-size:.78rem; white-space:nowrap; z-index:3 }
.legend { display:flex; flex-wrap:wrap; gap:14px; font-size:.78rem; color:var(--muted) }
.legend span::before { content:""; display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:6px; vertical-align:-1px; background:var(--c) }
.tbl-wrap { overflow-x:auto; background:var(--surface); border:1px solid var(--line); border-radius:10px }
table { border-collapse:collapse; width:100%; font-variant-numeric:tabular-nums }
th { font-size:.68rem; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); font-weight:600; text-align:right; padding:10px; border-bottom:1px solid var(--line); white-space:nowrap }
th.l { text-align:left }
td { padding:7px 10px; border-bottom:1px solid var(--line); white-space:nowrap; text-align:right }
td.l { text-align:left }
tr:last-child td { border-bottom:0 }
tbody tr { cursor:pointer }
tbody tr:hover { background:var(--sel) }
tr.sel { background:var(--sel) } tr.sel td.club { color:var(--accent) }
td.pos { font-family:var(--display); font-size:1.1rem; font-weight:700; width:3ch; text-align:center; border-left:4px solid transparent }
td.club { font-weight:600; text-align:left }
td.strong { font-weight:700 }
td.muted { color:var(--muted) }
tr.z-tit td.pos { border-left-color:var(--gold); color:var(--gold) }
tr.z-g6 td.pos { border-left-color:var(--g6) }
tr.z-z4 td.pos { border-left-color:var(--z4); color:var(--z4) }
.up { color:var(--accent) } .down { color:var(--z4) }
table.heat td, table.heat th { padding:5px 3px; text-align:center; font-size:.72rem }
table.heat td.club { text-align:left; padding-left:10px; position:sticky; left:0; background:var(--surface) }
td.hm { background:rgba(var(--heat),var(--a)); min-width:28px }
td.hm.cur { box-shadow:inset 0 0 0 2px var(--fg) }
table.heat td.pos { font-size:.95rem }
table.heat td.club { padding-right:10px }
.rods { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr)); gap:16px; align-items:start }
.rod { display:grid; gap:8px; min-width:0; align-content:start }
.rod ul { list-style:none; margin:0; padding:0; display:grid; gap:8px }
.rod li { background:var(--surface); border:1px solid var(--line); border-radius:8px; padding:10px 12px; display:grid; gap:6px }
.rod li.hl { border-color:var(--accent) }
.teams { display:grid; grid-template-columns:1fr auto 1fr; gap:8px; font-weight:600; font-size:.9rem; align-items:center }
.teams span:last-child { text-align:right }
.teams .w { color:var(--accent) }
.teams .me { text-decoration:underline; text-underline-offset:3px }
.sc { font-family:var(--display); font-size:1.1rem }
.bar { display:flex; height:18px; border-radius:4px; overflow:hidden; font-size:.68rem; font-weight:600 }
.bar i { font-style:normal; display:flex; align-items:center; justify-content:center; color:#fff; overflow:hidden }
.bm { background:var(--accent) } .be { background:var(--muted) } .bv { background:var(--g6) }
.cnt { font-size:.72rem; color:var(--muted); font-variant-numeric:tabular-nums }
.empty { color:var(--muted); font-size:.9rem; margin:0 }
.method { color:var(--muted); font-size:.85rem; max-width:78ch; display:grid; gap:6px }
.method p { margin:0 }

.tabs { display:flex; gap:4px; flex-wrap:wrap }
.tab { font:inherit; font-family:var(--display); font-size:1.05rem; font-weight:700; text-transform:uppercase; letter-spacing:.03em; cursor:pointer;
  background:transparent; color:var(--muted); border:1px solid var(--line); border-radius:999px; padding:6px 16px }
.tab[aria-selected="true"] { background:var(--accent); border-color:var(--accent); color:var(--surface) }
.view { display:grid; gap:24px }
.sim-grid { display:grid; grid-template-columns:minmax(0,1.1fr) minmax(0,1fr); gap:16px; align-items:start }
@media (max-width:880px) { .sim-grid { grid-template-columns:minmax(0,1fr) } }
.sim-side { display:grid; gap:12px }
.sim-tools { display:flex; flex-wrap:wrap; gap:8px; align-items:center }
.btn { font:inherit; font-size:.85rem; cursor:pointer; color:var(--fg); background:var(--surface); border:1px solid var(--line); border-radius:8px; padding:6px 10px }
.btn:hover { border-color:var(--accent) }
.btn.pri { background:var(--accent); border-color:var(--accent); color:var(--surface) }
.sim-games { display:grid; gap:14px }
.sim-games h3 { margin-top:4px }
.game { background:var(--surface); border:1px solid var(--line); border-radius:8px; padding:10px 12px; display:grid; gap:8px }
.game.done { border-color:var(--accent) }
.game.me { box-shadow:inset 3px 0 0 var(--accent) }
.game .row { display:grid; grid-template-columns:minmax(0,1fr) auto minmax(0,1fr); gap:8px; align-items:center; font-weight:600; font-size:.9rem }
.game .row > span:last-child { text-align:right }
.score { display:flex; align-items:center; gap:6px }
.score input { width:2.8em; font:inherit; font-family:var(--display); font-size:1.2rem; text-align:center; padding:4px 0; color:var(--fg);
  background:var(--bg); border:1px solid var(--line); border-radius:6px; -moz-appearance:textfield }
.score input::-webkit-outer-spin-button, .score input::-webkit-inner-spin-button { -webkit-appearance:none; margin:0 }
.quick { display:flex; gap:6px; flex-wrap:wrap; align-items:center }
.quick .btn { padding:3px 8px; font-size:.75rem }
.quick .hint { font-size:.72rem; color:var(--muted); margin-left:auto }
.mini-cards { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px }
.mini-cards .card { padding:10px 12px }
.mini-cards .card .big { font-size:1.3rem }
@media (max-width:520px) { .mini-cards { grid-template-columns:minmax(0,1fr) } }

.quick .opt { font:inherit; cursor:pointer; display:grid; gap:1px; justify-items:center; flex:1 1 0; min-width:0;
  background:var(--bg); color:var(--fg); border:1px solid var(--line); border-radius:8px; padding:5px 8px; font-size:.78rem }
.quick .opt .on { max-width:100%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-size:.72rem }
.quick .opt .pc { font-size:.9rem }
.quick .opt .pc { font-weight:700; font-variant-numeric:tabular-nums }
.quick .opt:hover { border-color:var(--accent) }
.quick .opt[aria-pressed="true"] { background:var(--accent); border-color:var(--accent); color:var(--surface) }
.quick .hint { flex-basis:100%; margin-left:0 }

.cl { display:inline-flex; align-items:center; gap:7px; min-width:0; max-width:100% }
.cl .nm { overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
.game .cl .nm { white-space:normal; line-height:1.2 }
@media (max-width:520px) { .score input { width:2.3em } .game .row { gap:6px }
  .game .cl { flex-direction:column; align-items:flex-start; gap:3px } .game .cl .badge { order:-1 }
  .game .row > span:last-child .cl { align-items:flex-end } }
.badge.esc { background:none !important; box-shadow:none !important; border-radius:0; padding-top:0 !important }
.badge.esc img { width:100%; height:100%; object-fit:contain; display:block }
.badge { display:inline-grid; place-items:center; flex:none; width:26px; height:26px; border-radius:50%; font:800 8.5px/1 var(--body);
  letter-spacing:.02em; border:1px solid rgba(0,0,0,.3); box-shadow:0 0 0 1px var(--line);
  text-shadow:0 0 2px var(--sh),0 0 2px var(--sh),0 0 3px var(--sh) }

.chip { display:inline-block; font-size:.7rem; font-weight:600; padding:2px 8px; border-radius:999px; border:1px solid var(--line); color:var(--muted); white-space:nowrap }
.chip.tit { color:var(--gold); border-color:var(--gold) } .chip.z4 { color:var(--z4); border-color:var(--z4) }
.chip.g6 { color:var(--g6); border-color:var(--g6) } .chip.camp { background:var(--gold); border-color:var(--gold); color:var(--surface) }
.chip.reb { background:var(--z4); border-color:var(--z4); color:var(--surface) }
.jlist { display:grid; gap:6px }
.jlist h3 { margin-top:8px }
.jrow { display:grid; grid-template-columns:minmax(0,1fr) minmax(120px,1.1fr) minmax(0,1fr); gap:10px; align-items:center; padding:8px 0; border-bottom:1px solid var(--line) }
.jrow:last-child { border-bottom:0 }
.jrow .side { display:grid; gap:3px; min-width:0; justify-items:start } .jrow .side.r { justify-items:end; text-align:right }
.jrow .mid { display:grid; gap:4px; justify-items:center }
.jrow .sc { font-family:var(--display); font-size:1.15rem; font-weight:700 }
.jrow .bar { width:100% }
.jrow .w .nm { color:var(--accent) }
.jrow.me { background:var(--sel); border-radius:6px; padding-inline:8px }
@media (max-width:560px) { .jrow { grid-template-columns:minmax(0,1fr) minmax(96px,.9fr) minmax(0,1fr); gap:6px } .jrow .chip { font-size:.62rem; padding:1px 6px }
  .jrow .cl { flex-direction:column; align-items:flex-start; gap:3px } .jrow .cl .badge { order:-1 } .jrow .side.r .cl { align-items:flex-end }
  .jrow .cl .nm { white-space:normal; font-size:.82rem; line-height:1.15 } .jrow .bar { font-size:.58rem } }
details.method summary { cursor:pointer; font-family:var(--display); font-weight:700; text-transform:uppercase; font-size:1.05rem; color:var(--muted) }
details.method[open] summary { margin-bottom:6px }
.clist { display:flex; flex-wrap:wrap; gap:6px 12px; align-items:center }
.card .big .cl { gap:10px } .card .big .badge { width:34px; height:34px; font-size:11px }
.quick .opt .on { display:inline-flex; align-items:center; gap:5px; justify-content:center }
.quick .opt .on .badge { width:18px; height:18px; font-size:6.5px; box-shadow:none }
.quick .opt .on > span:last-child { min-width:0; overflow:hidden; text-overflow:ellipsis }
.h2h { grid-column:1 / -1; font-size:.72rem; color:var(--muted); display:flex; flex-wrap:wrap; gap:6px; align-items:center; justify-content:center; text-align:center }
.chip.riv { color:var(--accent); border-color:var(--accent) }
.dz-leg { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:4px 12px; font-size:.78rem; color:var(--muted) }
.dz-leg span::before { content:""; display:inline-block; width:11px; height:11px; border-radius:3px; margin-right:6px; vertical-align:-1px; background:var(--z) }
.z1 { --z:#157a43; --zt:#fff } .z2 { --z:#9bd6ae; --zt:#0c3a20 } .z3 { --z:#d9d8d5; --zt:#3d3b39 } .z4 { --z:#c01527; --zt:#fff }
:root[data-theme="dark"] .z1 { --z:#2fa565; --zt:#04140b } :root[data-theme="dark"] .z2 { --z:#1f5a3a; --zt:#d9f3e3 } :root[data-theme="dark"] .z3 { --z:#3b3736; --zt:#d2cdcb } :root[data-theme="dark"] .z4 { --z:#e0404f; --zt:#170305 }
#dz { display:grid }
.dz-cab { display:flex; justify-content:space-between; font-size:.7rem; font-weight:600; color:var(--muted); padding-bottom:4px }
.dz-row { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:5px 10px; align-items:center; padding:9px 0; border-top:1px solid var(--line); cursor:pointer }
.dz-todos { justify-self:start; margin-top:8px }
.dz-t { font-weight:600; font-size:.92rem; min-width:0 } .dz-t .badge { width:24px; height:24px }
.dz-n { font-weight:700; font-size:1.05rem; font-variant-numeric:tabular-nums }
.dz-b { grid-column:1 / -1; display:flex; gap:2px; height:22px; border-radius:6px; overflow:hidden }
.dz-b i { background:var(--z); color:var(--zt); font-style:normal; font-size:.72rem; font-weight:700; display:flex; align-items:center; justify-content:center; min-width:0; overflow:hidden }
@media (min-width:760px) { .dz-row { grid-template-columns:170px minmax(0,1fr) 62px } .dz-b { grid-column:2; grid-row:1 } .dz-n { grid-column:3; text-align:right } }
/* mata-mata: mesma chave da Champions e da NBA */
@media (max-width:560px) { #ko-cards { grid-template-columns:minmax(0,1fr) } }
.scores { display:flex; gap:6px; align-items:center; justify-content:center; padding:6px 8px; font-size:.8rem; color:var(--muted); flex-wrap:wrap }
.scores .scl { min-width:2.8em; font-weight:600 }
.scores input { width:56px; padding:4px 6px; border:1px solid var(--line); border-radius:6px; background:var(--surface); color:inherit; font:inherit; text-align:center; font-variant-numeric:tabular-nums }
.bracket.ko { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr)); gap:4px 28px; align-items:start }
.bracket.ko.um { grid-template-columns:minmax(0,1fr) }
.bracket.ko .bcol { display:block; min-width:0 }
.bracket.ko .bcol h3 { margin:12px 0 2px }
.bracket.ko .bcol .campeao { margin-top:10px }
.ser { display:grid; grid-template-columns:minmax(0,1fr) 70px minmax(0,1fr); align-items:center; gap:8px; padding:10px 0; border-top:1px solid var(--app-line) }
.bcol h3 + .ser, .bcol > .ser:first-child { border-top:0 }
.ser > .tag, .ser > .scores, .ser > .legs { grid-column:1 / -1 }
.ser > .tag { display:block; font-size:.62rem; letter-spacing:.06em; text-transform:uppercase; color:var(--app-mut); font-weight:700; padding:0; margin:0; background:none; border-radius:0 }
.ser .lado { all:unset; box-sizing:border-box; cursor:pointer; display:flex; align-items:center; gap:6px; min-width:0; padding:6px 8px; border-radius:10px; font-weight:600; font-size:.84rem }
.ser .lado.r { justify-content:flex-end; text-align:right }
.ser .lado:not([disabled]):not(.ven):hover { background:var(--app-bg) }
.ser .lado[disabled] { cursor:default }
.ser .lado.ven { background:var(--accent); color:var(--app-bg) } .ser .lado.ven .sd { color:inherit; opacity:.85 }
.ser .lado:focus-visible { outline:2px solid var(--accent); outline-offset:1px }
.ser .lado > span { min-width:0 } .ser .lado .cl { min-width:0 }
.ser .lado .cl .nm { white-space:normal; overflow:hidden; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; line-height:1.15; overflow-wrap:break-word }
.ser .lado .cl .nm .cid { display:none }
.ser .sd { color:var(--app-mut); font-size:.72rem; flex:none; margin:0 }
.ser .vaz { color:var(--app-mut); font-weight:600 }
.ser .p { text-align:center; font-weight:700; font-variant-numeric:tabular-nums; font-size:.85rem }
.ser.sel { outline:2px solid var(--accent); outline-offset:2px; border-radius:12px }
.ser .scores { padding:2px 8px 0 }
.ser .legs { font-size:.7rem; color:var(--app-mut); text-align:center; font-variant-numeric:tabular-nums; padding:0; border:0 }
#p-ko-prox .rod, #ko-prox, #ko-prox li { min-width:0 } #ko-prox li { overflow:hidden } #ko-prox .teams { grid-template-columns:minmax(0,1fr) auto minmax(0,1fr) }
@media (max-width:520px) { .ser { grid-template-columns:minmax(0,1fr) 42px minmax(0,1fr); gap:4px } .ser .p { font-size:.78rem }
  .ser .lado { padding:6px 5px; gap:4px; font-size:.78rem } .ser .lado .cl { gap:4px } .ser .sd { font-size:.66rem }
  .ser .lado .badge, .ser .lado .cl img { width:20px !important; height:20px !important; flex:none } }
.bracket.ko .campeao { border-radius:14px; padding:12px 14px } .campeao .lbl { font-size:.7rem; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); font-weight:600 }
.campeao .big { font-size:1.35rem; font-weight:800 } .campeao .small { color:var(--muted) }
@media (prefers-reduced-motion: no-preference) { .chart rect, .chart path { transition:opacity .2s } }
</style>
<script>(function () { /* claro ou escuro conforme o sistema, e troca na hora se o sistema mudar (25/12/2026) */
  var r = document.documentElement, m = window.matchMedia('(prefers-color-scheme: dark)');
  function tema() { r.dataset.theme = m.matches ? 'dark' : 'light'; }
  r.dataset.liga = "paulistao"; tema(); if (m.addEventListener) m.addEventListener('change', tema); else m.addListener(tema); })();</script>
<link rel="stylesheet" href="../comum/app.css">
<link rel="stylesheet" href="../comum/liga.css">
<link rel="icon" type="image/png" href="../logos/icones/paulistao.png">
<script>/* sem @ com PIN, o palpite não fica guardado: a página recarregada começa em branco (01/01/2027) */
try { if (!localStorage.getItem('palpites-usuario') || !/^[0-9]{4}$/.test(localStorage.getItem('palpites-pin') || '')) for (const k of ["pau-sim:2027", "pau-ko:2027"]) localStorage.removeItem(k); } catch (e) {}</script>
<script type="application/json" id="br-data">__DATA__</script>
<div class="wrap">
  <header>
    <a class="app-home" href="../"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>Tabelas e simuladores</a>
    <div class="eyebrow">Paulistão Série A1 2027 · simulação jogo a jogo</div>
    <h1 id="titulo">Paulistão 2027</h1>
    <p class="sub" id="base-txt"></p>
  </header>

  <div class="filters" role="search">
    <label for="f-time">Time<select id="f-time"><option value="">Todos os times</option></select></label>
    <label for="f-rod">Rodada<select id="f-rod"><option value="">Todas as rodadas</option></select></label>
    <button type="button" id="f-reset">Limpar filtros</button>
    <span class="state" id="f-state"></span>
  </div>

  <div class="tabs" role="tablist" aria-label="Seções">
    <button type="button" class="tab" role="tab" id="tab-proj" aria-controls="v-proj" aria-selected="true">Tabela e projeção</button>
    <button type="button" class="tab" role="tab" id="tab-sim" aria-controls="v-sim" aria-selected="false">Simulador</button>
    <button type="button" class="tab" role="tab" id="tab-ko" aria-controls="v-ko" aria-selected="false">Mata-mata</button>
  </div>

  <div class="view" id="v-proj" role="tabpanel" aria-labelledby="tab-proj">
    <div class="cards" id="cards"></div>

    <section class="panel" id="p-tabela">
      <h2>Tabela</h2>
      <p class="sub" id="s-tabela"></p>
      <div class="legend"><span style="--c:var(--gold)">1º ao 4º: quartas em casa</span><span style="--c:var(--g6)">5º ao 8º: quartas fora</span><span style="--c:var(--z4)">15º e 16º: rebaixados</span></div>
      <div class="tbl-wrap"><table>
        <thead><tr><th>#</th><th class="l">Clube</th><th>Pts</th><th>J</th><th>V-E-D</th><th>SG</th><th>Final proj.</th><th>Quartas</th><th>Título</th><th>Queda</th><th class="l">Briga por</th></tr></thead>
        <tbody id="tb"></tbody>
      </table></div>
      <p class="sub">"Final proj." são os pontos ao fim da 8ª rodada em número cheio, a partir da média de __NSIM__ temporadas sorteadas, arredondados de forma que a liga feche (vitórias somadas = derrotas somadas); a posição segue esses pontos. Quartas, título e queda (Série A2) são as chances nessas mesmas temporadas, com o mata-mata incluído. Antes do primeiro jogo, com todos zerados, a ordem da tabela é a da projeção. Clique num time para filtrar.</p>
    </section>

    <section class="panel" id="p-heat">
      <h2>Onde cada time deve terminar</h2>
      <div class="dz-leg"><span class="z1">1º ao 4º: quartas em casa</span><span class="z2">5º ao 8º: quartas fora</span><span class="z3">9º ao 14º: eliminado</span><span class="z4">15º e 16º: rebaixado</span></div>
      <div id="dz"></div>
      <p class="sub">A barra inteira são 100% das __NSIM__ temporadas sorteadas. Cada cor mostra em quantas delas o time termina naquela faixa da 1ª fase. O número à direita é a chance de ir às quartas (os dois verdes somados), e a lista vai da maior para a menor. Toque num time para ver só ele; toque de novo para voltar a todos.</p>
    </section>

    <section class="panel" id="p-jogos">
      <h2 id="t-jogos">Jogos que faltam</h2>
      <div class="legend"><span style="--c:var(--accent)">Vitória do mandante</span><span style="--c:var(--muted)">Empate</span><span style="--c:var(--g6)">Vitória do visitante</span><span style="--c:transparent">Placar mais provável: o mais frequente em __NSIM__ sorteios do jogo</span></div>
      <div id="jogos" class="jlist"></div>
    </section>
  </div>

  <div class="view" id="v-sim" role="tabpanel" aria-labelledby="tab-sim" hidden>
    <section class="panel" id="p-sim-head">
      <h2>Simulador: escolha os resultados</h2>
      <p class="sub">Clique no resultado de cada jogo (a porcentagem é a chance na simulação) ou digite o placar, e veja a tabela final mudar na hora. "Sortear resultados" sorteia todos os jogos restantes pelas chances de cada um; a cada clique sai um campeonato diferente. Clique de novo na mesma opção para limpar o palpite. Jogos sem palpite ficam de fora. Sem entrar com um @, o que você preenche some ao recarregar a página; com o @ e o PIN (campo logo abaixo dos botões), fica salvo e aparece em qualquer aparelho.</p>
      <div class="sim-tools">
        <button type="button" class="btn pri" id="sim-fill-empty">Completar vazios com a projeção</button>
        <button type="button" class="btn" id="sim-fill-all" title="Cada clique sorteia de novo todos os jogos restantes, pelas chances de cada jogo">Sortear resultados</button>
        <button type="button" class="btn" id="sim-clear">Limpar tudo</button>
        <span class="sub" id="sim-count"></span>
      </div>
    </section>
    <div class="sim-grid">
      <div class="sim-games" id="sim-games"></div>
      <div class="sim-side">
        <div class="mini-cards" id="sim-cards"></div>
        <section class="panel">
          <h2>Sua tabela</h2>
          <div class="tbl-wrap"><table>
            <thead><tr><th>#</th><th class="l">Clube</th><th>Pts</th><th>J</th><th>V-E-D</th><th>SG</th><th>Mov.</th></tr></thead>
            <tbody id="tb-sim"></tbody>
          </table></div>
          <p class="sub">"Mov." compara com a posição na tabela atual. Desempate: pontos, vitórias, saldo, gols pró.</p>
        </section>
      </div>
    </div>
  </div>

  <div class="view" id="v-ko" role="tabpanel" aria-labelledby="tab-ko" hidden>
    <div class="cards" id="ko-cards"></div>
    <section class="panel" id="p-ko-prox" hidden>
      <h2>Próximos jogos do mata-mata</h2>
      <div class="rod"><ul id="ko-prox"></ul></div>
    </section>
    <section class="panel">
      <h2>Chave do mata-mata</h2>
      <p class="sub" id="ko-aviso"></p>
      <div class="sim-tools" id="ko-tools">
        <button type="button" class="btn pri" id="ko-fill-empty">Completar vazios com a projeção</button>
        <button type="button" class="btn" id="ko-sorteia" title="Cada toque sorteia de novo todos os confrontos, pelas chances de cada um">Sortear resultados</button>
        <button type="button" class="btn" id="ko-clear">Limpar tudo</button>
      </div>
      <p class="sub">Toque em quem avança ou digite o placar (placar empatado: toque em quem vence nos pênaltis). A porcentagem é a chance de avançar. Quartas e semifinal são em jogo único na casa da melhor campanha. A semifinal junta a melhor campanha com a 4ª e a 2ª com a 3ª, somando os pontos das quartas; sem placar digitado, quem avança conta como vitória por 1 a 0.</p>
      <div class="bracket ko" id="bracket"></div>
    </section>
    <section class="panel">
      <h2>Chances por fase (%)</h2>
      <p class="sub">Em __NSIM__ temporadas completas: 1ª fase e, a partir dela, o mata-mata inteiro.</p>
      <div class="tbl-wrap"><table>
        <thead><tr><th class="l">Clube</th><th>Quartas</th><th>Semi</th><th>Final</th><th>Título</th></tr></thead>
        <tbody id="tb-ko"></tbody>
      </table></div>
    </section>
  </div>

  <details class="method" id="metodo">
    <summary>Como a simulação funciona</summary>
    <p id="m1"></p>
    <p>Tabela final projetada: é a média das __NSIM__ temporadas. "Final proj." mostra os pontos de cada time em número cheio: vitórias, empates, derrotas e gols médios são arredondados de forma que a conta da liga feche (cada vitória projetada é a derrota de um adversário, empates aos pares, gols marcados = gols sofridos) e os pontos saem de 3 × vitórias + empates. A posição segue esses pontos (empate: vitórias, saldo e depois a média exata). G8 e Z2 projetados seguem essa ordem. O placar de cada jogo é só o mais provável daquele jogo e serve de sugestão no Simulador.</p>
    <p>Força de cada time: ataque e defesa pesam 45% os últimos 10 jogos e 55% a temporada, puxados 30% para a média da liga. Por cima, um fator de campanha usa os pontos por jogo (50% dos últimos 10, 50% da temporada): quem pontua mais marca mais e sofre menos. Acima de 2,5 gols esperados, só metade do excesso conta.</p>
    <p>Motivação: antes de cada rodada, o modelo vê pela tabela o que cada time ainda pode ganhar ou perder. Quem briga pelo 1º lugar, pelo top 4 (mando nas quartas), por vaga no G8 ou contra o rebaixamento joga com ataque 6% maior e defesa 6% mais firme. Quem não disputa mais nada (já garantido, já rebaixado ou sem chance de mudar de faixa) joga com ataque 5% menor e defesa 5% mais vulnerável. Isso é recalculado rodada a rodada dentro de cada uma das __NSIM__ temporadas.</p>
    <p>Clássicos: nos jogos entre Corinthians, Palmeiras, Santos e São Paulo as forças ficam mais próximas (jogo mais equilibrado), com efeito de no máximo 5% no gol esperado de cada time.</p>
    <p>Ponto de partida: são só 8 jogos por time, então a força de cada um também usa 10 jogos de referência. Eles misturam a campanha nacional de 2026 (70%, com desconto para quem jogou as Séries B, C ou D) e a 1ª fase do Paulistão 2026 (30%). O Juventus, que veio da A2, usa a campanha de 2026 na A2. O desconto por divisão é uma estimativa. Reforços e saídas de janeiro não entram.</p>
    <p>Mata-mata: em cada temporada sorteada, os 8 primeiros fazem as quartas (1º x 8º, 2º x 7º, 3º x 6º, 4º x 5º) e depois a semifinal (melhor campanha x 4ª, 2ª x 3ª), sempre em jogo único na casa da melhor campanha. Empate vai para os pênaltis, com 50% para cada lado. <span id="m-final"></span></p>
    <p id="m-mercado"></p>
    <p>Desempate (regulamento da FPF): pontos, vitórias, saldo de gols, gols pró, menos cartões vermelhos, menos amarelos e sorteio. Não há confronto direto, porque nem todos se enfrentam. Cartões não entram no modelo: empate total é decidido por sorteio. Datas do mata-mata em 2027: quartas em 21/02, semifinais em 28/02 e final prevista para 07/03 (a confirmar pela FPF).</p>
    <p id="m-brier"></p>
    <p>É uma estimativa estatística, não uma previsão: lesões, escalações e calendário não entram no modelo.</p>
  </details>
</div>
<script>
(function () {
  const D = JSON.parse(document.getElementById('br-data').textContent);
  const NS = 'http://www.w3.org/2000/svg';
  const st = { time: '', rod: '' };
  const $ = (id) => document.getElementById(id);
  const ptn = (x) => Number(x).toLocaleString('pt-BR');
  const pct = (p) => p === 0 ? '—' : p < 0.1 ? '<0,1%' : (p > 99.9 && p < 100) ? '>99,9%' : p.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%';
  const zona = (p) => p <= 4 ? 'z-tit' : p <= 8 ? 'z-g6' : p >= 15 ? 'z-z4' : '';
  const zcor = (p) => p <= 4 ? 'var(--gold)' : p <= 8 ? 'var(--g6)' : p >= 15 ? 'var(--z4)' : 'var(--muted)';
  const final = Object.fromEntries(D.tabela.map((r) => [r.clube, r]));
  const rodKeys = Object.keys(D.evol).map(Number).sort((a, b) => a - b);
  const baseR = rodKeys[0], lastR = rodKeys[rodKeys.length - 1];
  const clubes = D.tabela.map((r) => r.clube).slice().sort((a, b) => a.localeCompare(b, 'pt-BR'));

  function el(tag, attrs, parent, text) {
    const e = tag === 'svg' || ['g','rect','line','path','text','circle','title'].includes(tag) ? document.createElementNS(NS, tag) : document.createElement(tag);
    for (const k in (attrs || {})) { if (k === 'style') e.setAttribute('style', attrs[k]); else e.setAttribute(k, attrs[k]); }
    if (text !== undefined) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }
  function tipper(box) {
    let t = box.querySelector('.tip'); if (!t) { t = el('div', { class: 'tip' }, box); }
    t.hidden = true;
    return {
      show(ev, txt) { const r = box.getBoundingClientRect(); t.textContent = txt; t.hidden = false;
        const x = ev.clientX - r.left + 12, y = ev.clientY - r.top + 12;
        t.style.left = Math.max(0, Math.min(x, r.width - t.offsetWidth)) + 'px'; t.style.top = y + 'px'; },
      hide() { t.hidden = true; }
    };
  }
  function textW(svg, s) { const t = el('text', {}, svg, s); const w = t.getComputedTextLength(); t.remove(); return w || s.length * 6.5; }
  function niceTicks(lo, hi, n) {
    const step0 = (hi - lo) / n, mag = Math.pow(10, Math.floor(Math.log10(step0))), r = step0 / mag;
    const step = (r >= 5 ? 10 : r >= 2 ? 5 : r >= 1 ? 2 : 1) * mag; const out = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(Math.round(v * 100) / 100);
    return out;
  }


  // ---- selos dos clubes (padrão da camisa titular e sigla; não são os escudos oficiais)
  const hoops = (a, b) => `repeating-linear-gradient(180deg,${a} 0 4.33px,${b} 4.33px 8.66px)`;
  const listras = (a, b) => `repeating-linear-gradient(90deg,${a} 0 4.33px,${b} 4.33px 8.66px)`;
  const tri = (a, b) => `repeating-linear-gradient(90deg,${a} 0 4px,#fff 4px 5.2px,${b} 5.2px 9.2px,#fff 9.2px 10.4px)`;
  const faixa = (bg, ...cs) => { let s = `linear-gradient(180deg,${bg} 0 14%`, p = 14; for (const c of cs) { s += `,${c} ${p}% ${p + 12}%`; p += 12; } return s + `,${bg} ${p}%)`; };
  // [sigla, fundo (padrão da camisa titular), cor da sigla, contorno da sigla]
  const SELO = {
    'Palmeiras': ['PAL', '#006437', '#fff', '#00351d'],
    'Bragantino': ['RBB', '#fff', '#C8102E', '#fff'],
    'Santos': ['SAN', '#fff', '#111', '#fff'],
    'São Paulo': ['SAO', faixa('#fff', '#E30613', '#111'), '#111', '#fff', 1],
    'Mirassol': ['MIR', '#F6D300', '#00843D', '#F6D300'],
    'Corinthians': ['COR', '#fff', '#111', '#fff'],
    'Novorizontino': ['NOV', listras('#F6D300', '#111'), '#111', '#F6D300'],
    'Botafogo-SP': ['BFC', faixa('#fff', '#C8102E', '#111'), '#111', '#fff', 1],
    'Guarani': ['GUA', '#00693E', '#fff', '#00351d'],
    'Portuguesa': ['POR', hoops('#C8102E', '#00693E'), '#fff', '#111'],
    'São Bernardo': ['SBE', '#F6D300', '#111', '#F6D300'],
    'Ferroviária': ['FER', '#6B1230', '#fff', '#3a0a1a'],
    'Juventus': ['JUV', '#7A1631', '#fff', '#3d0b18'],
    'Noroeste': ['NOR', '#D2122E', '#fff', '#7a0000'],
    'Primavera': ['PRI', listras('#C8102E', '#111'), '#fff', '#111'],
    'Capivariano': ['CAP', '#C8102E', '#fff', '#7a0000']
  };
  function selo(c) {
    const s = SELO[c] || [c.slice(0, 3).toUpperCase(), '#888', '#fff', '#333'];
    const sp = el('span', { class: 'badge', 'aria-hidden': 'true', title: c, style: `background:${s[1]};color:${s[2]};--sh:${s[3]}${s[4] ? ';padding-top:7px' : ''}` }, null, s[0]);
    if (ESC[c]) {                          // escudo oficial (14/12/2026); se a imagem falhar, volta o selo
      sp.classList.add('esc'); sp.textContent = '';
      const im = el('img', { src: ESC[c], alt: '', loading: 'lazy', decoding: 'async' }, sp);
      im.onerror = () => { sp.classList.remove('esc'); sp.textContent = s[0]; };
    }
    // clicar no escudo filtra o time (como na NFL e na Champions); dentro de botões vale a ação do botão
    sp.style.cursor = 'pointer';
    sp.addEventListener('click', (e) => { if (sp.closest('button, select, a')) return; e.stopPropagation(); const liga = st.time !== c; setTime(c); if (liga) window.scrollTo({ top: 0, behavior: 'smooth' }); });
    return sp;
  }
  let ESC = {};
  try { fetch('escudos/escudos.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : {})).then((m) => { if (m && Object.keys(m).length) { ESC = m; try { render(); } catch (e) {} } }).catch(() => {}); } catch (e) {}
  function nome(parent, c, direita) {
    const w = el('span', { class: 'cl' }, parent);
    if (!direita) w.appendChild(selo(c));
    el('span', { class: 'nm' }, w, c);
    if (direita) w.appendChild(selo(c));
    return parent;
  }
  const cel = (tr, c) => nome(el('td', { class: 'club' }, tr), c);
  function lista(parent, cs) { const w = el('div', { class: 'clist' }, parent); for (const c of cs) nome(w, c); return w; }

  // ---- estado inicial: filtros
  for (const c of clubes) el('option', { value: c }, $('f-time'), c);
  for (const r of [...new Set(D.jogos.map((j) => j.rodada))]) el('option', { value: String(r) }, $('f-rod'), r + 'ª rodada');
  function lerHash() {
    const h = decodeURIComponent(location.hash.slice(1));
    const c = clubes.find((x) => x.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-') === h);
    st.time = c || '';
  }
  const slug = (c) => c.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-');
  try { lerHash(); } catch (e) {}
  $('f-time').onchange = () => { st.time = $('f-time').value; try { history.replaceState(null, '', st.time ? '#' + slug(st.time) : location.pathname + location.search); } catch (e) {} render(); };
  $('f-rod').onchange = () => { st.rod = $('f-rod').value; render(); };
  $('f-reset').onclick = () => { st.time = ''; st.rod = ''; try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {} render(); };
  window.addEventListener('hashchange', () => { lerHash(); render(); });
  const setTime = (c) => { st.time = st.time === c ? '' : c; $('f-time').value = st.time; $('f-time').onchange(); };

  const M = D.meta;
  $('base-txt').textContent = `Base: classificação de ${M.data_base}, ${/^antes/.test(M.rodada_base) ? M.rodada_base : 'após a ' + M.rodada_base + ' rodada'}${M.nota ? ' (' + M.nota + ')' : ''}. ${D.jogos.length ? `Os ${D.jogos.length} jogos que faltam na 1ª fase e o mata-mata` : 'O mata-mata'} foram sorteados em ${ptn(M.N)} temporadas completas; a tabela final é a média delas. Fonte: ${M.fonte}. Atualizado em ${M.gerado} (Brasília).`;
  $('m1').textContent = `São sorteadas ${ptn(M.N)} temporadas completas, rodada a rodada, com gols de distribuição de Poisson; dentro de cada temporada a tabela e a forma dos times são atualizadas antes da rodada seguinte. Média da liga: ${M.mu.toLocaleString('pt-BR')} gols por time por jogo (${M.muH.toLocaleString('pt-BR')} do mandante, ${M.muA.toLocaleString('pt-BR')} do visitante).`;

  const f1 = (x) => Number(x).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  { const B = D.brier || {}; const CM = B.mercado || {}; const w = B.peso_mercado ?? 0.5;
    $('m-mercado').textContent = (B.n_linhas ? `Mercado: nos ${B.n_linhas} jogos com cotação publicada, o gol esperado é ${Math.round(100 - 100 * w)}% do modelo e ${Math.round(100 * w)}% do que as cotações (1, X, 2) indicam. Fonte: ${B.linhas_fonte}. ` : 'Mercado: nenhuma cotação registrada nesta atualização; todos os jogos usam só o modelo. ')
      + 'O peso do mercado se ajusta sozinho: a cada jogo disputado, o modelo compara quem acertou mais e move o peso aos poucos, entre 25% e 85% (começa em 50%).'
      + (CM.n ? ` Até agora (${CM.n} jogos com cotação): só o modelo teria Brier ${CM.brier_modelo.toLocaleString('pt-BR')}, só o mercado ${CM.brier_mercado.toLocaleString('pt-BR')}.` : ''); }
  $('m-brier').textContent = D.brier && D.brier.n ? `Acerto do modelo até agora: ${D.brier.n} jogos, Brier ${D.brier.brier.toLocaleString('pt-BR', { minimumFractionDigits: 3 })} (quanto menor, melhor; chutar 1/3 para tudo dá 0,667).` : 'Acerto do modelo até agora: ainda sem jogos conferidos (as previsões da próxima rodada são guardadas antes dos jogos; chutar 1/3 para tudo dá Brier 0,667).';

  // ---- briga por
  const CHIP = { '1º lugar': 'tit', 'Top 4 (mando)': 'tit', 'Vaga nas quartas': 'g6', 'Classificado': 'g6', 'Fugir do Z2': 'z4', 'Rebaixado': 'reb', 'Fora das quartas': '' };
  const chip = (parent, txt) => el('span', { class: 'chip ' + (CHIP[txt] ?? '') }, parent, txt);
  const baseTab = D.evol[baseR];
  const posFinal = Object.fromEntries(D.tabela.map((r) => [r.clube, r.pos]));

  // ---- cartões
  function cards() {
    const box = $('cards'); box.replaceChildren();
    const card = (cls, lbl, big, small) => { const c = el('div', { class: 'card ' + cls }, box); el('div', { class: 'lbl' }, c, lbl); if (big !== null) el('div', { class: 'big' }, c, big); if (small) el('div', { class: 'small' }, c, small); return c; };
    if (!st.time) {
      const fv = D.tabela.slice().sort((a, b) => b.prob_titulo - a.prob_titulo)[0], lid = D.tabela[0];
      const c0 = card('gold', 'Favorito ao título', null, `${pct(fv.prob_titulo)} de chance de título`);
      const bg = el('div', { class: 'big' }); nome(bg, fv.clube); c0.insertBefore(bg, c0.lastChild);
      const c1 = card('', 'Líder projetado da 1ª fase', null, `${lid.P_final} pontos · ${pct(lid.prob_lider)} de chance de terminar em 1º`);
      const b1 = el('div', { class: 'big' }); nome(b1, lid.clube); c1.insertBefore(b1, c1.lastChild);
      lista(card('blue', 'G8 projetado (quartas)', null, null), D.tabela.slice(0, 8).map((r) => r.clube));
      lista(card('red', 'Z2 projetado (queda)', null, null), D.tabela.slice(14).map((r) => r.clube));
    } else {
      const f = final[st.time], b = baseTab.find((x) => x.clube === st.time);
      if (b.J) card(f.pos === 1 ? 'gold' : '', 'Hoje → fim da 1ª fase', `${b.pos}º → ${f.pos}º`, `${b.P} → ${f.P_final} pontos`);
      else card('', 'Fim da 1ª fase (projeção)', `${f.pos}º`, `${f.P_final} pontos em 8 jogos`);
      const c2 = card('', 'Briga por', null, null); const d2 = el('div', { class: 'clist' }, c2); nome(d2, st.time); chip(d2, f.briga);
      card('blue', 'Chance de quartas', pct(f.prob_g8), `Top 4, com mando: ${pct(f.prob_g4)}`);
      card('gold', 'Chance de título', pct(f.prob_titulo), `Final: ${pct(f.ko_final)}`);
      card('red', 'Chance de queda', pct(f.prob_z2), `Posição mais provável: ${f.probs_pos.indexOf(Math.max(...f.probs_pos)) + 1}º`);
    }
  }

  // ---- tabela (atual + projeção)
  function tabelaPrincipal() {
    $('s-tabela').textContent = `Classificação real de ${M.data_base}, com a projeção até o fim da 1ª fase ao lado.`;
    const tb = $('tb'); tb.replaceChildren();
    for (const r of baseTab) {
      const f = final[r.clube];
      const tr = el('tr', { class: zona(r.pos) + (st.time === r.clube ? ' sel' : '') }, tb);
      el('td', { class: 'pos' }, tr, r.pos); cel(tr, r.clube);
      el('td', { class: 'strong' }, tr, r.P); el('td', {}, tr, r.J); el('td', {}, tr, `${r.V}-${r.E}-${r.D}`);
      el('td', {}, tr, r.SG > 0 ? '+' + r.SG : r.SG); 
      const mov = r.pos - f.pos;
      const tdp = el('td', {}, tr); el('span', { class: 'strong' }, tdp, f.P_final + ' · ' + f.pos + 'º ');
      el('span', { class: mov > 0 ? 'up' : mov < 0 ? 'down' : 'muted' }, tdp, mov > 0 ? '▲' + mov : mov < 0 ? '▼' + (-mov) : '');
      el('td', {}, tr, pct(f.prob_g8)); el('td', {}, tr, pct(f.prob_titulo)); el('td', {}, tr, pct(f.prob_z2));
      chip(el('td', { class: 'l' }, tr), f.briga);
      tr.addEventListener('click', () => setTime(r.clube));
    }
  }

  // ---- onde cada time deve terminar: uma barra por time, em 4 faixas (01/01/2027, no lugar do mapa de posições)
  function heat() {
    const box = $('dz'); box.replaceChildren();
    const lst = D.tabela.filter((r) => !st.time || r.clube === st.time).sort((a, b) => b.prob_g8 - a.prob_g8 || b.prob_g4 - a.prob_g4 || a.prob_z2 - b.prob_z2);
    const cab = el('div', { class: 'dz-cab' }, box); el('span', {}, cab, 'Time'); el('span', {}, cab, 'Vai às quartas');
    for (const f of lst) {
      const meio = Math.max(0, 100 - f.prob_g8 - f.prob_z2), fx = [['z1', f.prob_g4, 'quartas em casa'], ['z2', f.prob_g8 - f.prob_g4, 'quartas fora'], ['z3', meio, 'eliminado'], ['z4', f.prob_z2, 'rebaixado']];
      const row = el('div', { class: 'dz-row' }, box);
      nome(el('div', { class: 'dz-t' }, row), f.clube); el('div', { class: 'dz-n' }, row, f.prob_g8 >= 1 && f.prob_g8 <= 99 ? Math.round(f.prob_g8) + '%' : f.prob_g8 === 100 ? '100%' : pct(f.prob_g8));
      const b = el('div', { class: 'dz-b', role: 'img', 'aria-label': fx.map(([, p, t]) => `${t} ${Math.round(p)}%`).join(', '), title: fx.map(([, p, t]) => `${t}: ${pct(Math.round(p * 10) / 10)}`).join(' · ') }, row);
      for (const [c, p] of fx) if (p >= 0.05) el('i', { class: c, style: `width:${p}%` }, b, p >= 9 ? Math.round(p) + '%' : '');
      row.addEventListener('click', () => setTime(f.clube));
    }
    if (st.time) { const t = el('button', { type: 'button', class: 'btn dz-todos' }, box, 'Ver todos os times'); t.onclick = () => setTime(st.time); }
  }

  function textoConfronto(j) {
    const cf = j.confronto; if (!cf) return '';
    const p = [`Histórico (${j.mandante}): ${cf.jogos} jogos, ${cf.geral}`];
    if (cf.casa) p.push(`em casa ${cf.casa}`);
    if (cf.n_recentes) p.push(`últimos ${cf.n_recentes}: ${cf.recentes}`);
    if (cf.decisivos) p.push(`mata-matas ${cf.decisivos}`);
    const v = cf.vantagem, quem = v > 0 ? j.mandante : j.visitante;
    p.push(Math.abs(v) < 1 ? 'peso do confronto: neutro' : `peso do confronto: ${quem} +${Math.abs(v).toLocaleString('pt-BR')}% de gols esperados`);
    return p.join(' · ');
  }

  // ---- jogos que faltam (compacto)
  function jogos() {
    const box = $('jogos'); box.replaceChildren();
    const lista = D.jogos.filter((j) => (!st.rod || String(j.rodada) === st.rod) && (!st.time || j.mandante === st.time || j.visitante === st.time));
    $('t-jogos').textContent = st.time ? `Jogos que faltam: ${st.time}` : 'Jogos que faltam';
    if (!lista.length) { el('p', { class: 'empty' }, box, 'Nenhum jogo restante para este filtro.'); return; }
    let rod = null;
    for (const j of lista) {
      if (j.rodada !== rod) { rod = j.rodada; el('h3', {}, box, `${rod}ª rodada`); }
      const me = st.time && (j.mandante === st.time || j.visitante === st.time);
      const row = el('div', { class: 'jrow' + (me ? ' me' : '') }, box);
      const a = el('div', { class: 'side' + (j.resultado === 'Mandante' ? ' w' : '') }, row);
      nome(a, j.mandante); chip(a, j.briga_mandante);
      const mid = el('div', { class: 'mid' }, row);
      el('div', { class: 'sc' }, mid, j.placar_projetado.replace('x', ' × '));
      const b = el('div', { class: 'bar', role: 'img', 'aria-label': `Mandante ${Math.round(j.p_mandante)}%, empate ${Math.round(j.p_empate)}%, visitante ${Math.round(j.p_visitante)}%` }, mid);
      [['bm', j.p_mandante], ['be', j.p_empate], ['bv', j.p_visitante]].forEach(([c, p]) => el('i', { class: c, style: `width:${p}%` }, b, p >= 12 ? Math.round(p) + '%' : ''));
      const v = el('div', { class: 'side r' + (j.resultado === 'Visitante' ? ' w' : '') }, row);
      nome(v, j.visitante, true); chip(v, j.briga_visitante);
      const cf = j.confronto;
      if (cf) {
        const h = el('div', { class: 'h2h' }, row);
        if (cf.rivalidade !== 'nenhuma') el('span', { class: 'chip riv' }, h, cf.rivalidade === 'classico_local' ? 'Clássico' : 'Rivalidade');
        el('span', {}, h, textoConfronto(j));
      }
    }
  }

  // ---- abas
  let aba = 'proj';
  try { const a0 = localStorage.getItem('pau-aba'); aba = ['sim', 'ko'].includes(a0) ? a0 : 'proj'; } catch (e) {}
  function setAba(a) {
    aba = a; try { localStorage.setItem('pau-aba', a); } catch (e) {}
    for (const k of ['proj', 'sim', 'ko']) { $('v-' + k).hidden = k !== a; $('tab-' + k).setAttribute('aria-selected', String(k === a)); }
    render();
  }
  for (const k of ['proj', 'sim', 'ko']) $('tab-' + k).addEventListener('click', () => setAba(k));

  // ---- simulador
  const SKEY = 'pau-sim:2027';
  const gid = (j) => j.rodada + '|' + j.mandante + '|' + j.visitante;
  let sim = {};
  try { sim = JSON.parse(localStorage.getItem(SKEY) || '{}') || {}; } catch (e) { sim = {}; }
  const salvar = () => { try { localStorage.setItem(SKEY, JSON.stringify(sim)); } catch (e) {} };
  const valido = (v) => v && Number.isInteger(v[0]) && Number.isInteger(v[1]) && v[0] >= 0 && v[1] >= 0;
  const proj = (j) => j.placar_projetado.split('x').map(Number);
  $('sim-fill-empty').onclick = () => { for (const j of D.jogos) if (!valido(sim[gid(j)])) sim[gid(j)] = proj(j); salvar(); simJogos(); simTabela(); };
  // Sorteio: primeiro o resultado pelas chances do jogo (mandante / empate / visitante), depois um placar
  // compatível com esse resultado, sorteado pelos gols esperados de cada time.
  const poisR = (l) => { const L = Math.exp(-l); let k = 0, p = 1; do { k++; p *= Math.random(); } while (p > L && k < 12); return k - 1; };
  function sorteia(j) {
    const u = Math.random() * (j.p_mandante + j.p_empate + j.p_visitante);
    const r = u < j.p_mandante ? 'm' : u < j.p_mandante + j.p_empate ? 'e' : 'v';
    for (let t = 0; t < 500; t++) {
      const g = [poisR(j.xg_mandante), poisR(j.xg_visitante)];
      if ((r === 'm' && g[0] > g[1]) || (r === 'v' && g[0] < g[1]) || (r === 'e' && g[0] === g[1])) return g;
    }
    return r === 'm' ? [1, 0] : r === 'v' ? [0, 1] : [1, 1];
  }
  $('sim-fill-all').onclick = () => { for (const j of D.jogos) sim[gid(j)] = sorteia(j); salvar(); simJogos(); simTabela(); };
  $('sim-clear').onclick = () => { sim = {}; salvar(); simJogos(); simTabela(); };

  const ordemBase = Object.fromEntries(baseTab.map((r) => [r.clube, r.pos]));
  function calcSim(completo) {             // completo: jogo sem palpite entra com a projeção
    const m = {}; for (const r of baseTab) m[r.clube] = { ...r };
    for (const j of D.jogos) {
      const v = valido(sim[gid(j)]) ? sim[gid(j)] : completo ? proj(j) : null; if (!v) continue;
      const h = m[j.mandante], a = m[j.visitante], [gh, ga] = v;
      h.J++; a.J++; h.GP += gh; h.GC += ga; a.GP += ga; a.GC += gh;
      if (gh > ga) { h.P += 3; h.V++; a.D++; } else if (gh < ga) { a.P += 3; a.V++; h.D++; } else { h.P++; a.P++; h.E++; a.E++; }
    }
    const arr = Object.values(m).map((r) => ({ ...r, SG: r.GP - r.GC }));
    arr.sort((x, y) => y.P - x.P || y.V - x.V || y.SG - x.SG || y.GP - x.GP || ordemBase[x.clube] - ordemBase[y.clube]);
    arr.forEach((r, i) => { r.pos = i + 1; });
    return arr;
  }
  function simTabela() {
    const t = calcSim(); const bpos = Object.fromEntries(baseTab.map((r) => [r.clube, r.pos]));
    const n = D.jogos.filter((j) => valido(sim[gid(j)])).length;
    $('sim-count').textContent = `${n} de ${D.jogos.length} jogos preenchidos`;
    const cb = $('sim-cards'); cb.replaceChildren();
    const mk = (cls, lbl) => { const c = el('div', { class: 'card ' + cls }, cb); el('div', { class: 'lbl' }, c, lbl); return c; };
    const cl = mk('gold', n === D.jogos.length ? '1º da 1ª fase' : 'Líder'); const bl = el('div', { class: 'big' }, cl); nome(bl, t[0].clube); el('div', { class: 'small' }, cl, t[0].P + ' pontos');
    lista(mk('blue', 'G8 (quartas)'), t.slice(0, 8).map((r) => r.clube));
    lista(mk('red', 'Z2 (queda)'), t.slice(14).map((r) => r.clube));
    const tb = $('tb-sim'); tb.replaceChildren();
    for (const r of t) {
      const tr = el('tr', { class: zona(r.pos) + (st.time === r.clube ? ' sel' : '') }, tb); const mov = bpos[r.clube] - r.pos;
      el('td', { class: 'pos' }, tr, r.pos); cel(tr, r.clube); el('td', { class: 'strong' }, tr, r.P);
      el('td', {}, tr, r.J); el('td', {}, tr, `${r.V}-${r.E}-${r.D}`); el('td', {}, tr, r.SG > 0 ? '+' + r.SG : r.SG);
      el('td', { class: mov > 0 ? 'up' : mov < 0 ? 'down' : 'muted' }, tr, mov > 0 ? '▲' + mov : mov < 0 ? '▼' + (-mov) : '–');
      tr.addEventListener('click', () => setTime(r.clube));
    }
  }
  function simJogos() {
    const box = $('sim-games'); box.replaceChildren();
    const rf = st.rod;
    const lista = D.jogos.filter((j) => (!rf || String(j.rodada) === rf) && (!st.time || j.mandante === st.time || j.visitante === st.time));
    if (!lista.length) { el('p', { class: 'empty' }, box, 'Nenhum jogo restante para este filtro.'); return; }
    let rodAtual = null;
    for (const j of lista) {
      if (j.rodada !== rodAtual) { rodAtual = j.rodada; el('h3', {}, box, `${j.rodada}ª rodada`); }
      const id = gid(j), v = sim[id];
      const card = el('div', { class: 'game' + (valido(v) ? ' done' : '') + (st.time && (j.mandante === st.time || j.visitante === st.time) ? ' me' : '') }, box);
      const row = el('div', { class: 'row' }, card);
      nome(el('span', {}, row), j.mandante);
      const sc = el('div', { class: 'score' }, row);
      const mkIn = (k, lbl) => { const i = el('input', { type: 'number', inputmode: 'numeric', min: '0', max: '20', id: 'g-' + k + '-' + id.replace(/[^a-zA-Z0-9]/g, '_'), 'aria-label': lbl }, sc); i.value = v && Number.isInteger(v[k]) ? v[k] : ''; return i; };
      const ih = mkIn(0, 'Gols do ' + j.mandante); el('span', { class: 'sub' }, sc, '×'); const ia = mkIn(1, 'Gols do ' + j.visitante);
      nome(el('span', {}, row), j.visitante, true);
      const upd = () => {
        const a = ih.value === '' ? null : Math.max(0, Math.min(20, parseInt(ih.value, 10))), b = ia.value === '' ? null : Math.max(0, Math.min(20, parseInt(ia.value, 10)));
        if (a === null && b === null) delete sim[id]; else sim[id] = [a, b];
        card.classList.toggle('done', valido(sim[id])); salvar(); simTabela();
      };
      ih.addEventListener('input', upd); ia.addEventListener('input', upd);
      const q = el('div', { class: 'quick' }, card);
      const pj = proj(j), pjRes = pj[0] > pj[1] ? 'm' : pj[0] < pj[1] ? 'v' : 'e';
      const placarDe = (r) => r === pjRes ? pj : r === 'm' ? [1, 0] : r === 'v' ? [0, 1] : [1, 1];
      const resAtual = () => { const v = sim[id]; return valido(v) ? (v[0] > v[1] ? 'm' : v[0] < v[1] ? 'v' : 'e') : null; };
      const opts = [['m', j.mandante, j.p_mandante], ['e', 'Empate', j.p_empate], ['v', j.visitante, j.p_visitante]];
      const bts = {};
      const marca = () => { const r = resAtual(); for (const k in bts) bts[k].setAttribute('aria-pressed', String(k === r)); };
      for (const [k, nome, p] of opts) {
        const b = el('button', { type: 'button', class: 'opt', 'aria-pressed': 'false', title: 'Clique de novo para limpar o palpite' }, q);
        const on = el('span', { class: 'on' }, b); if (k !== 'e') on.appendChild(selo(nome)); el('span', {}, on, nome); el('span', { class: 'pc' }, b, pct(p));
        b.addEventListener('click', () => {
          if (resAtual() === k) { ih.value = ''; ia.value = ''; } else { const [a, c] = placarDe(k); ih.value = a; ia.value = c; }
          upd(); marca();
        });
        bts[k] = b;
      }
      ih.addEventListener('input', marca); ia.addEventListener('input', marca);
      marca();
      el('span', { class: 'hint' }, q, `Projeção: ${j.placar_projetado.replace('x', ' × ')}` + (j.confronto ? ' · ' + textoConfronto(j) : ''));
    }
  }

  // ---- mata-mata (01/01/2027): chave no mesmo desenho da Champions e da NBA
  const K = D.ko, IV = K.final === 'ida_volta';
  $('m-final').textContent = IV ? 'Final simulada em ida e volta, como em 2026, com a volta na casa da melhor campanha (a FPF ainda vai confirmar o formato de 2027).' : 'Final em jogo único, na casa da melhor campanha.';
  const hora = (j) => { const m = String(j.inicio || '').match(/T(\d\d):(\d\d)/); return m ? +m[1] + 'h' + (m[2] === '00' ? '' : m[2]) : ''; };
  const GRANDES = ['Corinthians', 'Palmeiras', 'Santos', 'São Paulo'];
  const pois = (l) => { const p = []; let v = Math.exp(-l); for (let k = 0; k <= 12; k++) { p.push(v); v = v * l / (k + 1); } return p; };
  const conv = (a, b) => { const r = new Array(a.length + b.length - 1).fill(0); a.forEach((x, i) => b.forEach((y, j) => { r[i + j] += x * y; })); return r; };
  const soft = (l) => l > 2.5 ? 2.5 + (l - 2.5) / 2 : l;
  function lam(h, a) {                     // gols esperados [mandante, visitante]
    let x = soft(M.muH * D.forca[h][0] * D.forca[a][1]), y = soft(M.muA * D.forca[a][0] * D.forca[h][1]);
    if (GRANDES.includes(h) && GRANDES.includes(a)) { const g = Math.sqrt(x * y), lim = (v, o) => Math.max(o * .95, Math.min(o * 1.05, v)); [x, y] = [lim(x ** .75 * g ** .25, x), lim(y ** .75 * g ** .25, y)]; }
    return [x, y];
  }
  function ganha(gx, gy) { let w = 0, e = 0; gx.forEach((p, i) => gy.forEach((q, j) => { if (i > j) w += p * q; else if (i === j) e += p * q; })); return w + e / 2; }
  // chance de hi (melhor campanha) avançar; feitos: jogos reais já disputados do confronto
  function pAvanca(hi, lo, final, feitos) {
    const um = (h, a) => { const r = feitos.find((j) => j.mandante === h); const so = (k) => { const v = new Array(k + 1).fill(0); v[k] = 1; return v; };
      if (r) return [so(r.gm), so(r.gv)]; const [x, y] = lam(h, a); return [pois(x), pois(y)]; };
    const [v1, v2] = um(hi, lo); if (!final || !IV) return ganha(v1, v2);
    const [i2, i1] = um(lo, hi); return ganha(conv(i1, v1), conv(i2, v2));
  }
  const KKEY = 'pau-ko:2027';
  let picks = {}; try { picks = JSON.parse(localStorage.getItem(KKEY) || '{}') || {}; } catch (e) {}
  const salvaK = () => { try { localStorage.setItem(KKEY, JSON.stringify(picks)); } catch (e) {} };
  let koModo = null;                       // 'proj' = completa vazios com o favorito; 'sorteio' = sorteia tudo
  $('ko-clear').onclick = () => { picks = {}; salvaK(); koRender(); };
  $('ko-fill-empty').onclick = () => { koModo = 'proj'; koRender(); };
  $('ko-sorteia').onclick = () => { picks = {}; koModo = 'sorteio'; koRender(); };
  const fmtJogo = (j) => j.gm == null ? `${j.data ? j.data.slice(0, 5) + ' ' : ''}${hora(j) ? hora(j) + ' ' : ''}${j.mandante} x ${j.visitante}`
    : `${j.mandante} ${j.gm} x ${j.gv} ${j.visitante}${j.pen_m != null ? ` (${j.pen_m} x ${j.pen_v} nos pênaltis)` : ''}${j.provisorio ? ' (provisório)' : ''}`;
  function koRender() {
    const n = D.jogos.filter((j) => valido(sim[gid(j)])).length;
    const camp = {};                       // campanha de cada time, somada fase a fase
    let base;
    if (!D.jogos.length) { base = baseTab.map((r) => r.clube); $('ko-aviso').textContent = 'Chave real, com a classificação final da 1ª fase.'; for (const r of baseTab) camp[r.clube] = { ...r }; }
    else if (!n) { base = D.tabela.map((r) => r.clube); $('ko-aviso').textContent = 'Base: tabela projetada da 1ª fase. Preencha jogos na aba Simulador para montar a chave com os seus palpites.'; for (const r of D.tabela) camp[r.clube] = { P: r.P_final, V: r.V, GP: r.GP, GC: r.GC }; }
    else { const t = calcSim(true); base = t.map((r) => r.clube); $('ko-aviso').textContent = n < D.jogos.length ? `Base: seus ${n} palpites, com a projeção nos outros ${D.jogos.length - n} jogos.` : 'Base: sua tabela do Simulador, com todos os jogos preenchidos.'; for (const r of t) camp[r.clube] = { ...r }; }
    const pos = Object.fromEntries(base.map((c, i) => [c, i + 1]));
    const melhor = (x, y) => camp[y].P - camp[x].P || camp[y].V - camp[x].V || (camp[y].GP - camp[y].GC) - (camp[x].GP - camp[x].GC) || camp[y].GP - camp[x].GP || pos[x] - pos[y];
    const soma = (t, gp, gc) => { const c = camp[t]; c.P += gp > gc ? 3 : gp === gc ? 1 : 0; c.V += gp > gc; c.GP += gp; c.GC += gc; };
    const box = $('bracket'); box.replaceChildren();
    const col = (tit) => { const c = el('div', { class: 'bcol' }, box); el('h3', {}, c, tit); return c; };
    function lado(card, tm, dir, ven, travado, clique) {
      const bt = el('button', { type: 'button', class: 'lado' + (dir ? ' r' : '') + (ven ? ' ven' : ''), 'aria-pressed': String(!!ven) }, card);
      if (!tm || travado) bt.setAttribute('disabled', 'true');
      if (!tm) { el('span', { class: 'vaz' }, bt, 'A definir'); return; }
      const s = el('span', { class: 'sd' }, null, pos[tm] + 'º'), nw = el('span', {}, null); nome(nw, tm, dir);
      if (dir) bt.append(nw, s); else bt.append(s, nw);
      if (!travado) { bt.title = 'Toque para escolher quem avança (toque de novo para desfazer)'; bt.addEventListener('click', clique); }
    }
    function tie(pai, id, a, b, fase, tag) {
      const card = el('div', { class: 'ser' + (st.time && (st.time === a || st.time === b) ? ' sel' : '') }, pai);
      if (tag) el('div', { class: 'tag' }, card, tag);
      if (!a || !b) { lado(card, a || b, false, false, true); el('div', { class: 'p' }, card, ''); lado(card, null, true, false, true); return null; }
      const rs = K.reais.filter((j) => j.fase === fase && [a, b].includes(j.mandante) && [a, b].includes(j.visitante)).sort((x, y) => String(x.inicio).localeCompare(String(y.inicio)));
      const [hi, lo] = [a, b], fin = fase === 'final', legs = fin && IV ? 2 : 1;      // hi: melhor campanha (decide em casa)
      const feitos = rs.filter((j) => j.gm != null);
      const gt = (js, t) => js.reduce((q, j) => q + (j.mandante === t ? j.gm : j.gv), 0);
      let venc = null;
      if (feitos.length >= legs) { const x = gt(feitos, hi), y = gt(feitos, lo), u = feitos[feitos.length - 1];
        venc = x > y ? hi : y > x ? lo : u.pen_m != null && u.pen_m !== u.pen_v ? (u.pen_m > u.pen_v ? u.mandante : u.visitante) : u.vencedor || null; }
      const ph = pAvanca(hi, lo, fin, feitos);
      // placares digitados: perna k (na final em ida e volta, a 1ª é na casa de lo)
      const sc = venc ? [] : (picks[id + '#'] || []);
      const perna = (k) => { const m = legs === 2 && k === 0 ? lo : hi; const r = feitos.find((j) => j.mandante === m); if (r) return { [r.mandante]: r.gm, [r.visitante]: r.gv, real: true };
        const g = sc[k] || {}; return g; };
      const ps = Array.from({ length: legs }, (_, k) => perna(k)); const cheio = ps.every((g) => g[hi] != null && g[lo] != null);
      const tot = (t) => ps.reduce((q, g) => q + g[t], 0); const digitado = !venc && sc.some((g) => g && (g[hi] != null || g[lo] != null));
      if (venc) picks[id] = venc; else if (cheio && digitado && tot(hi) !== tot(lo)) picks[id] = tot(hi) > tot(lo) ? hi : lo;
      let pk = picks[id];
      if (pk !== hi && pk !== lo) { pk = koModo === 'proj' ? (ph >= 0.5 ? hi : lo) : koModo === 'sorteio' ? (Math.random() < ph ? hi : lo) : null; if (pk) picks[id] = pk; else delete picks[id]; }
      const clique = (t) => () => { const empate = cheio && digitado && tot(hi) === tot(lo); if (picks[id] === t) delete picks[id]; else picks[id] = t; if (!empate) delete picks[id + '#']; salvaK(); koRender(); };
      lado(card, hi, false, pk === hi, !!venc, clique(hi));
      el('div', { class: 'p' }, card, venc ? `${gt(feitos, hi)} x ${gt(feitos, lo)}` : Math.round(ph * 100) + '%');
      lado(card, lo, true, pk === lo, !!venc, clique(lo));
      if (!venc) for (let k = 0; k < legs; k++) {
        if (ps[k].real) continue;
        const r = el('div', { class: 'scores' }, card), nj = legs === 2 ? (k ? 'volta' : 'ida') : 'placar'; el('span', { class: 'scl' }, r, nj);
        [hi, lo].forEach((t, i) => {
          if (i) el('span', {}, r, '×');
          const inp = el('input', { type: 'number', min: '0', max: '20', inputmode: 'numeric', 'aria-label': `Gols de ${t}, ${nj}` }, r);
          if (ps[k][t] != null) inp.value = ps[k][t];
          inp.addEventListener('change', () => {
            const arr = Array.from({ length: legs }, (_, q) => { const g = (picks[id + '#'] || [])[q] || {}; const o = {}; for (const x of [hi, lo]) if (g[x] != null) o[x] = g[x]; return o; });
            if (inp.value === '') delete arr[k][t]; else arr[k][t] = Math.max(0, Math.min(20, Math.round(+inp.value)));
            if (arr.some((g) => Object.keys(g).length)) picks[id + '#'] = arr; else delete picks[id + '#'];
            if (arr.every((g) => g[hi] != null && g[lo] != null)) { const d = arr.reduce((q, g) => q + g[hi] - g[lo], 0); if (!d) delete picks[id]; }
            salvaK(); koRender();
          });
        });
      }
      if (cheio && digitado && tot(hi) === tot(lo)) el('div', { class: 'legs' }, card, pk ? `${pk} vence nos pênaltis` : 'Empate: toque em quem vence nos pênaltis');
      if (rs.length) el('div', { class: 'legs' }, card, rs.map(fmtJogo).join(' · '));
      if (!fin && pk) {                    // soma na campanha (define semifinal e mando da final)
        if (cheio && (venc || digitado)) { soma(hi, tot(hi), tot(lo)); soma(lo, tot(lo), tot(hi)); }
        else soma(pk, 1, 0);
      }
      return pk || null;
    }
    const c1 = col('Quartas de final · ' + K.datas.quartas);
    const reaisDe = (f, n) => { const r = K.reais.filter((j) => j.fase === f); return r.length === n ? r.map((j) => [j.mandante, j.visitante]) : null; };   // confrontos já publicados
    const pq = (reaisDe('quartas', 4) || []).sort((x, y) => Math.min(pos[x[0]], pos[x[1]]) - Math.min(pos[y[0]], pos[y[1]]));
    if (!pq.length) pq.push(... [0, 1, 2, 3].map((i) => [base[i], base[7 - i]]));
    const qf = pq.map(([h, a], i) => tie(c1, 'qf' + (i + 1), h, a, 'quartas', `${pos[h]}º x ${pos[a]}º`));
    const c2 = col('Semifinais · ' + K.datas.semi); let s = [null, null, null, null];
    if (qf.every(Boolean)) s = qf.slice().sort(melhor);
    if (!qf.every(Boolean)) el('p', { class: 'sub' }, c2, 'Os confrontos saem quando os 4 classificados estiverem definidos, pela campanha geral.');
    const sr = reaisDe('semi', 2), ps = sr || [[s[0], s[3]], [s[1], s[2]]];
    const sf = ps.map(([h, a], i) => tie(c2, 'sf' + (i + 1), h, a, 'semi', sr ? '' : i ? '2ª melhor campanha x 3ª' : 'Melhor campanha x 4ª'));
    const c3 = col('Final · ' + K.datas.final.replace('final ', '')); let f = sf.every(Boolean) ? sf.slice().sort(melhor) : sf;
    const fr = K.reais.filter((j) => j.fase === 'final'); if (fr.length) { const u = fr[fr.length - 1]; f = IV && fr.length === 1 ? [u.visitante, u.mandante] : [u.mandante, u.visitante]; }
    const campeao = tie(c3, 'final', f[0], f[1], 'final', IV ? 'Ida e volta · volta na casa da melhor campanha' : 'Jogo único');
    const cc = el('div', { class: 'campeao' }, c3); el('div', { class: 'lbl' }, cc, 'Campeão nesta chave');
    if (campeao) nome(el('div', { class: 'big' }, cc), campeao); else el('div', { class: 'small' }, cc, 'A definir');
    if (koModo) { koModo = null; salvaK(); }
    const NF = { quartas: 'Quartas', semi: 'Semifinal', final: 'Final' };
    const prox = K.proximos.filter((j) => !st.time || j.mandante === st.time || j.visitante === st.time);
    $('p-ko-prox').hidden = !prox.length; const ul = $('ko-prox'); ul.replaceChildren();
    for (const j of prox) {
      const li = el('li', {}, ul); el('div', { class: 'cnt' }, li, [NF[j.fase], j.data, hora(j)].filter(Boolean).join(' · '));
      const tm = el('div', { class: 'teams' }, li); nome(el('span', {}, tm), j.mandante); el('span', { class: 'sc' }, tm, 'x'); nome(el('span', {}, tm), j.visitante, true);
      const bar = el('div', { class: 'bar' }, li);
      for (const [k, cl] of [['p_mandante', 'bm'], ['p_empate', 'be'], ['p_visitante', 'bv']]) el('i', { class: cl, style: `width:${j[k]}%` }, bar, j[k] >= 9 ? Math.round(j[k]) + '%' : '');
    }
    const kc = $('ko-cards'); kc.replaceChildren(); const fav = D.tabela.slice().sort((a, b) => b.prob_titulo - a.prob_titulo);
    const card = (cls, lbl) => { const c = el('div', { class: 'card ' + cls }, kc); el('div', { class: 'lbl' }, c, lbl); return c; };
    if (!st.time) {
      const c = card('gold', 'Favorito ao título'); nome(el('div', { class: 'big' }, c), fav[0].clube); el('div', { class: 'small' }, c, `${pct(fav[0].prob_titulo)} de chance`);
      lista(card('', 'Próximos favoritos'), fav.slice(1, 5).map((r) => r.clube));
    } else for (const [l, k] of [['Chance de quartas', 'prob_g8'], ['Chance de semifinal', 'ko_semi'], ['Chance de final', 'ko_final'], ['Chance de título', 'prob_titulo']]) el('div', { class: 'big' }, card(k === 'prob_titulo' ? 'gold' : '', l), pct(final[st.time][k]));
    const tb = $('tb-ko'); tb.replaceChildren();
    for (const r of fav) {
      if (st.time && r.clube !== st.time) continue;      // filtro: só o time escolhido
      const tr = el('tr', { class: st.time === r.clube ? 'sel' : '' }, tb); cel(tr, r.clube);
      for (const k of ['prob_g8', 'ko_semi', 'ko_final', 'prob_titulo']) el('td', { class: k === 'prob_titulo' ? 'strong' : '' }, tr, pct(r[k]));
      tr.addEventListener('click', () => setTime(r.clube));
    }
  }

  function render() {
    $('f-time').value = st.time; $('f-rod').value = st.rod;
    $('f-state').textContent = (st.time || 'Todos os times') + ' · ' + (st.rod ? st.rod + 'ª rodada' : 'todas as rodadas');
    if (aba === 'proj') { cards(); tabelaPrincipal(); heat(); jogos(); }
    else if (aba === 'sim') { simJogos(); simTabela(); }
    else koRender();
  }
  if (M.fase_encerrada) {                  // 1ª fase encerrada: abre no mata-mata
    $('titulo').textContent = 'Paulistão 2027: mata-mata';
    if (aba === 'sim') aba = 'ko'; let s0 = null; try { s0 = localStorage.getItem('pau-aba-mm'); localStorage.setItem('pau-aba-mm', '1'); } catch (e) {} if (!s0) aba = 'ko';
  }
  setAba(aba);
  let rt, lastW = 0; new ResizeObserver((ents) => { const w = Math.round(ents[0].contentRect.width); if (w === lastW) return; lastW = w; clearTimeout(rt); rt = setTimeout(() => {}, 120); }).observe(document.querySelector('.wrap'));
})();
</script>
<script>window.APP_TABS = {"chave": "pau-app-aba", "proximos": true, "tabs": [{"id": "tabela", "rotulo": "Tabela", "aba": "proj", "paineis": ["#p-tabela"]}, {"id": "jogos", "rotulo": "Jogos", "aba": "proj", "paineis": ["#p-proximos"]}, {"id": "chances", "rotulo": "Chances", "aba": "proj", "paineis": ["#cards", "#p-heat"]}, {"id": "simulador", "rotulo": "Simulador", "aba": "sim"}, {"id": "mata", "rotulo": "Mata-mata", "aba": "ko"}]};</script>
<script>(function () { /* mata-mata em andamento: a aba Simulador some e o login dos palpites vai para a chave */
  if (!JSON.parse(document.getElementById('br-data').textContent).meta.fase_encerrada) return;
  window.FASE_KO = true; window.APP_TABS.tabs = window.APP_TABS.tabs.filter(function (t) { return t.id !== 'simulador' && t.id !== 'jogos'; }); })();</script>
<script src="../comum/app.js"></script>
<script>window.PALPITES = {"simulador": "paulistao", "chaves": ["pau-sim:2027", "pau-ko:2027"], "ancora": window.FASE_KO ? "#ko-clear" : "#sim-clear"};</script>
<script src="../comum/palpites.js"></script>
<script src="../comum/liga.js"></script>  <!-- liga.js também busca a versão nova da página ao abrir -->
'''


if __name__ == "__main__":
    main()
