"""Mata-mata da Champions com o chaveamento do regulamento (v8, 14/12/2026).

Regulamento da UEFA Champions League (art. 19 e Anexo B; mesmo formato desde 2025/26, mantido em 2026/27):
- Playoff: 9º a 16º são cabeças de chave e jogam a volta em casa. Pares fixos de posições, com sorteio dentro do par:
  9º/10º x 23º/24º, 11º/12º x 21º/22º, 13º/14º x 19º/20º, 15º/16º x 17º/18º.
- Oitavas: os vencedores de cada grupo de playoff enfrentam um par de cabeças (sorteio de qual pega qual):
  9/10-23/24 -> 7º/8º; 11/12-21/22 -> 5º/6º; 13/14-19/20 -> 3º/4º; 15/16-17/18 -> 1º/2º. Top 8 joga a volta em casa.
- Chave fixa até a final: 1º e 2º ficam em lados opostos; 3º/4º, 5º/6º e 7º/8º são sorteados um para cada lado.
  Em cada lado: quartas (lado do 1º ou 2º) x (lado do 7º/8º) e (lado do 3º/4º) x (lado do 5º/6º); semifinal entre
  esses dois confrontos.
- Mando da volta: quem tem a melhor "posição de chave". Quem elimina um cabeça herda a posição dele (a posição não
  é recalculada a cada fase). Por isso: oitavas, top 8 em casa; quartas, a posição 1 a 4; semifinal, 1 ou 2.
  Final em jogo único, campo neutro.

Resultados reais (dados.json -> "mata_mata") entram por cima do sorteio: confrontos já sorteados ficam fixos,
jogos já disputados entram com o placar real e confrontos encerrados com o classificado real.
"""
import numpy as np

FASES = ["playoff", "oitavas", "quartas", "semi", "final"]
NOME_FASE = {"playoff": "Playoff", "oitavas": "Oitavas", "quartas": "Quartas", "semi": "Semifinal", "final": "Final"}
# (posições cabeças, posições não cabeças, par de cabeças das oitavas) — grupo g = 0..3
GRUPOS = [((9, 10), (24, 23), (7, 8)), ((11, 12), (22, 21), (5, 6)), ((13, 14), (20, 19), (3, 4)),
          ((15, 16), (18, 17), (1, 2))]


def configuracoes():
    """As 8 chaves possíveis. Cada uma: quartas QF1..QF4 como pares de posições de chave; SF1 = QF1 x QF2, SF2 = QF3 x QF4."""
    cfgs = []
    for b34 in (0, 1):
        for b56 in (0, 1):
            for b78 in (0, 1):
                a34, o34 = (3, 4) if b34 == 0 else (4, 3)
                a56, o56 = (5, 6) if b56 == 0 else (6, 5)
                a78, o78 = (7, 8) if b78 == 0 else (8, 7)
                cfgs.append([(1, a78), (a34, a56), (2, o78), (o34, o56)])
    return cfgs


CFGS = configuracoes()


def _assinatura(qf):
    q = [frozenset(p) for p in qf]
    return frozenset([frozenset([q[0], q[1]]), frozenset([q[2], q[3]])])


def le_reais(mm, idx):
    """Normaliza dados.json["mata_mata"] -> {fase: [dict(a, b, jogos=[(mand, vis, gm, gv)], vencedor)]}, chave."""
    reais = {f: [] for f in FASES}
    for c in (mm or {}).get("confrontos", []):
        if c.get("fase") not in reais or c.get("a") not in idx or c.get("b") not in idx:
            continue
        js = [(idx[j["mandante"]], idx[j["visitante"]], int(j["gm"]), int(j["gv"]))
              for j in c.get("jogos", []) if j.get("gm") is not None and j["mandante"] in idx and j["visitante"] in idx]
        reais[c["fase"]].append(dict(a=idx[c["a"]], b=idx[c["b"]], jogos=js,
                                     vencedor=idx.get(c.get("vencedor")) if c.get("vencedor") else None))
    chave = [idx[t] for t in (mm or {}).get("chave", []) if t in idx]
    return reais, (chave if len(chave) == 8 else None)


def simula(order, jogo, rng, reais, chave=None):
    """order: (N, n) time na posição k (0 = 1º). jogo(h, a, neutro, fator) -> (gols h, gols a) em arrays (N,).
    Devolve (contagens por fase {fase: (n,)}, chance de avançar de cada confronto real {(a, b): p_a}, chaves válidas)."""
    N, n = order.shape
    R = np.arange(N)
    rank = np.empty_like(order); rank[R[:, None], order] = np.arange(1, n + 1)[None, :]
    P = lambda k: order[:, k - 1]
    p_real = {}

    def ida_volta(hi, lo, fase):
        """hi = melhor posição de chave (volta em casa)."""
        g1l, g1h = jogo(lo, hi)
        g2h, g2l = jogo(hi, lo)
        eh, el = jogo(hi, lo, fator=1 / 3)
        pen = rng.random(N) < 0.5
        fixo = np.full(N, -1)
        for r in reais[fase]:
            m = ((hi == r["a"]) & (lo == r["b"])) | ((hi == r["b"]) & (lo == r["a"]))
            if not m.any():
                continue
            for H, A, gh, ga in r["jogos"]:
                m1 = m & (lo == H) & (hi == A); m2 = m & (hi == H) & (lo == A)
                g1l[m1], g1h[m1] = gh, ga
                g2h[m2], g2l[m2] = gh, ga
                eh[m2], el[m2] = 0, 0            # placar final da volta já inclui a prorrogação
            if r["vencedor"] is not None:
                fixo[m] = r["vencedor"]
        d = g1h + g2h - g1l - g2l
        d2 = d + np.where(d == 0, eh - el, 0)
        w = np.where((d2 > 0) | ((d2 == 0) & pen), hi, lo)
        w = np.where(fixo >= 0, fixo, w)
        for r in reais[fase]:
            m = ((hi == r["a"]) & (lo == r["b"])) | ((hi == r["b"]) & (lo == r["a"]))
            if m.any():
                p_real[(r["a"], r["b"])] = float((w[m] == r["a"]).mean())
        return w

    def unico(x, y):
        gx, gy = jogo(x, y, neutro=True)
        ex, ey = jogo(x, y, neutro=True, fator=1 / 3)
        pen = rng.random(N) < 0.5; fixo = np.full(N, -1)
        for r in reais["final"]:
            m = ((x == r["a"]) & (y == r["b"])) | ((x == r["b"]) & (y == r["a"]))
            if not m.any():
                continue
            for H, A, gh, ga in r["jogos"]:
                mx = m & (x == H); my = m & (y == H)
                gx[mx], gy[mx] = gh, ga; gx[my], gy[my] = ga, gh
                ex[m], ey[m] = 0, 0
            if r["vencedor"] is not None:
                fixo[m] = r["vencedor"]
        d = gx - gy; d2 = d + np.where(d == 0, ex - ey, 0)
        w = np.where((d2 > 0) | ((d2 == 0) & pen), x, y)
        w = np.where(fixo >= 0, fixo, w)
        for r in reais["final"]:
            m = ((x == r["a"]) & (y == r["b"])) | ((x == r["b"]) & (y == r["a"]))
            if m.any():
                p_real[(r["a"], r["b"])] = float((w[m] == r["a"]).mean())
        return w

    def melhor_rank(a, b):
        """(time da melhor posição, outro) — só para confrontos reais fora do padrão."""
        ra, rb = rank[R, a], rank[R, b]
        return np.where(ra < rb, a, b), np.where(ra < rb, b, a)

    # ---- playoff
    po_real = {}
    for r in reais["playoff"]:
        hi, lo = (r["a"], r["b"]) if rank[0, r["a"]] < rank[0, r["b"]] else (r["b"], r["a"])
        po_real[int(rank[0, hi])] = lo
    W = {}                                   # W[(g, i)] = vencedor do playoff do cabeça (9 + 2g + i)
    for g, (cab, nao, _) in enumerate(GRUPOS):
        flip = rng.random(N) < 0.5
        ops = [np.where(flip, P(nao[1]), P(nao[0])), np.where(flip, P(nao[0]), P(nao[1]))]
        for i in range(2):
            hi = P(cab[i]); lo = ops[i]
            if po_real and cab[i] in po_real:
                lo = np.full(N, po_real[cab[i]])
            W[(g, i)] = ida_volta(hi, lo, "playoff")

    # ---- oitavas: qual vencedor de playoff pega qual cabeça do par
    r16_real = {}
    for r in reais["oitavas"]:
        hi, lo = (r["a"], r["b"]) if rank[0, r["a"]] < rank[0, r["b"]] else (r["b"], r["a"])
        r16_real[int(rank[0, hi])] = lo
    R16 = np.zeros((N, 9), int)              # vencedor das oitavas por posição de chave 1..8
    LIN = {}                                 # linhagem: time real -> posição de chave (para conferir a chave)
    for g, (cab, _, par) in enumerate(GRUPOS):
        flip = rng.random(N) < 0.5
        if r16_real:
            for i in range(2):
                s = par[i]
                if s in r16_real:
                    adv = r16_real[s]
                    em0 = np.any(W[(g, 0)] == adv)   # adversário veio do playoff do cabeça (9 + 2g)?
                    flip = np.full(N, (i == 0) != bool(em0))
                    break
        for i in range(2):
            s = par[i]
            adv = np.where(flip, W[(g, 1 - i)], W[(g, i)])
            R16[:, s] = ida_volta(P(s), adv, "oitavas")
    for r in reais["oitavas"]:
        s = int(min(rank[0, r["a"]], rank[0, r["b"]]))
        LIN[r["a"]] = s; LIN[r["b"]] = s
    for s in range(1, 9):
        if order.shape[0] and np.all(order[:, s - 1] == order[0, s - 1]):
            LIN.setdefault(int(order[0, s - 1]), s)

    # ---- chaves compatíveis com o que já se sabe
    validas = list(range(len(CFGS)))
    if chave is not None and all(t in LIN for t in chave):
        sl = [LIN[t] for t in chave]
        alvo = _assinatura([(sl[0], sl[1]), (sl[2], sl[3]), (sl[4], sl[5]), (sl[6], sl[7])])
        validas = [i for i in validas if _assinatura(CFGS[i]) == alvo] or validas
    for r in reais["quartas"]:
        if r["a"] in LIN and r["b"] in LIN:
            par = frozenset([LIN[r["a"]], LIN[r["b"]]])
            validas = [i for i in validas if par in [frozenset(p) for p in CFGS[i]]] or validas
    for r in reais["semi"]:
        if r["a"] in LIN and r["b"] in LIN:
            la, lb = LIN[r["a"]], LIN[r["b"]]
            def ok(i):
                q = CFGS[i]
                return any((la in q[x] and lb in q[y]) or (lb in q[x] and la in q[y]) for x, y in ((0, 1), (2, 3)))
            validas = [i for i in validas if ok(i)] or validas
    ci = np.array(validas)[rng.integers(0, len(validas), N)]
    C = np.array(CFGS)                        # (8, 4, 2)

    QF = []
    for k in range(4):
        sa, sb = C[ci, k, 0], C[ci, k, 1]     # sa = melhor posição (1, 2, 3/4)
        QF.append((ida_volta(R16[R, sa], R16[R, sb], "quartas"), np.minimum(sa, sb)))
    SF = []
    for x, y in ((0, 1), (2, 3)):
        (wx, sx), (wy, sy) = QF[x], QF[y]
        hi = np.where(sx < sy, wx, wy); lo = np.where(sx < sy, wy, wx)
        SF.append(ida_volta(hi, lo, "semi"))
    camp = unico(SF[0], SF[1])

    def conta(arrs):
        m = np.zeros(n)
        for a in arrs:
            m += np.bincount(a, minlength=n)
        return m / N
    ko = dict(oitavas=conta([P(k) for k in range(1, 9)] + list(W.values())),
              quartas=conta([R16[:, s] for s in range(1, 9)]), semi=conta([w for w, _ in QF]),
              final=conta(SF), campeao=conta([camp]))
    return ko, p_real, validas
