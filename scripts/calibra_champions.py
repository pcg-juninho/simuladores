#!/usr/bin/env python3
"""Calibração do modelo da Champions (14/12/2026): teste de volta (backtest) rodada a rodada.

Para cada jogo já disputado, refaz a previsão só com o que se sabia antes da rodada dele (resultados das rodadas
anteriores, pote, liga, motivação) e compara com o placar real. Mede o Brier (3 resultados; chutar 1/3 dá 0,667)
e o log-loss para uma grade de parâmetros e mostra os melhores. Confronto direto e mercado ficam de fora (não há
esses dados guardados para os jogos antigos).

    python3 scripts/calibra_champions.py [champions/dados.json]
"""
import itertools, json, os, sys
import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "champions"))
import simula as S  # noqa: E402


def p1x2_vec(lh, la, kmax=12):
    k = np.arange(kmax + 1); f = np.cumprod(np.r_[1, k[1:]]).astype(float)
    ph = np.exp(-lh)[:, None] * lh[:, None] ** k / f; pa = np.exp(-la)[:, None] * la[:, None] ** k / f
    J = ph[:, :, None] * pa[:, None, :]
    tri = np.tril(np.ones((kmax + 1, kmax + 1)), -1)
    return np.stack([(J * tri).sum((1, 2)), np.trace(J, axis1=1, axis2=2), (J * tri.T).sum((1, 2))], 1)


def backtest(d, prior=1.0, k_fase=6, mu_ref=1.45, a_obs=0.5, casa=1.12, mot=True, soft=2.5):
    cl = sorted(d["classificacao"]); n = len(cl); idx = {c: i for i, c in enumerate(cl)}
    r0 = np.array([S.POTE[d["pote"][c]] + S.LIGA.get(d["pais"][c], -0.12) for c in cl]) * prior
    res = sorted(d["resultados"], key=lambda x: x["rodada"])
    P = []; O = []
    for rd in sorted({x["rodada"] for x in res}):
        ant = [x for x in res if x["rodada"] < rd]
        st = {k: np.zeros(n) for k in ("P", "J", "GP", "GC")}
        for x in ant:
            h, a = idx[x["mandante"]], idx[x["visitante"]]
            st["J"][[h, a]] += 1; st["GP"][h] += x["gm"]; st["GC"][h] += x["gv"]; st["GP"][a] += x["gv"]; st["GC"][a] += x["gm"]
            st["P"][h] += 3 if x["gm"] > x["gv"] else 1 if x["gm"] == x["gv"] else 0
            st["P"][a] += 3 if x["gv"] > x["gm"] else 1 if x["gm"] == x["gv"] else 0
        mu_obs = st["GP"].sum() / max(st["J"].sum(), 1) if ant else mu_ref
        mu = a_obs * mu_obs + (1 - a_obs) * mu_ref
        J = st["J"]; w = J / (J + k_fase)
        ao = np.maximum(st["GP"] / np.maximum(J, 1) / mu, 0.25); do = np.maximum(st["GC"] / np.maximum(J, 1) / mu, 0.25)
        att = np.exp(r0 * (1 - w)) * ao ** w; dfn = np.exp(-r0 * (1 - w)) * do ** w
        if mot:
            _, niv, _, _ = S.disputa(st["P"], 8 - J)
            fa = np.where(niv == 2, S.MOT_ALTO[0], np.where(niv == 0, S.MOT_ELIM[0], 1.0))
            fd = np.where(niv == 2, S.MOT_ALTO[1], np.where(niv == 0, S.MOT_ELIM[1], 1.0))
            att, dfn = att * fa, dfn * fd
        js = [x for x in res if x["rodada"] == rd]
        h = np.array([idx[x["mandante"]] for x in js]); a = np.array([idx[x["visitante"]] for x in js])
        sv = lambda l: np.where(l > soft, soft + (l - soft) * 0.5, l)
        lh = sv(mu * casa * att[h] * dfn[a]); la = sv(mu / casa * att[a] * dfn[h])
        P.append(p1x2_vec(lh, la)); O.append(np.array([[x["gm"] > x["gv"], x["gm"] == x["gv"], x["gm"] < x["gv"]] for x in js], float))
    P = np.concatenate(P); O = np.concatenate(O); P = P / P.sum(1, keepdims=True)
    brier = float(((P - O) ** 2).sum(1).mean()); ll = float(-np.log((P * O).sum(1)).mean())
    return brier, ll


def main():
    d = json.load(open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAIZ, "champions", "dados.json"), encoding="utf-8"))
    atual = dict(prior=1.0, k_fase=S.K_FASE, mu_ref=S.MU_REF, a_obs=0.5, casa=S.CASA)
    b0, l0 = backtest(d, **atual)
    print(f"Modelo atual: Brier {b0:.4f}, log-loss {l0:.4f} ({len(d['resultados'])} jogos)")
    grade = dict(prior=[0.5, 1.0, 1.5, 2.0, 2.5], k_fase=[3, 6, 10, 16], mu_ref=[1.45, 1.6, 1.75],
                 a_obs=[0.5, 0.75, 1.0], casa=[1.06, 1.12, 1.18])
    out = []
    for vals in itertools.product(*grade.values()):
        p = dict(zip(grade, vals)); out.append((backtest(d, **p), p))
    out.sort(key=lambda z: z[0][1])
    for (b, l), p in out[:8]:
        print(f"Brier {b:.4f}  log-loss {l:.4f}  {p}")
    return out


if __name__ == "__main__":
    main()
