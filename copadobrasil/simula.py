#!/usr/bin/env python3
"""
Simulação da Copa do Brasil 2027 (v1, 01/01/2027)

USO:  python3 simula.py dados.json pasta_saida [sorteios=50000]     -> pasta_saida/index.html (e resumo.json)

FORMATO (Regulamento Específico da Competição, CBF, dez/2026): 128 clubes, 9 fases, 157 jogos.
  1ª a 4ª fase e final em jogo único; 5ª fase, oitavas, quartas e semifinais em ida e volta. Empate (no jogo único ou no
  saldo da ida e volta) vai direto para os pênaltis. Não há gol fora de casa como critério.
  1ª: 40 clubes | 2ª: 20 + 60 | 3ª: 40 + 8 especiais | 4ª: 24 | 5ª: 12 + os 20 da Série A | oitavas | quartas | semi | final.
SORTEIOS: cada fase é sorteada depois da anterior (inclusive a semifinal). Aqui, em cada um dos N torneios:
  1ª e 2ª: por proximidade, sem clubes do mesmo estado; 2ª também sem dois clubes da Série B.
  3ª: por proximidade, sem dois "especiais", que jogam em casa. 4ª: por proximidade.
  5ª: 16 melhores do ranking contra os outros 16. Oitavas, quartas e semifinal: livre. Mando sempre sorteado.
  A CBF usa listas de adversários possíveis por distância; aqui a chance cai com a distância (exp(-km/300)).
  Final: o estádio é escolhido pela CBF; o modelo trata como campo neutro.

FORÇA (em gols de vantagem por jogo, estimativa SEM teste de volta):
  0,95 x ln(pontos no Ranking Nacional de Clubes 2027 + 800). Como o ranking soma 5 anos, os pontos de quem está nas
  Séries A e B são puxados pela metade para a média da divisão (9.000 e 5.000), e os clubes da Série A somam
  0,08 x (pontos em 10 jogos de referência de 2026, do simulador do Brasileirão, menos 13).
  Gols: Poisson, 1,2 por time no equilíbrio; mando vale 0,35 gol. Pênaltis: 50%.
  Com cotação de mercado ("linhas"), o gol esperado do jogo é 50% modelo + 50% mercado.

dados.json: clubes [{clube, uf, fase de entrada, rnc, serie, lat, lon, base}], jogos [{fase, perna, data, inicio, mandante,
visitante, gm, gv, pen_m, pen_v}], linhas {"fase|perna|mandante|visitante": {p_mandante, p_empate, p_visitante}}.
Jogos reais já disputados entram com o placar real e confrontos já sorteados não são sorteados de novo.
"""
import hashlib, json, math, os, sys
from datetime import datetime, timedelta, timezone
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
K, PISO, MU, MANDO, KM = 0.95, 800, 1.2, 0.35, 300
DIV = {"A": 9000, "B": 5000}
SEED = 2027
FASES = [dict(n=1, nome="1ª fase", curto="1ª fase", datas="5, 6 e 7/01", times=40, pernas=1, quem="Os de menor pontuação no ranking"),
         dict(n=2, nome="2ª fase", curto="2ª fase", datas="27/01", times=80, pernas=1, quem="Entram 60 clubes, entre eles Botafogo e Internacional"),
         dict(n=3, nome="3ª fase", curto="3ª fase", datas="3/02", times=48, pernas=1, quem="Entram 8 clubes especiais, que jogam em casa"),
         dict(n=4, nome="4ª fase", curto="4ª fase", datas="10/02", times=24, pernas=1, quem="Só quem passou da 3ª"),
         dict(n=5, nome="5ª fase", curto="5ª fase", datas="24/02, 3/03, 17/03 e 21/04", times=32, pernas=2, quem="Entram os 20 clubes da Série A de 2027"),
         dict(n=6, nome="Oitavas de final", curto="Oitavas", datas="12/05, 2/06, 20/06 e 23/06", times=16, pernas=2, quem="Sorteio livre"),
         dict(n=7, nome="Quartas de final", curto="Quartas", datas="22 e 29/08", times=8, pernas=2, quem="Sorteio livre"),
         dict(n=8, nome="Semifinal", curto="Semi", datas="31/10 e 7/11", times=4, pernas=2, quem="Sorteio só depois das quartas"),
         dict(n=9, nome="Final", curto="Final", datas="5/12", times=2, pernas=1, quem="Estádio a definir pela CBF")]
PERNAS = {f["n"]: f["pernas"] for f in FASES}


def forca(c):
    p = c.get("rnc") or 0
    if c.get("serie") in DIV:
        p = 0.5 * p + 0.5 * DIV[c["serie"]]
    return K * math.log(p + PISO) + (0.08 * (c["base"] - 13) if c.get("base") else 0)


def lams(rh, ra, mando=MANDO):
    x = np.arcsinh((rh - ra + mando) / (2 * MU))
    return MU * np.exp(x), MU * np.exp(-x)


def dist(a, b):
    r = math.radians; dlat, dlon = r(b["lat"] - a["lat"]), r(b["lon"] - a["lon"])
    h = math.sin(dlat / 2) ** 2 + math.cos(r(a["lat"])) * math.cos(r(b["lat"])) * math.sin(dlon / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def p1x2(lh, la):
    k = np.arange(16); f = np.cumprod(np.r_[1, k[1:]]).astype(float)
    M = np.outer(np.exp(-lh) * lh ** k / f, np.exp(-la) * la ** k / f)
    return float(np.tril(M, -1).sum()), float(np.trace(M)), float(np.triu(M, 1).sum())


def poisson_do_mercado(ph, pe, pa):
    """Gols esperados que reproduzem as chances 1X2 do mercado (busca em grade)."""
    g = np.arange(0.2, 4.01, 0.05); melhor = min(((abs(a - ph) + abs(b - pe) + abs(c - pa), x, y) for x in g for y in g for a, b, c in [p1x2(x, y)]))
    return melhor[1], melhor[2]


def vencedor(js, pernas):
    """Quem passou, pelos jogos reais do confronto; None se ainda não acabou."""
    if len(js) < pernas or any(j.get("gm") is None for j in js):
        return None
    g = {}
    for j in js:
        g[j["mandante"]] = g.get(j["mandante"], 0) + j["gm"]; g[j["visitante"]] = g.get(j["visitante"], 0) + j["gv"]
    a, b = js[-1]["mandante"], js[-1]["visitante"]
    if g[a] != g[b]:
        return a if g[a] > g[b] else b
    u = js[-1]
    if u.get("pen_m") is None or u["pen_m"] == u.get("pen_v"):
        return u.get("vencedor")
    return a if u["pen_m"] > u["pen_v"] else b


def confrontos(d):
    """{fase: [{h, a (mandante e visitante da ida), jogos, venc}]} com o que já foi sorteado de verdade."""
    out = {}
    for j in sorted(d["jogos"], key=lambda j: (j["fase"], j.get("perna", 1), j.get("inicio") or j["data"][6:] + j["data"][3:5] + j["data"][:2])):
        L = out.setdefault(j["fase"], [])
        c = next((c for c in L if {c["h"], c["a"]} == {j["mandante"], j["visitante"]}), None)
        if c is None:
            c = dict(h=j["mandante"], a=j["visitante"], jogos=[]); L.append(c)
        c["jogos"].append(j)
    for f, L in out.items():
        for c in L:
            c["venc"] = vencedor(c["jogos"], PERNAS[f])
    return out


def sorteia(T, lw, prio, rng):
    """T: (N, m) clubes de cada torneio. lw: log do peso de cada par (-50 = proibido). Devolve (N, m/2, 2)."""
    N, m = T.shape; out = np.empty((N, m // 2, 2), T.dtype); falta = np.arange(N)
    for tent in range(40):
        t = T[falta]; n = len(falta); lin = np.arange(n)
        t = np.take_along_axis(t, np.argsort(-(prio[t] + rng.random((n, m))), 1), 1)          # quem tem menos opções sai primeiro
        livre = np.ones((n, m), bool); res = np.empty((n, m // 2, 2), T.dtype); ruim = np.zeros(n, bool)
        for k in range(m // 2):
            i = livre.argmax(1); a = t[lin, i]; livre[lin, i] = False
            w = lw[a[:, None], t]
            s = np.where(livre, w - np.log(-np.log(rng.random((n, m), np.float32).clip(1e-12, 1 - 1e-7))), -1e9)
            j = s.argmax(1); b = t[lin, j]; livre[lin, j] = False
            ruim |= lw[a, b] <= -50; res[:, k, 0], res[:, k, 1] = a, b
        ok = ~ruim if tent < 39 else np.ones(n, bool); out[falta[ok]] = res[ok]
        if tent == 39 and ruim.any(): print(f"AVISO: {ruim.sum()} sorteios com par proibido")
        falta = falta[~ok]
        if not len(falta): break
    return out


def simula(d, N):
    C = d["clubes"]; n = len(C); idx = {c["clube"]: i for i, c in enumerate(C)}; rng = np.random.default_rng(SEED)
    R = np.array([forca(c) for c in C]); ent = np.array([c["fase"] for c in C])
    D = np.array([[dist(a, b) for b in C] for a in C]); perto = -D / KM
    uf = np.array([c["uf"] for c in C]); mesmo = uf[:, None] == uf[None]
    B = np.array([c.get("serie") == "B" for c in C]); esp = ent == 3
    rnc = np.array([c.get("rnc") or 0 for c in C])
    LW = {1: np.where(mesmo, -50, perto), 2: np.where(mesmo | (B[:, None] & B[None]), -50, perto),
          3: np.where(esp[:, None] & esp[None], -50, perto), 4: perto}
    qtd = mesmo.sum(1)
    PR = {1: qtd, 2: qtd + 20 * B, 3: 20 * esp, 4: qtd * 0}
    reais = confrontos(d); linhas = d.get("linhas") or {}
    chega = np.zeros((11, n)); adv = np.zeros((10, n, n)); prox = []; viv = None; atual = None
    for F in FASES:
        f, P = F["n"], F["pernas"]; novos = np.flatnonzero(ent == f)
        T = np.tile(novos, (N, 1)) if viv is None else np.concatenate([viv, np.tile(novos, (N, 1))], 1)
        np.add.at(chega[f], T.ravel(), 1)
        fixos = reais.get(f, []) if atual is None else []                    # confrontos reais só valem com a fase anterior encerrada
        pares = np.empty((N, 0, 2), int)
        if fixos:
            fx = np.array([[idx[c["h"]], idx[c["a"]]] for c in fixos]); pares = np.tile(fx, (N, 1, 1))
            T = T[~np.isin(T, fx)].reshape(N, -1)
        if T.shape[1]:
            if f == 5:
                o = np.take_along_axis(T, np.argsort(-rnc[T], 1, kind="stable"), 1); m = T.shape[1] // 2
                x = np.stack([o[:, :m], rng.permuted(o[:, m:], axis=1)], 2)
            elif f >= 6:
                x = rng.permuted(T, axis=1).reshape(N, -1, 2)
            else:
                x = sorteia(T, LW[f], PR[f], rng)
            tr = rng.random(x.shape[:2]) < 0.5
            if f == 3: tr = np.where(esp[x[..., 0]], False, np.where(esp[x[..., 1]], True, tr))
            x = np.where(tr[..., None], x[..., ::-1], x); pares = np.concatenate([pares, x], 1)
        h, a = pares[..., 0], pares[..., 1]
        np.add.at(adv[f], (h.ravel(), a.ravel()), 1); np.add.at(adv[f], (a.ravel(), h.ravel()), 1)
        gh, ga = np.zeros(h.shape, int), np.zeros(h.shape, int)
        for p in range(P):
            m = 0 if f == 9 else MANDO if p == 0 else -MANDO
            l1, l2 = lams(R[h], R[a], m); g1, g2 = rng.poisson(l1), rng.poisson(l2)
            for k, c in enumerate(fixos):
                j = c["jogos"][p] if p < len(c["jogos"]) else None
                if not j: continue
                inv = j["mandante"] != c["h"]
                if j.get("gm") is not None:
                    g1[:, k], g2[:, k] = (j["gv"], j["gm"]) if inv else (j["gm"], j["gv"])
                    continue
                x, y = lams(R[idx[j["mandante"]]], R[idx[j["visitante"]]], 0 if f == 9 else MANDO)
                q = linhas.get(f"{f}|{p + 1}|{j['mandante']}|{j['visitante']}")
                if q:
                    mx, my = poisson_do_mercado(*(q[z] / 100 for z in ("p_mandante", "p_empate", "p_visitante"))); x, y = (x + mx) / 2, (y + my) / 2
                    s1, s2 = rng.poisson(x, N), rng.poisson(y, N); g1[:, k], g2[:, k] = (s2, s1) if inv else (s1, s2)
                pv = p1x2(float(x), float(y))
                prox.append(dict(j, rodada=f, p_mandante=round(pv[0] * 100, 1), p_empate=round(pv[1] * 100, 1), p_visitante=round(pv[2] * 100, 1), mercado=bool(q)))
            gh += g1; ga += g2
        passa = (gh > ga) | ((gh == ga) & (rng.random(gh.shape) < 0.5))
        for k, c in enumerate(fixos):
            if c["venc"]: passa[:, k] = c["venc"] == c["h"]
            c["p_h"] = round(float(passa[:, k].mean()) * 100, 1)
        viv = np.where(passa, h, a)
        if atual is None and not (len(fixos) == F["times"] // 2 and all(c["venc"] for c in fixos)):
            atual = f
    np.add.at(chega[10], viv.ravel(), 1)
    assert (chega.sum(1)[1:] == N * np.array([F["times"] for F in FASES] + [1])).all()
    tab = []
    for i, c in enumerate(C):
        r = dict(clube=c["clube"], **{f"f{f}": round(chega[f, i] / N * 100, 2) for f in range(2, 11)})
        nf = next((f for f in range(max(c["fase"], atual or 9), 10) if chega[f, i] and not any(c["clube"] in (x["h"], x["a"]) for x in reais.get(f, []) if f == atual)), None)
        if nf and nf < 9:
            v = adv[nf, i]; o = np.argsort(-v)[:5]
            r["adv"] = dict(fase=nf, l=[[int(k), round(v[k] / chega[nf, i] * 100, 1)] for k in o if v[k]])
        tab.append(r)
    return R, reais, prox, tab, atual


def main():
    d = json.load(open(sys.argv[1], encoding="utf-8")); saida = sys.argv[2]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 50000
    R, reais, prox, tab, atual = simula(d, N)
    C = [dict(c=c["clube"], uf=c["uf"], f=c["fase"], rnc=c.get("rnc"), b=int(c.get("serie") == "B"), la=c["lat"], lo=c["lon"], r=round(float(x), 4)) for c, x in zip(d["clubes"], R)]
    fin = reais.get(9, []); camp = fin[0]["venc"] if fin else None
    gerado = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M")
    D = dict(meta=dict(gerado=gerado, data_base=d["data_base"], nota=d.get("nota_base", ""), fonte=d.get("fonte", ""), N=N, fase=atual, campeao=camp,
                       rotulo_fase=FASES[(atual or 9) - 1]["nome"], mu=MU, mando=MANDO, km=KM),
             fases=FASES, clubes=C, tabela=tab, jogos=prox,
             reais={str(f): [{k: c.get(k) for k in ("h", "a", "venc", "p_h")} | dict(jogos=[[j["mandante"], j.get("gm"), j.get("gv"), j.get("pen_m"), j.get("pen_v"), j["data"], j.get("inicio", ""), 1 if j.get("provisorio") else 0] for j in c["jogos"]]) for c in L] for f, L in reais.items()})
    h = open(os.path.join(AQUI, "modelo.html"), encoding="utf-8").read()
    h = h.replace("__NSIM__", f"{N:,}".replace(",", ".")).replace("__DATA__", json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    for pasta, nomes in ((os.path.join(AQUI, "..", "comum"), ("liga.css", "liga.js", "app.css", "app.js", "palpites.js")), (AQUI, ("copa.js", "copa.css"))):
        for nome in nomes:                                   # ?v=<hash>: o navegador não usa a versão antiga
            v = hashlib.md5(open(os.path.join(pasta, nome), "rb").read()).hexdigest()[:8]
            h = h.replace(f'{nome}"', f'{nome}?v={v}"')
    os.makedirs(saida, exist_ok=True); open(os.path.join(saida, "index.html"), "w", encoding="utf-8").write(h)
    top = sorted(tab, key=lambda r: -r["f10"])[:12]
    print(f"{N} torneios; fase atual: {atual}"); print(", ".join(f"{r['clube']} {r['f10']}%" for r in top))


if __name__ == "__main__":
    main()
