#!/usr/bin/env python3
"""
Simulação da temporada regular da NFL 2026 e dos playoffs (seeds)  — PADRÃO DOS SIMULADORES v6 (23/11/2026)

USO:  python3 simula.py dados.json pasta_saida [sorteios=50000]

dados.json:
  data_base, semana_base, nota_base, fonte,
  times: {time: {div: "AFC East", W, L, T, PF, PA, div_rec: [W,L,T], conf_rec: [W,L,T], strk: "W3"}}
  jogos_restantes: [{semana, data, inicio (opcional, 'AAAA-MM-DDTHH:MM' de Brasília), visitante, mandante}]
  linhas_mercado: {fonte, data, jogos: [{semana, visitante, mandante, spread_mandante, fonte}]}   (opcional)
  historico_previsoes: [{semana, visitante, mandante, p_mandante, gravado_em, resultado}]           (opcional)
    resultado: 1 = mandante venceu, 0 = visitante venceu, 0.5 = empate, null = ainda não disputado.
O script confere W+L+T + jogos restantes = 17 para todos e grava em pasta_saida/dados_atualizado.json o dados.json
com as previsões da próxima semana acrescentadas ao historico_previsoes (sem sobrescrever as já gravadas).

MODELO (v6)
- Força de cada time em pontos acima da média: 70% saldo de pontos por jogo (puxado para zero conforme o número
  de jogos, J/(J+3)) + 30% aproveitamento ((% de vitórias − 0,5) × 14). Sem ajuste por sequência (removido na v6).
  Atualizada a cada semana dentro de cada temporada sorteada.
- Margem do modelo = (força do mandante − força do visitante) × fator de rivalidade + 1,5 de mando.
  Rivalidade: jogo de divisão × 0,85; rivalidade histórica (lista RIVAIS) × 0,75.
- Motivação, recalculada antes de cada semana: eliminado da briga por playoff ou com seed 1 garantido −1 ponto;
  ainda brigando por vaga +0,5.
- Mercado: jogos com linha de aposta publicada usam margem = (1 − peso) × modelo + peso × (−spread do mandante).
  Peso automático (v7, 14/12/2026): o que daria o menor Brier nas previsões já avaliadas (modelo sozinho x linha),
  puxado para 50% conforme o número de jogos (n/(n+40)) e limitado a 25%-85%.
- Quarterback (v7, 14/12/2026): "qb" no dados.json (preenchido pelo atualiza_nfl.py a partir do relatório de lesões da
  ESPN): se o QB titular (líder de jardas passadas do time) está fora, o time perde 4 pontos de força (dúvida: 3);
  "ate_fim" vale para todos os jogos restantes, senão só para o jogo daquela semana. O efeito cai aos poucos com as
  semanas (mín. 30%), porque o saldo de pontos passa a refletir o reserva.
- Resultado ~ Normal(margem, desvio 13,5). 50.000 temporadas completas.
- Classificação final projetada = MÉDIA das temporadas sorteadas, exibida em números cheios (17/12/2026: arredondamento
  com soma fechada, vitórias da liga = derrotas da liga); seeds montados pela ordem das
  vitórias médias (campeão de divisão = maior média na divisão; desempate pela chance de playoff).
  Probabilidade de cada jogo = fração das temporadas em que cada time venceu; o mais provável é só informação do jogo.
- Seeds dentro de cada temporada sorteada: desempate OFICIAL da NFL desde 11/12/2026 (confronto direto, divisão, jogos
  comuns, conferência, força das vitórias, força da tabela, saldo, sorteio). Prorrogação: placar igual vira empate 1 vez em 10.
- Modo playoffs (v7): quando a temporada regular acaba (sem jogos restantes), os seeds reais saem da classificação
  final com o desempate oficial e só a chave é simulada; jogos de playoff já disputados ("playoffs" no dados.json)
  entram com o resultado real e os marcados usam linha de aposta e QB como os da temporada regular.
- Playoffs: nas mesmas temporadas, wild card (2x7, 3x6, 4x5, seed 1 folga), divisional (seed 1 x pior vivo),
  final de conferência (melhor seed em casa) e Super Bowl em campo neutro, com a força do fim da fase regular.
- Calibração: Brier médio das previsões gravadas antes dos jogos, comparadas com o resultado.
"""
import json, sys, os, csv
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

HFA = 1.5; SD = 13.5; RIV = 0.85; RIV_HIST = 0.75; SEED = 2026
PESO_PADRAO = 0.5; QB_FORA = 4.0; VERSAO = "v7 (14/12/2026)"
RODADA_PO = {19: "Wild card", 20: "Divisional", 21: "Final de conferência", 22: "Super Bowl"}
STATUS_PT = {"Out": "fora", "Doubtful": "dúvida", "Injured Reserve": "lista de lesionados", "Suspension": "suspenso",
             "Physically Unable to Perform": "lista de lesionados"}


def Phi(z):
    from math import erf, sqrt
    return 0.5 * (1 + erf(z / sqrt(2)))


def peso_do_mercado(hist):
    """Peso da linha (v7): menor Brier entre modelo sozinho e linha nas previsões avaliadas, puxado para 50%."""
    av = [h for h in hist if h.get("resultado") is not None and h.get("spread") is not None and h.get("margem") is not None]
    if not av:
        return PESO_PADRAO, dict(n=0)
    mod = np.array([h["margem_modelo"] if h.get("margem_modelo") is not None else 2 * h["margem"] + h["spread"] for h in av])
    mk = -np.array([h["spread"] for h in av], float); y = np.array([h["resultado"] for h in av], float)
    ws = np.round(np.arange(0, 1.0001, 0.05), 2)
    from math import erf
    phi = np.vectorize(lambda z: 0.5 * (1 + erf(z / 2 ** 0.5)))
    b = [float(((phi(((1 - w) * mod + w * mk) / SD) - y) ** 2).mean()) for w in ws]
    wo = float(ws[int(np.argmin(b))]); n = len(av)
    w = float(np.clip(PESO_PADRAO + (wo - PESO_PADRAO) * n / (n + 40), 0.25, 0.85))
    return round(w, 2), dict(n=n, brier_modelo=round(b[0], 3), brier_mercado=round(b[-1], 3), brier_mistura=round(min(b), 3),
                             peso_otimo=wo)


def ajuste_qb(d, hoje):
    """{time: (pontos a menos, semana em que vale ou None = até o fim, texto)}"""
    from datetime import date
    out = {}
    for t, q in (d.get("qb") or {}).items():
        st = q.get("status", "")
        f = 0.75 if st.lower().startswith("doubtful") else 1.0
        try:
            dias = (hoje - date.fromisoformat(q["desde"])).days
        except Exception:
            dias = 0
        dec = max(0.3, 1 - max(dias, 0) / 7 / 8)
        out[t] = (round(QB_FORA * f * dec, 2), None if q.get("ate_fim") else q.get("semana"),
                  f'QB titular {q.get("jogador", "?")} {STATUS_PT.get(st, st.lower())}')
    return out
# Rivalidades históricas de divisão: jogo ainda mais equilibrado (diferença de força × 0,75 em vez de × 0,85)
RIVAIS = {frozenset(p): nome for p, nome in [
    (("Green Bay Packers", "Chicago Bears"), "Packers x Bears, a mais antiga da liga"),
    (("Green Bay Packers", "Minnesota Vikings"), "Packers x Vikings"),
    (("Dallas Cowboys", "Philadelphia Eagles"), "Cowboys x Eagles"),
    (("Dallas Cowboys", "Washington Commanders"), "Cowboys x Washington"),
    (("Dallas Cowboys", "New York Giants"), "Cowboys x Giants"),
    (("New York Giants", "Philadelphia Eagles"), "Giants x Eagles"),
    (("Pittsburgh Steelers", "Baltimore Ravens"), "Steelers x Ravens"),
    (("Pittsburgh Steelers", "Cleveland Browns"), "Steelers x Browns, the Turnpike Rivalry"),
    (("Cincinnati Bengals", "Cleveland Browns"), "Battle of Ohio"),
    (("Kansas City Chiefs", "Las Vegas Raiders"), "Chiefs x Raiders"),
    (("Denver Broncos", "Las Vegas Raiders"), "Broncos x Raiders"),
    (("Kansas City Chiefs", "Denver Broncos"), "Chiefs x Broncos"),
    (("New England Patriots", "New York Jets"), "Patriots x Jets, Border War"),
    (("Buffalo Bills", "Miami Dolphins"), "Bills x Dolphins"),
    (("Atlanta Falcons", "New Orleans Saints"), "Falcons x Saints"),
    (("San Francisco 49ers", "Seattle Seahawks"), "49ers x Seahawks"),
    (("San Francisco 49ers", "Los Angeles Rams"), "49ers x Rams"),
    (("Houston Texans", "Tennessee Titans"), "Texans x Titans"),
]}


# ---- Desempate oficial da NFL (11/12/2026) ------------------------------------------------------------------
# Regras da liga, nesta ordem (passos 7 a 10 do regulamento — pontuação por ranking e touchdowns — ficam de fora):
#   Divisão: confronto direto, campanha na divisão, jogos comuns, campanha na conferência, força das vitórias,
#            força da tabela, saldo de pontos, sorteio.
#   Wild card / ordem dos seeds: só o melhor de cada divisão segue no empate; confronto direto (2 times: se jogaram;
#            3+: só se um venceu todos ou perdeu para todos), campanha na conferência, jogos comuns (mínimo 4),
#            força das vitórias, força da tabela, saldo de pontos, sorteio.
#   Quando um time é separado do grupo, os que sobram recomeçam do primeiro passo.
class Ctx:
    """Uma temporada: vitórias em meias unidades (vitória = 2, empate = 1) e jogos contra cada adversário."""
    __slots__ = ("w2", "g", "dw2", "dg", "cw2", "cg", "pd", "hw", "hg", "div", "conf", "rnd")

    def __init__(self, w2, g, dw2, dg, cw2, cg, pd, hw, hg, div, conf, rnd):
        self.w2, self.g, self.dw2, self.dg, self.cw2, self.cg, self.pd = w2, g, dw2, dg, cw2, cg, pd
        self.hw, self.hg, self.div, self.conf, self.rnd = hw, hg, div, conf, rnd


def _pct(w2, g):
    return w2 / (2 * g) if g else 0.5


def _passos(c, grupo, tipo):
    n = len(grupo)
    def h2h(t):
        if tipo == "div" or n == 2:
            w = sum(c.hw[t][o] for o in grupo if o != t); g = sum(c.hg[t][o] for o in grupo if o != t)
            if tipo == "wc" and n == 2 and g == 0: return 0.0
            return _pct(w, g)
        # 3+ no wild card: só vale se um venceu todos os outros ou perdeu para todos
        outros = [o for o in grupo if o != t]
        if all(c.hg[t][o] > 0 for o in outros):
            if all(c.hw[t][o] == 2 * c.hg[t][o] for o in outros): return 1.0
            if all(c.hw[t][o] == 0 for o in outros): return -1.0
        return 0.0
    def comuns(t):
        ops = None
        for x in grupo:
            s = {o for o in range(len(c.w2)) if c.hg[x][o] > 0 and o not in grupo}
            ops = s if ops is None else ops & s
        g = sum(c.hg[t][o] for o in ops)
        if tipo == "wc" and min(sum(c.hg[x][o] for o in ops) for x in grupo) < 4: return 0.0
        return _pct(sum(c.hw[t][o] for o in ops), g)
    def sov(t):
        w = sum(c.hw[t][o] * c.w2[o] for o in range(len(c.w2))); g = sum(c.hw[t][o] * c.g[o] for o in range(len(c.w2)))
        return w / (2 * g) if g else 0.0
    def sos(t):
        w = sum(c.hg[t][o] * c.w2[o] for o in range(len(c.w2))); g = sum(c.hg[t][o] * c.g[o] for o in range(len(c.w2)))
        return w / (2 * g) if g else 0.0
    div = lambda t: _pct(c.dw2[t], c.dg[t]); cf = lambda t: _pct(c.cw2[t], c.cg[t])
    if tipo == "div": return [h2h, div, comuns, cf, sov, sos, lambda t: c.pd[t], lambda t: c.rnd[t]]
    return [h2h, cf, comuns, sov, sos, lambda t: c.pd[t], lambda t: c.rnd[t]]


def _quebra(c, grupo, tipo):
    """Devolve o vencedor do empate dentro de 'grupo' (todos com o mesmo aproveitamento)."""
    while len(grupo) > 1:
        if tipo == "wc" and len({c.div[t] for t in grupo}) < len(grupo):
            # só o melhor de cada divisão segue
            por = {}
            for t in grupo: por.setdefault(c.div[t], []).append(t)
            novo = [_ordem(c, ts, "div")[0] if len(ts) > 1 else ts[0] for ts in por.values()]
            if len(novo) == 1: return novo[0]
            if len(novo) < len(grupo): grupo = novo; continue
        tp = "div" if len({c.div[t] for t in grupo}) == 1 else tipo
        mudou = False
        for f in _passos(c, grupo, tp):
            v = {t: f(t) for t in grupo}; mx = max(v.values())
            novo = [t for t in grupo if v[t] >= mx - 1e-12]
            if len(novo) < len(grupo):
                grupo = novo; mudou = True; break
        if not mudou: return grupo[0]
    return grupo[0]


def _ordem(c, ts, tipo):
    """Ordena os times 'ts' do melhor para o pior pelo aproveitamento e, nos empates, pelas regras oficiais."""
    rest = list(ts); out = []
    while rest:
        mx = max(_pct(c.w2[t], c.g[t]) for t in rest)
        grupo = [t for t in rest if _pct(c.w2[t], c.g[t]) >= mx - 1e-12]
        b = grupo[0] if len(grupo) == 1 else _quebra(c, grupo, tipo)
        out.append(b); rest.remove(b)
    return out


def seeds_oficiais(c, divs_de_conf):
    """divs_de_conf: {conf: [[times da divisão], ...]}. Devolve {time: seed} (0 = fora) e o conjunto de campeões."""
    seed = {}; camp = set()
    for cf, ds in divs_de_conf.items():
        chs = [_ordem(c, d, "div")[0] for d in ds]
        camp.update(chs)
        resto = [t for d in ds for t in d if t not in chs]
        ordem = _ordem(c, chs, "wc") + _ordem(c, resto, "wc")[:3]
        for k, t in enumerate(ordem): seed[t] = k + 1
    return seed, camp


def main():
    dp, out = sys.argv[1], sys.argv[2]
    N = int(sys.argv[3]) if len(sys.argv) > 3 else 50000
    os.makedirs(out, exist_ok=True)
    d = json.load(open(dp, encoding="utf-8"))
    T = d["times"]; times = sorted(T); n = len(times); idx = {t: i for i, t in enumerate(times)}
    jr = sorted(d["jogos_restantes"], key=lambda g: g["semana"])
    from collections import Counter
    c = Counter([g["visitante"] for g in jr] + [g["mandante"] for g in jr])
    bad = {t: T[t]["W"] + T[t]["L"] + T[t]["T"] + c[t] for t in times if T[t]["W"] + T[t]["L"] + T[t]["T"] + c[t] != 17}
    if bad: sys.exit(f"ERRO: jogos != 17: {bad}")
    fim_regular = not jr                     # v7: temporada regular encerrada -> modo playoffs
    hoje_ = datetime.now(timezone(timedelta(hours=-3))).date()
    PESO, info_peso = peso_do_mercado(d.get("historico_previsoes", []))
    QB = {t: v for t, v in ajuste_qb(d, hoje_).items() if t in T}
    div = [T[t]["div"] for t in times]; conf = [x.split()[0] for x in div]
    divs = sorted(set(div)); confs = ["AFC", "NFC"]
    div_i = np.array([divs.index(x) for x in div]); conf_i = np.array([confs.index(x) for x in conf])
    semanas = sorted({g["semana"] for g in jr})
    g = lambda k: np.array([T[t][k] for t in times], float)
    base = dict(W=g("W") + 0.5 * g("T"), G=g("W") + g("L") + g("T"), PD=g("PF") - g("PA"),
                DW=np.array([T[t]["div_rec"][0] + .5 * T[t]["div_rec"][2] for t in times], float),
                DG=np.array([sum(T[t]["div_rec"]) for t in times], float),
                CW=np.array([T[t]["conf_rec"][0] + .5 * T[t]["conf_rec"][2] for t in times], float),
                CG=np.array([sum(T[t]["conf_rec"]) for t in times], float))
    jogos_idx = [(idx[x["mandante"]], idx[x["visitante"]]) for x in jr]
    eh_div = [div[h] == div[a] for h, a in jogos_idx]
    rival = [RIVAIS.get(frozenset((x["mandante"], x["visitante"])), "") for x in jr]
    comp = [RIV_HIST if rival[i] else (RIV if eh_div[i] else 1) for i in range(len(jr))]; eh_conf = [conf[h] == conf[a] for h, a in jogos_idx]
    LM = d.get("linhas_mercado") or {}
    linha = {(x["visitante"], x["mandante"]): x for x in LM.get("jogos", [])}
    spread = [linha.get((x["visitante"], x["mandante"]), {}).get("spread_mandante") for x in jr]
    def qb_pen(t, semana):
        q = QB.get(t)
        return q[0] if q and (q[1] is None or q[1] == semana) else 0.0
    qbh = [qb_pen(x["mandante"], x["semana"]) for x in jr]; qba = [qb_pen(x["visitante"], x["semana"]) for x in jr]
    qb_txt = [[QB[t][2] + f" ({t})" for t in (x["visitante"], x["mandante"]) if qb_pen(t, x["semana"])] for x in jr]
    def margem(gi, rh, ra):
        mu = ((rh - qbh[gi]) - (ra - qba[gi])) * comp[gi] + HFA
        return mu if spread[gi] is None else (1 - PESO) * mu + PESO * (-spread[gi])
    # confrontos já disputados (nfl/resultados.json), para o desempate oficial; jogos ainda em jogos_restantes ficam de fora
    falta = {(x["semana"], x["visitante"], x["mandante"]) for x in jr}
    HW0 = [[0] * n for _ in range(n)]; HG0 = [[0] * n for _ in range(n)]
    arq_res = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultados.json")
    res_lidos = json.load(open(arq_res, encoding="utf-8")) if os.path.exists(arq_res) else []
    for x in res_lidos:
        if (x["semana"], x["visitante"], x["mandante"]) in falta or x["mandante"] not in idx or x["visitante"] not in idx: continue
        h_, a_ = idx[x["mandante"]], idx[x["visitante"]]
        wh = 2 if x["pm"] > x["pv"] else 1 if x["pm"] == x["pv"] else 0
        HW0[h_][a_] += wh; HW0[a_][h_] += 2 - wh; HG0[h_][a_] += 1; HG0[a_][h_] += 1
    DIVS_CONF = {cf: [[i for i in range(n) if div[i] == dv] for dv in divs if dv.startswith(cf)] for cf in confs}

    def seeds_temporada(Wt, Gt, DWt, DGt, CWt, CGt, PDt, jogos_r, rnd):
        """Seeds com o desempate oficial para UMA temporada; jogos_r = [(mandante, visitante, 2/1/0 do mandante)]."""
        hw = [r_[:] for r_ in HW0]; hg = [r_[:] for r_ in HG0]
        for h_, a_, wh in jogos_r:
            hw[h_][a_] += wh; hw[a_][h_] += 2 - wh; hg[h_][a_] += 1; hg[a_][h_] += 1
        c = Ctx([round(2 * x) for x in Wt], [int(x) for x in Gt], [round(2 * x) for x in DWt], [int(x) for x in DGt],
                [round(2 * x) for x in CWt], [int(x) for x in CGt], list(PDt), hw, hg, div, conf, list(rnd))
        sd_, camp_ = seeds_oficiais(c, DIVS_CONF)
        return [sd_.get(t, 0) for t in range(n)], [t in camp_ for t in range(n)]

    rem = {w: np.array([sum(1 for x in jr if x["semana"] >= w and t in (x["mandante"], x["visitante"])) for t in times], float)
           for w in semanas}

    def forca(S):
        G = np.maximum(S["G"], 1); wp = S["W"] / G
        r = 0.7 * (S["PD"] / G) * (G / (G + 3)) + 0.3 * (wp - 0.5) * 14
        return r

    def motiv(S, w):
        """+0,5 na briga por vaga, −1 eliminado ou já seed 1 garantido (por conferência, contando vitórias)."""
        W = S["W"]; mx = W + rem[w]; adj = np.zeros_like(W)
        for ci in range(2):
            m = conf_i == ci
            Wc, Mc = W[..., m], mx[..., m]
            acima = (Wc[..., None, :] > Mc[..., :, None]).sum(-1)              # já fora de alcance
            alcanca = (Mc[..., None, :] >= Wc[..., :, None]).sum(-1) - 1        # podem alcançar
            elim = acima >= 7; seed1 = alcanca < 1; briga = (~elim) & (alcanca >= 7)
            a = np.where(elim | seed1, -1.0, np.where(briga, 0.5, 0.0))
            adj[..., m] = a
        return adj

    def aplica(S, h, a, marg, dv, cf):
        hw = np.where(marg > 0, 1.0, np.where(marg == 0, 0.5, 0.0)); aw = 1 - hw
        for t, w_, pd in ((h, hw, marg), (a, aw, -marg)):
            S["W"][..., t] += w_; S["G"][..., t] += 1; S["PD"][..., t] += pd
            if dv: S["DW"][..., t] += w_; S["DG"][..., t] += 1
            if cf: S["CW"][..., t] += w_; S["CG"][..., t] += 1

    def seeds(S, rng):
        """Devolve seed (1..7, 0 = fora) e campeão de divisão, para arrays (N, n) ou (n,)."""
        W, G = S["W"], np.maximum(S["G"], 1); wp = W / G
        dp_ = S["DW"] / np.maximum(S["DG"], 1); cp = S["CW"] / np.maximum(S["CG"], 1)
        noise = rng.random(W.shape) * 1e-6
        kdiv = wp * 1e6 + dp_ * 1e3 + cp + S["PD"] * 1e-4 + noise
        kgen = wp * 1e6 + cp * 1e3 + S["PD"] * 1e-4 + noise
        twoD = W.ndim == 2
        seed = np.zeros(W.shape, int); campeao = np.zeros(W.shape, bool)
        for di in range(len(divs)):
            m = np.where(div_i == di)[0]
            best = m[np.argmax(kdiv[..., m], axis=-1)]
            if twoD: campeao[np.arange(W.shape[0]), best] = True
            else: campeao[best] = True
        for ci in range(2):
            m = np.where(conf_i == ci)[0]
            kc = kgen[..., m]
            k1 = np.where(campeao[..., m], kc + 1e9, kc)          # campeões primeiro
            order = np.argsort(-k1, axis=-1)
            for s in range(7):
                col = m[order[..., s]]
                if twoD: seed[np.arange(W.shape[0]), col] = s + 1
                else: seed[col] = s + 1
        return seed, campeao

    st0 = {k: v.copy() for k, v in base.items()}
    def snap(S):
        sd, ch = seeds_temporada(S["W"], S["G"], S["DW"], S["DG"], S["CW"], S["CG"], S["PD"], [], np.random.default_rng(SEED).random(n))
        return {times[t]: dict(seed=int(sd[t]), campeao=bool(ch[t])) for t in range(n)}
    agora_ = snap(st0)

    # ---- 10 000 temporadas completas
    rng = np.random.default_rng(SEED)
    S = {k: np.tile(v, (N, 1)) for k, v in base.items()}
    hw_cnt = np.zeros(len(jr)); emp_cnt = np.zeros(len(jr)); RES = np.zeros((N, len(jr)), np.int8); mu_med = np.zeros(len(jr)); mod_med = np.zeros(len(jr))
    for w in semanas:
        r = forca(S) + motiv(S, w)
        dr = []
        for gi, x in enumerate(jr):
            if x["semana"] != w: continue
            h, a = jogos_idx[gi]
            mu = margem(gi, r[:, h], r[:, a])
            mod_med[gi] = float((((r[:, h] - qbh[gi]) - (r[:, a] - qba[gi])) * comp[gi] + HFA).mean()); mu_med[gi] = float(mu.mean())
            raw = rng.normal(mu, SD); m = np.round(raw)
            # prorrogação (11/12/2026): placar igual no tempo normal vira empate só 1 vez em 10; nas outras, field goal de 3
            z = m == 0
            if z.any():
                lado = np.where(raw[z] != 0, np.sign(raw[z]), np.where(rng.random(z.sum()) < 0.5, 1.0, -1.0))
                m[z] = np.where(rng.random(z.sum()) < 0.1, 0.0, 3.0 * lado)
            hw_cnt[gi] = (m > 0).sum(); emp_cnt[gi] = (m == 0).sum()
            RES[:, gi] = np.where(m > 0, 2, np.where(m == 0, 1, 0))
            dr.append((h, a, m, eh_div[gi], eh_conf[gi]))
        for h, a, m, dv, cf in dr: aplica(S, h, a, m, dv, cf)
    # seeds de cada temporada sorteada com o desempate oficial
    rnd_all = rng.random((N, n))
    jogos_i = [(h, a) for h, a in jogos_idx]
    sd = np.zeros((N, n), int); ch = np.zeros((N, n), bool)
    if fim_regular:                          # seeds reais: uma vez só, iguais em todas as simulações
        a_, b_ = seeds_temporada(S["W"][0], S["G"][0], S["DW"][0], S["DG"][0], S["CW"][0], S["CG"][0], S["PD"][0], [],
                                 np.random.default_rng(SEED).random(n))
        sd[:] = a_; ch[:] = b_
    for i in range(0 if fim_regular else N):
        a_, b_ = seeds_temporada(S["W"][i], S["G"][i], S["DW"][i], S["DG"][i], S["CW"][i], S["CG"][i], S["PD"][i],
                                 [(h, a, int(RES[i, gi])) for gi, (h, a) in enumerate(jogos_i)], rnd_all[i])
        sd[i] = a_; ch[i] = b_
    # ---- o que cada time precisa e jogos que mais mexem (11/12/2026): chances condicionadas ao resultado de cada jogo
    po_ = sd > 0
    sem_imp = semanas[:2] if len(semanas) > 1 and sum(1 for x in jr if x["semana"] == semanas[0]) <= 2 else semanas[:1]
    precisa = {}; impactos = []
    for gi, x in enumerate(jr):
        if x["semana"] not in sem_imp: continue
        h, a = jogos_idx[gi]; r_ = RES[:, gi]; mh = r_ == 2; ma = r_ == 0
        if mh.sum() < 30 or ma.sum() < 30: continue
        ph, pa = po_[mh].mean(0), po_[ma].mean(0); dh, da = ch[mh].mean(0), ch[ma].mean(0)
        for t, mw, ml_, adv in ((h, mh, ma, a), (a, ma, mh, h)):
            if times[t] in precisa: continue
            precisa[times[t]] = dict(semana=x["semana"], adv=times[adv], casa=bool(t == h),
                                     po_vence=round(float(po_[mw, t].mean()) * 100, 1), po_perde=round(float(po_[ml_, t].mean()) * 100, 1),
                                     div_vence=round(float(ch[mw, t].mean()) * 100, 1), div_perde=round(float(ch[ml_, t].mean()) * 100, 1))
        dl = ph - pa
        top = [t for t in np.argsort(-np.abs(dl)) if abs(dl[t]) >= 0.01][:5]
        impactos.append(dict(semana=x["semana"], visitante=x["visitante"], mandante=x["mandante"], inicio=x.get("inicio", ""), data=x.get("data", ""),
                             peso=round(float(np.abs(dl).sum()) * 100, 1),
                             times=[[times[t], round(float(ph[t]) * 100, 1), round(float(pa[t]) * 100, 1)] for t in top]))
    impactos.sort(key=lambda z: -z["peso"])
    p_po = (sd > 0).mean(0); p_div = ch.mean(0); p_1 = (sd == 1).mean(0)
    p_seed = np.stack([(sd == s).mean(0) for s in range(1, 8)], 1)
    w_med = S["W"].mean(0); g_fim = S["G"].mean(0)
    jogos = []
    def media(t, k):
        G = T[t]["W"] + T[t]["L"] + T[t]["T"]
        return T[t][k] / G if G else 22.0
    def placar_proj(x, marg, win_h):
        """Placar projetado (11/12/2026): total = média de pontos feitos e sofridos dos dois times na temporada;
        a diferença segue a margem esperada do jogo (mín. 1), com o vencedor projetado à frente."""
        h, a = x["mandante"], x["visitante"]
        tot = (media(h, "PF") + media(a, "PA")) / 2 + (media(a, "PF") + media(h, "PA")) / 2
        dif = max(1, round(abs(marg)))
        perd = max(0, round((tot - dif) / 2)); venc = perd + dif
        return (perd, venc) if win_h else (venc, perd)   # (visitante, mandante)
    for gi, x in enumerate(jr):
        hw = int(hw_cnt[gi]); ew = int(emp_cnt[gi]); aw = N - hw - ew; win_h = hw >= aw
        lm = linha.get((x["visitante"], x["mandante"]))
        jogos.append(dict(semana=x["semana"], data=x.get("data", ""), inicio=x.get("inicio", ""), visitante=x["visitante"], mandante=x["mandante"],
                          margem=round(mu_med[gi], 1), margem_modelo=round(mod_med[gi], 1),
                          spread=lm["spread_mandante"] if lm else None, fonte_linha=lm.get("fonte", "") if lm else "",
                          sim_vit_mandante=hw, sim_vit_visitante=aw,
                          p_mandante=round(hw / N * 100, 1), p_visitante=round(aw / N * 100, 1), p_empate=round(ew / N * 100, 1),
                          vencedor=x["mandante"] if win_h else x["visitante"], divisional=bool(eh_div[gi]), rival=rival[gi],
                          qb=qb_txt[gi],
                          placar_projetado="%dx%d" % placar_proj(x, mu_med[gi], win_h)))

    # ---- classificação projetada pela MÉDIA: campeões de divisão e seeds pela ordem das vitórias médias
    seed_proj = np.zeros(n, int); camp_proj = np.zeros(n, bool)
    chave = lambda t: (w_med[t], p_po[t])
    for di in range(len(divs)):
        m = [t for t in range(n) if div_i[t] == di]
        camp_proj[max(m, key=chave)] = True
    for ci in range(2):
        m = [t for t in range(n) if conf_i[t] == ci]
        cs = sorted([t for t in m if camp_proj[t]], key=chave, reverse=True)
        rs = sorted([t for t in m if not camp_proj[t]], key=chave, reverse=True)
        for k, t in enumerate(cs + rs[:3]): seed_proj[t] = k + 1
    if fim_regular:                          # seeds e campeões reais
        seed_proj = sd[0].copy(); camp_proj = ch[0].copy()

    # ---- calibração (Brier) e previsões novas
    hist = list(d.get("historico_previsoes", []))
    aval = [h_ for h_ in hist if h_.get("resultado") is not None]
    brier = round(float(np.mean([(h_["p_mandante"] / 100 - h_["resultado"]) ** 2 for h_ in aval])), 3) if aval else None
    ja = {(h_["semana"], h_["visitante"], h_["mandante"]) for h_ in hist}
    grava_sem = (semanas[:2] if sum(1 for x in jr if x["semana"] == semanas[0]) <= 2 and len(semanas) > 1 else semanas[:1]) if semanas else []
    agora_iso = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M")
    for j in jogos:
        if j["semana"] in grava_sem and (j["semana"], j["visitante"], j["mandante"]) not in ja:
            hist.append(dict(semana=j["semana"], data=j["data"], visitante=j["visitante"], mandante=j["mandante"],
                             p_mandante=j["p_mandante"], margem=j["margem"], margem_modelo=j["margem_modelo"], peso_mercado=PESO if j["spread"] is not None else 0,
                             spread=j["spread"], gravado_em=agora_iso,
                             base=d["data_base"], resultado=None))
    d2 = dict(d); d2["historico_previsoes"] = hist
    # evolução das chances (11/12/2026): uma entrada por base de dados (data + semana); a mesma base é substituída
    import re as _re
    hc = [x for x in d.get("historico_chances", []) if x.get("base") != f'{d["data_base"]} · {d["semana_base"]}']
    nsem = _re.search(r"\d+", str(d["semana_base"]))
    if not fim_regular: hc.append(dict(base=f'{d["data_base"]} · {d["semana_base"]}', rotulo=("S" + nsem.group(0) if nsem else d["data_base"][:5]) + " " + d["data_base"][:5],
                   chances={times[t]: round(float(p_po[t]) * 100, 1) for t in range(n)}))
    d2["historico_chances"] = hc
    json.dump(d2, open(os.path.join(out, "dados_atualizado.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # ---- playoffs (mata-mata) sobre as mesmas 10 000 temporadas, com a força de cada uma no fim da fase regular
    rf = forca(S); ar = np.arange(N)
    PO = []                                  # jogos de playoff reais (v7): resultado, linha e semana (19 a 22)
    for x in (d.get("playoffs") or {}).get("jogos", []):
        if x["mandante"] in idx and x["visitante"] in idx:
            lm_ = linha.get((x["visitante"], x["mandante"]), {})
            PO.append(dict(x, H=idx[x["mandante"]], A=idx[x["visitante"]], spread=lm_.get("spread_mandante"), fonte_linha=lm_.get("fonte", "")))
    def pen_po(t, rodada):
        q = QB.get(times[t]); return q[0] if q and (q[1] is None or q[1] == rodada) else 0.0
    PEN = {rd: np.array([pen_po(t, rd) for t in range(n)]) for rd in RODADA_PO}
    def jogo(h, a, neutro=False, rodada=19):
        mu = (rf[ar, h] - PEN[rodada][h]) - (rf[ar, a] - PEN[rodada][a]) + (0 if neutro else HFA)
        fixo = np.full(N, -1)
        for g in PO:
            m1 = (h == g["H"]) & (a == g["A"]); m2 = (h == g["A"]) & (a == g["H"])
            if not (m1.any() or m2.any()): continue
            if g.get("pm") is not None:
                hv = g["pm"] > g["pv"] if g["pm"] != g["pv"] else None
                if hv is not None:
                    fixo[m1] = int(hv); fixo[m2] = int(not hv)
            elif g["spread"] is not None:
                mu = np.where(m1, (1 - PESO) * mu + PESO * (-g["spread"]), mu)
                mu = np.where(m2, (1 - PESO) * mu + PESO * g["spread"], mu)
        m = rng.normal(mu, SD)
        w = np.where(m > 0, True, np.where(m < 0, False, rng.random(N) < 0.5))
        return np.where(fixo >= 0, fixo == 1, w)
    fase = {k: np.zeros(n) for k in ("wc", "div", "conf", "sb", "campeao")}
    finalistas = []
    for ci in range(2):
        m = np.where(conf_i == ci)[0]
        ts = np.zeros((N, 8), int)
        for s_ in range(1, 8):
            ts[:, s_] = m[np.argmax(sd[:, m] == s_, axis=1)]
        for s_ in range(2, 8): np.add.at(fase["wc"], ts[:, s_], 1)
        vivos = [np.full(N, 1)]
        for hs, as_ in ((2, 7), (3, 6), (4, 5)):
            vivos.append(np.where(jogo(ts[:, hs], ts[:, as_], rodada=19), hs, as_))
        V = np.sort(np.stack(vivos, 1), axis=1)            # seeds vivos, do melhor ao pior
        for j in range(4): np.add.at(fase["div"], ts[ar, V[:, j]], 1)
        w1 = np.where(jogo(ts[ar, V[:, 0]], ts[ar, V[:, 3]], rodada=20), V[:, 0], V[:, 3])
        w2 = np.where(jogo(ts[ar, V[:, 1]], ts[ar, V[:, 2]], rodada=20), V[:, 1], V[:, 2])
        hi, lo = np.minimum(w1, w2), np.maximum(w1, w2)
        for x in (hi, lo): np.add.at(fase["conf"], ts[ar, x], 1)
        wc_ = np.where(jogo(ts[ar, hi], ts[ar, lo], rodada=21), hi, lo)
        fin = ts[ar, wc_]; np.add.at(fase["sb"], fin, 1); finalistas.append(fin)
    camp = np.where(jogo(finalistas[0], finalistas[1], True, rodada=22), finalistas[0], finalistas[1])
    # jogos de playoff para a página (v7): disputados e marcados, com a chance do mandante sem sorteio
    po_jogos = []
    rmed = rf.mean(0)
    for g in PO:
        neutro = g.get("semana") == 22
        mod = (rmed[g["H"]] - PEN[g["semana"]][g["H"]]) - (rmed[g["A"]] - PEN[g["semana"]][g["A"]]) + (0 if neutro else HFA)
        mu = mod if g["spread"] is None else (1 - PESO) * mod + PESO * (-g["spread"])
        po_jogos.append(dict(semana=g["semana"], rodada=RODADA_PO.get(g["semana"], ""), data=g.get("data", ""), inicio=g.get("inicio", ""),
                             visitante=g["visitante"], mandante=g["mandante"], pm=g.get("pm"), pv=g.get("pv"),
                             provisorio=g.get("provisorio"), p_mandante=round(Phi(mu / SD) * 100, 1),
                             margem=round(float(mu), 1), margem_modelo=round(float(mod), 1), spread=g["spread"], fonte_linha=g["fonte_linha"],
                             qb=[QB[t][2] + f" ({t})" for t in (g["visitante"], g["mandante"]) if pen_po(idx[t], g["semana"])]))
    if fim_regular:                          # previsões dos jogos de playoff marcados (calibração)
        ja2 = {(h_["semana"], h_["visitante"], h_["mandante"]) for h_ in d2["historico_previsoes"]}
        for j in po_jogos:
            if j["pm"] is None and (j["semana"], j["visitante"], j["mandante"]) not in ja2:
                d2["historico_previsoes"].append(dict(semana=j["semana"], data=j["data"], visitante=j["visitante"], mandante=j["mandante"],
                                                      p_mandante=j["p_mandante"], margem=j["margem"], margem_modelo=j["margem_modelo"],
                                                      peso_mercado=PESO if j["spread"] is not None else 0, spread=j["spread"],
                                                      gravado_em=agora_iso, base=d["data_base"], resultado=None))
        json.dump(d2, open(os.path.join(out, "dados_atualizado.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    np.add.at(fase["campeao"], camp, 1)
    fase = {k: v / N for k, v in fase.items()}
    rating_fim = rf.mean(0)
    def briga_lbl(t):
        if p_1[t] > 0.995: return "Seed 1 quase certo"
        if p_po[t] > 0.995: return "Playoff quase certo"
        if p_po[t] < 0.005: return "Praticamente fora"
        if p_div[t] > 0.05: return "Divisão"
        return "Wild card"
    # números cheios (17/12/2026): vitórias finais inteiras, somando na liga o total de jogos decididos
    W0 = np.array([T[times[t]]["W"] for t in range(n)]); L0 = np.array([T[times[t]]["L"] for t in range(n)])
    T0 = np.array([T[times[t]]["T"] for t in range(n)]); G_tot = np.round(g_fim).astype(int)
    w_int = arredonda_soma(w_med, int(round((G_tot.sum() - T0.sum()) / 2)), W0, G_tot - T0 - L0)
    l_int = G_tot - T0 - w_int
    tabela = []
    for t in range(n):
        nm = times[t]
        tabela.append(dict(time=nm, div=div[t], conf=conf[t], W=T[nm]["W"], L=T[nm]["L"], T=T[nm]["T"], PF=T[nm]["PF"], PA=T[nm]["PA"],
                           div_rec="-".join(str(x) for x in T[nm]["div_rec"][:2]) + (f"-{T[nm]['div_rec'][2]}" if T[nm]["div_rec"][2] else ""),
                           conf_rec="-".join(str(x) for x in T[nm]["conf_rec"][:2]) + (f"-{T[nm]['conf_rec'][2]}" if T[nm]["conf_rec"][2] else ""),
                           strk=T[nm]["strk"], seed_atual=agora_[nm]["seed"],
                           W_final=int(w_int[t]), L_final=int(l_int[t]), T_final=int(T0[t]), seed_final=int(seed_proj[t]), campeao_final=bool(camp_proj[t]),
                           W_medio=round(float(w_med[t]), 1), prob_playoff=round(float(p_po[t]) * 100, 1),
                           prob_div=round(float(p_div[t]) * 100, 1), prob_seed1=round(float(p_1[t]) * 100, 1),
                           probs_seed=[round(float(x) * 100, 1) for x in p_seed[t]], briga=briga_lbl(t),
                           **{'po_' + k: round(float(v[t]) * 100, 1) for k, v in fase.items()}, rating=round(float(rating_fim[t]), 2)))
    with open(os.path.join(out, "tabela_projetada.csv"), "w", newline="", encoding="utf-8") as fh:
        cols = ["time", "div", "W", "L", "T", "W_final", "L_final", "seed_final", "W_medio", "prob_playoff", "prob_div", "prob_seed1", "briga"]
        wr = csv.writer(fh); wr.writerow(cols); [wr.writerow([r[k] for k in cols]) for r in tabela]
    with open(os.path.join(out, "jogos_restantes.csv"), "w", newline="", encoding="utf-8") as fh:
        if jogos:
            cols = list(jogos[0].keys()); wr = csv.writer(fh); wr.writerow(cols); [wr.writerow([r[k] for k in cols]) for r in jogos]
    resumo = {cf: [x["time"] for x in sorted([r for r in tabela if r["conf"] == cf and r["seed_final"]], key=lambda r: r["seed_final"])]
              for cf in confs}
    json.dump(resumo, open(os.path.join(out, "resumo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    agora = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M")
    D = dict(meta=dict(data_base=d["data_base"], semana_base=d["semana_base"], nota=d.get("nota_base", ""), fonte=d.get("fonte", ""),
                       N=N, gerado=agora, hfa=HFA, sd=SD,
                       linhas_fonte=LM.get("fonte", ""), linhas_data=LM.get("data", ""), n_linhas=sum(1 for x in spread if x is not None),
                       brier=brier, brier_n=len(aval), n_gravadas=len(hist), versao=VERSAO, peso_mercado=PESO, mercado=info_peso,
                       fim_regular=fim_regular), tabela=tabela, po_jogos=po_jogos, jogos=jogos, divs=divs, precisa=precisa, impactos=impactos[:6], historico=hc,
             feitos=[[x["mandante"], x["visitante"], 2 if x["pm"] > x["pv"] else 1 if x["pm"] == x["pv"] else 0] for x in res_lidos
                     if (x["semana"], x["visitante"], x["mandante"]) not in falta and x["mandante"] in idx and x["visitante"] in idx])
    html = TEMPLATE.replace("__NSIM__", f"{N:,}".replace(",", ".")).replace("__DATA__", json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    open(os.path.join(out, "nfl_simulacao.html"), "w", encoding="utf-8").write(_versao_comum(html))
    print(json.dumps(resumo, ensure_ascii=False))
    print(sorted([(r['po_campeao'], r['time']) for r in tabela])[-6:], sum(r['po_campeao'] for r in tabela), sum(r['po_sb'] for r in tabela), sum(r['po_div'] for r in tabela))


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

TEMPLATE = r'''<meta charset="utf-8">
<title>Simulador da NFL</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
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
/* empate e placar no simulador (11/12/2026) */
.quick .opt.emp { flex:0 0 auto; min-width:4.6em }
.quick .opt.emp .pc { font-size:.7rem; font-weight:600; color:var(--muted) }
.quick .opt.emp[aria-pressed="true"] .pc { color:var(--surface) }
.game .row .score { gap:4px }
.game .row .score input { width:2.3em; font-size:1.05rem; padding:3px 0 }
.game .row .score .at { font-size:.8rem; color:var(--muted) }
.game.placar .row .score input { border-color:var(--accent) }

.cl { display:inline-flex; align-items:center; gap:7px; min-width:0; max-width:100% }
.cl .nm { overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
.game .cl .nm { white-space:normal; line-height:1.2 }
@media (max-width:520px) { .score input { width:2.3em } .game .row { gap:6px }
  .game .cl { flex-direction:column; align-items:flex-start; gap:3px } .game .cl .badge { order:-1 }
  .game .row > span:last-child .cl { align-items:flex-end } }
.badge { display:inline-grid; place-items:center; flex:none; width:32px; height:32px; border-radius:50%; --ring:3px;
  background:radial-gradient(circle closest-side, var(--in) 0 calc(100% - var(--ring) - 1.3px), rgba(255,255,255,.95) calc(100% - var(--ring) - 1px) calc(100% - var(--ring)), transparent calc(100% - var(--ring) + .4px)), var(--pat);
  color:var(--tx); font:800 8px/1 var(--body); letter-spacing:-.02em; border:1px solid rgba(0,0,0,.35); box-shadow:0 1px 2px rgba(0,0,0,.18) }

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
.card .big .cl { gap:10px } .card .big .badge { width:44px; height:44px; font-size:11px; --ring:4px }
.quick .opt .on { display:inline-flex; align-items:center; gap:5px; justify-content:center }
.quick .opt .on .badge { width:20px; height:20px; font-size:6.5px; box-shadow:none; --ring:2.5px }
.quick .opt .on > span:last-child { min-width:0; overflow:hidden; text-overflow:ellipsis }
.h2h { grid-column:1 / -1; font-size:.72rem; color:var(--muted); display:flex; flex-wrap:wrap; gap:6px; align-items:center; justify-content:center; text-align:center }
.chip.riv { color:var(--accent); border-color:var(--accent) }
@media (prefers-reduced-motion: no-preference) { .chart rect, .chart path { transition:opacity .2s } }
</style>
<script>(function () { /* claro ou escuro conforme o sistema, e troca na hora se o sistema mudar (25/12/2026) */
  var r = document.documentElement, m = window.matchMedia('(prefers-color-scheme: dark)');
  function tema() { r.dataset.theme = m.matches ? 'dark' : 'light'; }
  r.dataset.liga = "nfl"; tema(); if (m.addEventListener) m.addEventListener('change', tema); else m.addListener(tema); })();</script>
<link rel="stylesheet" href="../comum/app.css">
<link rel="stylesheet" href="../comum/liga.css">
<link rel="icon" type="image/png" href="../logos/icones/nfl.png">
<style>
.divgrid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr)); gap:16px }
.seedlist { display:grid; gap:6px; margin:0; padding:0; list-style:none }
.seedlist li { display:grid; grid-template-columns:2.2em minmax(0,1fr) auto; gap:8px; align-items:center; font-size:.9rem }
.seedlist .sn { font-family:var(--display); font-weight:700; font-size:1.1rem; color:var(--muted); text-align:center }
.seedlist .bye { font-size:.7rem; color:var(--gold); font-weight:600 }
.nfl-tbl td, .nfl-tbl th { padding:6px 8px }
.nfl-tbl tr.divhead td { text-align:left; background:var(--bg); font-family:var(--display); font-weight:700; text-transform:uppercase; font-size:.85rem; color:var(--muted); cursor:default }
.nfl-tbl tr.sd td.club { box-shadow:inset 3px 0 0 var(--g6) }
.nfl-tbl tr.dc td.club { box-shadow:inset 3px 0 0 var(--gold) }
.chip.div { color:var(--accent); border-color:var(--accent) }
.clist .cl .nm, .card .big .cl .nm, .seedlist .cl .nm { white-space:normal; overflow-wrap:anywhere }
.card { overflow:hidden }
.seedlist li > span { min-width:0 }
.game .row .at { font-size:.8rem; color:var(--muted) }
.bracket { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; align-items:start }
@media (max-width:560px) { .bracket { grid-template-columns:minmax(0,1fr) } }
@media (max-width:560px) { #po-cards { grid-template-columns:minmax(0,1fr) } }
.bcol { display:grid; gap:8px; min-width:0; align-content:start }
.bcol h3 { font-size:.95rem }
.tie { border:1px solid var(--line); border-radius:8px; background:var(--surface); display:grid; overflow:hidden }
.tie button { all:unset; cursor:pointer; display:grid; grid-template-columns:minmax(0,1fr) auto; gap:6px; align-items:center; padding:6px 8px; font-size:.82rem }
.tie button + button { border-top:1px solid var(--line) }
.scores { display:flex; gap:6px; align-items:center; justify-content:center; padding:6px 8px; font-size:.8rem; color:var(--muted) }
.scores input { width:56px; padding:4px 6px; border:1px solid var(--line); border-radius:6px; background:var(--surface); color:inherit; font:inherit; text-align:center; font-variant-numeric:tabular-nums }
.tie button:hover { background:var(--sel) }
.tie button[disabled] { cursor:default } .tie button[disabled]:hover { background:transparent }
.tie button.win { font-weight:700; color:var(--accent) }
.tie button.pick { box-shadow:inset 3px 0 0 var(--gold) }
.tie button .pp { font-variant-numeric:tabular-nums; color:var(--muted); font-weight:600 }
.tie button:focus-visible { outline:2px solid var(--accent); outline-offset:-2px }
.tie .cl .nm { white-space:normal }
.tie .sd { font-size:.68rem; color:var(--muted); margin-right:2px }
/* chave no estilo da NBA (21/12/2026): cada fase em lista, time | chance ou placar | time; quem avança fica em destaque */
.bracket.ko { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr)); gap:4px 28px; align-items:start }
.bracket.ko.um { grid-template-columns:minmax(0,1fr) }
.bracket.ko .bcol { display:block; min-width:0 }
.bracket.ko .bcol h3 { margin:12px 0 2px }
.bracket.ko .bcol .campeao { margin-top:10px }
.po-duas { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr)); gap:14px; align-items:start }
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
@media (max-width:520px) { .ser { grid-template-columns:minmax(0,1fr) 42px minmax(0,1fr); gap:4px } .ser .p { font-size:.78rem }
  .ser .lado { padding:6px 5px; gap:4px; font-size:.78rem } .ser .lado .cl { gap:4px } .ser .sd { font-size:.66rem }
  .ser .lado .badge, .ser .lado .cl img { width:20px !important; height:20px !important; flex:none } }
.campeao { border:2px solid var(--gold); border-radius:8px; padding:8px 10px; display:grid; gap:4px }
.campeao .lbl { font-size:.78rem; color:var(--muted) }
.chip.hist { color:var(--gold); border-color:var(--gold) }
.sbwrap { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr)); gap:12px; align-items:start }

/* selos dentro de botões: padrão antigo (pedido de 09/12/2026) */
button .badge { width:26px; height:26px; --ring:0px; background:var(--pat0); color:var(--tx0); padding-top:var(--pt,0px);
  font:800 8.5px/1 var(--body); letter-spacing:.02em; border:1px solid rgba(0,0,0,.3); box-shadow:0 0 0 1px var(--line);
  text-shadow:0 0 2px var(--sh),0 0 2px var(--sh),0 0 3px var(--sh) }
.quick .opt .on .badge { width:18px; height:18px; font-size:6.5px; box-shadow:none }
/* jogos do time filtrado, na primeira aba (10/12/2026) */
.jt { display:grid } #jt-tit { font-size:1.05rem }
.jt h3 { margin:8px 0 2px; font-size:.78rem }
.jt-row { display:grid; grid-template-columns:2.4em 3em 1.4em minmax(0,1fr) auto 2.2em; gap:6px; align-items:center; font-size:.8rem; padding:3px 0; border-bottom:1px solid var(--line); line-height:1.2 }
.jt-row:last-child { border-bottom:0 }
.jt-row .badge { width:20px; height:20px; font-size:5.5px; --ring:2px }
.jt-row .cl { gap:5px }
.jt-r, .jt-d, .jt-l { color:var(--muted); font-variant-numeric:tabular-nums }
.jt-p { font-weight:700; text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap }
.jt-p.muted { font-weight:500; color:var(--muted) }
.jt-k { font-size:.66rem; font-weight:700; text-align:center; border-radius:4px; padding:1px 0 }
.jt-k.v { background:var(--accent); color:var(--surface) } .jt-k.d { background:var(--z4); color:var(--surface) }
.jt-k.e { background:var(--faint); color:var(--fg) } .jt-k.f { color:var(--muted); font-weight:500 }
/* logos sem borda (10/12/2026) */
.badge.esc { background:none; border:0; box-shadow:none; border-radius:0; padding-top:0 }
.badge .sg { font:inherit; display:none }
/* nos botões continua o selo de sigla, sem borda (10/12/2026) */
button .badge.esc { background:var(--pat0); border-radius:50%; border:0; box-shadow:none; padding-top:var(--pt,0px) }
button .badge.esc img { display:none } button .badge.esc .sg { display:inline }
/* no playoff os botões mostram o logo (10/12/2026) */
#v-po button .badge.esc { background:none; border-radius:0 } #v-po button .badge.esc img { display:block } #v-po button .badge.esc .sg { display:none }
.badge { cursor:pointer } button .badge { cursor:inherit }
.badge.esc img { width:100%; height:100%; object-fit:contain; display:block; filter:drop-shadow(0 1px 1px rgba(0,0,0,.18)) }
/* celular (ajuste de 09/12/2026) */
@media (max-width:600px) {
  .filters { position:static; padding-block:6px; gap:6px }
  .filters select, .filters button { font-size:.9rem }
  .cards { grid-template-columns:minmax(0,1fr) }
  .card .big { font-size:1.5rem }
  .card .big .cl .nm { overflow-wrap:normal; word-break:normal }
  .seedlist .cl .nm, .clist .cl .nm { overflow-wrap:normal; word-break:normal }
  .seedlist li { font-size:.9rem; grid-template-columns:2.2em minmax(0,1fr); row-gap:0 }
  .seedlist li > :nth-child(3) { grid-column:2; text-align:left; font-size:.8rem; margin-top:-2px }
  #base-txt { display:-webkit-box; -webkit-line-clamp:4; -webkit-box-orient:vertical; overflow:hidden; cursor:pointer }
  #base-txt.aberto { display:block; -webkit-line-clamp:unset }
  .dica-arraste { display:block; font-size:.78rem; color:var(--muted); margin:0 0 6px }
  .nfl-tbl tbody tr:not(.divhead) td:first-child, .nfl-tbl thead th:first-child { position:sticky; left:0; z-index:1; background:var(--surface) }
}
.dica-arraste { display:none }
/* nomes em duas linhas no celular, como na Champions (10/12/2026) */
@media (max-width:600px) {
  .cl .nm { white-space:normal; overflow:visible; text-overflow:clip; line-height:1.15 }
  .cl .nm .cid { display:block; white-space:nowrap }
  .cl .nm .ap { white-space:nowrap }
}
/* data e horário no simulador (10/12/2026) */
.game .quando { font-size:.75rem; color:var(--muted); font-weight:600; text-transform:capitalize; font-variant-numeric:tabular-nums }

/* ===== layout v2 (11/12/2026): topo compacto, abas presas no topo, tabela enxuta no celular, cartões de jogo
   mais baixos, barra fixa do simulador, painéis "o que cada time precisa", "jogos que mais mexem" e evolução ===== */
.tabs { position:sticky; top:0; z-index:8; background:var(--bg); padding-block:8px; margin-block:-8px; flex-wrap:nowrap; overflow-x:auto; scrollbar-width:none }
.tabs::-webkit-scrollbar { display:none }
.tab { white-space:nowrap }
.filters { position:static }
details.base { font-size:.85rem; color:var(--muted) }
details.base summary { cursor:pointer; list-style:none; display:inline-flex; gap:6px; align-items:center; font-weight:600 }
details.base summary::-webkit-details-marker { display:none }
details.base summary::after { content:"detalhes ▾"; font-weight:500; text-decoration:underline; text-underline-offset:2px; white-space:nowrap }
details.base[open] summary::after { content:"fechar ▴" }
details.base #base-txt { margin-top:6px; display:block !important; -webkit-line-clamp:unset !important }
.seedlist li { grid-template-columns:2.2em minmax(0,1fr) auto !important }
.seedlist li > :nth-child(3) { grid-column:auto !important; margin-top:0 !important }
.seedlist .info { display:grid; gap:1px; min-width:0 }
.seedlist .info small { font-size:.74rem; color:var(--muted); font-variant-numeric:tabular-nums }
.seedlist .info small.bye { color:var(--gold); font-weight:600 }
.seedlist .dest { font-family:var(--display); font-weight:700; font-size:1.05rem; font-variant-numeric:tabular-nums; color:var(--accent); text-align:right; white-space:nowrap }
.seedlist .dest small { display:block; font-family:inherit; font-size:.62rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase; color:var(--muted) }
.so-cel { display:none }
/* simulador: cartões compactos */
.slot { font-size:.75rem; font-weight:700; color:var(--muted); text-transform:capitalize; margin:4px 0 -6px; font-variant-numeric:tabular-nums }
.game.g2 { padding:8px 10px; gap:6px }
.g2 .grow { display:grid; grid-template-columns:minmax(0,1fr) auto minmax(0,1fr); gap:6px; align-items:center }
.g2 .tb { font:inherit; cursor:pointer; display:flex; align-items:center; gap:7px; min-width:0; background:var(--bg); color:var(--fg);
  border:1px solid var(--line); border-radius:8px; padding:6px 8px; text-align:left }
.g2 .tb.m { flex-direction:row-reverse; text-align:right }
.g2 .tb .tx { display:grid; min-width:0; line-height:1.15 }
.g2 .tb .tx b { font-size:.85rem; overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
.g2 .tb .tx span { font-size:.8rem; font-weight:700; font-variant-numeric:tabular-nums; color:var(--muted) }
.g2 .tb .badge { flex:none }
.g2 .tb:hover { border-color:var(--accent) }
.g2 .tb[aria-pressed="true"] { background:var(--accent); border-color:var(--accent); color:var(--surface) }
.g2 .tb[aria-pressed="true"] .tx span { color:var(--surface) }
.g2 .score { display:flex; align-items:center; gap:3px }
.g2 .score input { width:2.2em; font-size:1rem; padding:4px 0 }
.g2 .score .at { font-size:.75rem; color:var(--muted) }
.g2 .grow2 { display:flex; align-items:center; gap:8px; flex-wrap:wrap }
.game.g2, .game.g2 > *, .sim-games, .sim-grid > * { min-width:0 }
.g2 .grow2 { flex-wrap:nowrap }
.g2 .te { white-space:nowrap; flex:none; font:inherit; font-size:.72rem; cursor:pointer; background:var(--bg); color:var(--muted); border:1px solid var(--line); border-radius:999px; padding:2px 9px }
.g2 .te[aria-pressed="true"] { background:var(--accent); border-color:var(--accent); color:var(--surface) }
.g2 .hint { font-size:.72rem; color:var(--muted); flex:1 1 auto; min-width:0 }
.game.placar .score input { border-color:var(--accent) }
@media (min-width:881px) { .sim-side { position:sticky; top:56px; max-height:calc(100vh - 70px); overflow:auto } }
.sim-bar { display:none }
.share-box { display:flex; gap:8px; align-items:center; flex-wrap:wrap; font-size:.85rem; background:var(--sel); border:1px solid var(--accent); border-radius:8px; padding:8px 10px }
.share-box[hidden] { display:none }
/* painéis da semana */
.imp-list { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr)); gap:10px }
.imp { border:1px solid var(--line); border-radius:8px; padding:8px 10px; display:grid; gap:6px; background:var(--bg) }
.imp .ih { display:flex; justify-content:space-between; gap:8px; font-size:.8rem; font-weight:700; align-items:center }
.imp .ih .q { color:var(--muted); font-weight:600; font-size:.72rem; text-transform:capitalize }
.imp table { width:100%; border-collapse:collapse; font-size:.8rem; table-layout:fixed }
.imp th:not(:first-child), .imp td:not(:first-child) { width:24% }
.imp th { white-space:normal; line-height:1.2; vertical-align:bottom }
.imp td:first-child { overflow:hidden }
.imp th { font-size:.66rem; font-weight:600; color:var(--muted); text-align:right; padding:2px 4px; letter-spacing:.03em }
.imp th:first-child, .imp td:first-child { text-align:left }
.imp td { padding:3px 4px; text-align:right; font-variant-numeric:tabular-nums; border-top:1px solid var(--line) }
.imp td.up { color:var(--accent); font-weight:700 }
.imp .cl .nm .cid { display:none }
.prec { display:grid; gap:4px }
.prec .pr { display:grid; grid-template-columns:minmax(0,1fr) auto auto; gap:10px; align-items:center; font-size:.84rem; padding:5px 0; border-top:1px solid var(--line); cursor:pointer }
.prec .pr .v, .prec .pr .d { font-variant-numeric:tabular-nums; text-align:right; min-width:5.2em }
.prec .pr .v b { color:var(--accent) } .prec .pr .d b { color:var(--z4, #c0392b) }
.prec .pr small { display:block; font-size:.7rem; color:var(--muted) }
.prec .hd { font-size:.66rem; color:var(--muted); font-weight:600; text-transform:uppercase; letter-spacing:.05em; border-top:0; cursor:default }
.tag { display:inline-block; font-size:.66rem; font-weight:700; border-radius:999px; padding:1px 7px; margin-left:4px; background:var(--sel); color:var(--accent); white-space:nowrap }
.tag.r { color:var(--z4, #c0392b) }
.evol svg { width:100%; height:auto; display:block }
.evol .leg { display:flex; flex-wrap:wrap; gap:4px 12px; font-size:.75rem }
.evol .leg span { display:inline-flex; gap:5px; align-items:center; cursor:pointer }
.evol .leg i { width:12px; height:3px; border-radius:2px; display:inline-block }
@media (max-width:600px) {
  .wrap { gap:16px }
  header .eyebrow { display:none }
  h1 { font-size:1.75rem !important }
  .tab { font-size:.9rem; padding:6px 12px }
  .filters { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1fr) auto; align-items:end; gap:6px }
  .filters label { max-width:none }
  .filters #f-reset { font-size:.8rem; padding:8px 10px }
  .so-cel { display:block }
  /* tabela: só Time, V-D, Playoff e Divisão; o resto aparece ao tocar no time */
  .nfl-tbl th:nth-child(3), .nfl-tbl td:nth-child(3), .nfl-tbl th:nth-child(4), .nfl-tbl td:nth-child(4),
  .nfl-tbl th:nth-child(5), .nfl-tbl td:nth-child(5), .nfl-tbl th:nth-child(6), .nfl-tbl td:nth-child(6),
  .nfl-tbl th:nth-child(7), .nfl-tbl td:nth-child(7), .nfl-tbl th:nth-child(8), .nfl-tbl td:nth-child(8),
  .nfl-tbl th:nth-child(11), .nfl-tbl td:nth-child(11) { display:none }
  .nfl-tbl tr.divhead td { display:table-cell !important }
  .nfl-tbl td:nth-child(9) { font-weight:700; color:var(--accent) }
  .nfl-tbl { font-size:.85rem } .nfl-tbl td, .nfl-tbl th { padding-left:5px !important; padding-right:5px !important }
  .prec .pr .v, .prec .pr .d { min-width:4.4em }
  .g2 .tb { padding:5px 6px; gap:5px }
  .g2 .tb .tx b { font-size:.78rem; white-space:normal; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; overflow-wrap:normal; font-size:.74rem !important }
  .g2 .hint { white-space:nowrap; overflow:hidden; text-overflow:ellipsis }
  .prec .pr { font-size:.8rem; gap:6px }
  .imp td small { display:block; margin-left:0 !important }
  /* barra fixa com o resultado do simulador */
  body.aba-sim .sim-bar { display:grid; position:fixed; left:0; right:0; bottom:0; z-index:20; background:var(--surface); border-top:1px solid var(--line);
    box-shadow:0 -4px 14px rgba(0,0,0,.08); padding:8px 12px calc(8px + env(safe-area-inset-bottom,0px)); gap:4px; font-size:.75rem; cursor:pointer }
  body.aba-sim { padding-bottom:96px }
  .sim-bar .ln { display:flex; align-items:center; gap:4px; min-width:0; overflow:hidden; white-space:nowrap }
  .sim-bar .ln b { font-size:.68rem; color:var(--muted); width:2.6em; flex:none }
  .sim-bar .ln .badge { width:22px; height:22px; flex:none }
  .sim-bar .ln .sep { width:1px; height:16px; background:var(--line); margin:0 2px; flex:none }
  .sim-bar .ln .n { font-size:.6rem; color:var(--muted); margin-right:-2px }
  .sim-bar .me { font-weight:700; color:var(--accent) }
}
</style>
<script>/* sem @ com PIN, o palpite não fica guardado: a página recarregada começa em branco (01/01/2027) */
try { if (!localStorage.getItem('palpites-usuario') || !/^[0-9]{4}$/.test(localStorage.getItem('palpites-pin') || '')) for (const k of ["nfl-sim:2026", "nfl-po:2026"]) localStorage.removeItem(k); } catch (e) {}</script>
<script type="application/json" id="br-data">__DATA__</script>
<div class="wrap">
  <header>
    <a class="app-home" href="../"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>Tabelas e simuladores</a>
    <div class="eyebrow" id="eyebrow">NFL 2026 · temporada regular e playoffs · simulação jogo a jogo</div>
    <h1 id="titulo">NFL: Rumo aos Playoffs</h1>
    <details class="base"><summary id="base-sum">Atualizado</summary><p class="sub" id="base-txt"></p></details>
  </header>

  <div class="tabs" role="tablist" aria-label="Seções">
    <button type="button" class="tab" role="tab" id="tab-proj" aria-controls="v-proj" aria-selected="true">Projeção</button>
    <button type="button" class="tab" role="tab" id="tab-sim" aria-controls="v-sim" aria-selected="false">Simulador</button>
    <button type="button" class="tab" role="tab" id="tab-po" aria-controls="v-po" aria-selected="false">Playoffs</button>
  </div>

  <div class="filters" role="search">
    <label for="f-time">Time<select id="f-time"><option value="">Todos os times</option></select></label>
    <label for="f-rod">Semana<select id="f-rod"><option value="">Todas as semanas</option></select></label>
    <button type="button" id="f-reset">Limpar</button>
    <span class="state" id="f-state"></span>
  </div>

  <div class="view" id="v-proj" role="tabpanel" aria-labelledby="tab-proj">
    <div class="cards" id="cards"></div>
    <section class="panel" id="p-jogos" hidden>
      <h2 id="jt-tit">Jogos</h2>
      <div class="jt" id="jt"></div>
    </section>

    <div class="divgrid" id="seeds"></div>

    <section class="panel" id="p-prec" hidden>
      <h2 id="prec-tit">O que cada time precisa</h2>
      <p class="sub">Chance de playoff se o time vencer ou perder o jogo desta semana, nas __NSIM__ temporadas sorteadas. Toque num time para filtrar.</p>
      <div class="prec" id="prec"></div>
    </section>
    <section class="panel" id="p-imp" hidden>
      <h2 id="imp-tit">Jogos que mais mexem</h2>
      <p class="sub">Os jogos da semana que mais mudam as chances de playoff, somando todos os times. Cada linha mostra a chance de playoff do time conforme quem vence.</p>
      <div class="imp-list" id="imp"></div>
    </section>
    <section class="panel evol" id="p-evol" hidden>
      <h2>Evolução da chance de playoff</h2>
      <p class="sub" id="evol-sub"></p>
      <div id="evol"></div>
      <div class="leg" id="evol-leg"></div>
    </section>

    <p class="sub so-cel">Na tabela do celular aparecem só a campanha e as chances de playoff e de divisão. Toque num time para ver a projeção completa.</p>
    <div class="divgrid" id="confs" style="grid-template-columns:minmax(0,1fr)"></div>
    <p class="sub">Contorno dourado: campeão de divisão projetado; azul: wild card projetado. "Briga por" segue as chances: quase certo acima de 99,5%, praticamente fora abaixo de 0,5%. "Fim proj." é a campanha em números cheios a partir da média das __NSIM__ temporadas sorteadas, arredondada de forma que as vitórias de todos os times somem exatamente as derrotas (cada vitória projetada é a derrota de um adversário); os seeds projetados seguem a ordem das médias (campeão de divisão = maior média na divisão; empate decidido pela chance de playoff). Playoff, Divisão e Seed 1 são as chances em __NSIM__ temporadas sorteadas. Clique num time para filtrar.</p>
  </div>

  <div class="view" id="v-sim" role="tabpanel" aria-labelledby="tab-sim" hidden>
    <section class="panel">
      <h2>Simulador</h2>
      <p class="sub">Toque no vencedor (ou em Empate) ou digite o placar. A classificação e os seeds mudam na hora.</p>
      <div class="share-box" id="share-in" hidden></div>
      <div class="sim-tools">
        <button type="button" class="btn pri" id="sim-fill-empty">Completar vazios com a projeção</button>
        <button type="button" class="btn" id="sim-fill-all" title="Cada clique sorteia de novo todos os jogos restantes, pelas chances de cada jogo">Sortear resultados</button>
        <button type="button" class="btn" id="sim-clear">Limpar tudo</button>
        <button type="button" class="btn" id="sim-share" title="Copia um link com os resultados que você preencheu">Copiar link do palpite</button>
        <span class="sub" id="sim-count"></span>
      </div>
    </section>
    <div class="sim-grid">
      <div class="sim-games" id="sim-games"></div>
      <div class="sim-bar" id="sim-bar" title="Toque para ver os seeds completos"></div>
      <div class="sim-side">
        <div class="divgrid" id="sim-seeds" style="grid-template-columns:1fr"></div>
        <p class="sub">Desempate oficial da NFL: confronto direto, campanha na divisão, jogos comuns, campanha na conferência, força das vitórias, força da tabela e saldo de pontos.</p>
      </div>
    </div>
  </div>

  <div class="view" id="v-po" role="tabpanel" aria-labelledby="tab-po" hidden>
    <div class="cards" id="po-cards"></div>
    <section class="panel" id="p-po-jogos" hidden>
      <h2>Jogos dos playoffs</h2>
      <p class="sub">Chance de vitória de cada time (modelo misturado com a linha de aposta quando ela já saiu). Jogos disputados mostram o placar.</p>
      <div id="po-jogos"></div>
    </section>
    <section class="panel">
      <h2>Chave dos playoffs</h2>
      <p class="sub">Seeds montados a partir da sua tabela do simulador (quando a temporada regular terminar, da classificação final; jogos de playoff já disputados ficam fixos com o resultado real). Só a rodada de wild card vem preenchida: clique em quem vence cada jogo (clique de novo para desfazer), ou use os botões para completar com o favorito de cada jogo ou sortear tudo pelas chances. A porcentagem é a chance de vitória, pela força do fim da temporada regular (o melhor seed joga em casa; Super Bowl em campo neutro). Na rodada divisional o seed 1 pega o pior seed que sobrou.</p>
      <div class="sim-tools">
        <button type="button" class="btn pri" id="po-fill-empty">Completar vazios com a projeção</button>
        <button type="button" class="btn" id="po-sorteia" title="Cada clique sorteia de novo todos os jogos, pelas chances de cada um">Sortear resultados</button>
        <button type="button" class="btn" id="po-clear">Limpar tudo</button>
        <span class="sub" id="po-aviso"></span>
      </div>
    </section>
    <div class="po-duas">
      <section class="panel"><h2>AFC</h2><div class="bracket ko um" id="br-AFC"></div></section>
      <section class="panel"><h2>NFC</h2><div class="bracket ko um" id="br-NFC"></div></section>
    </div>
    <section class="panel"><h2>Super Bowl</h2><div class="bracket ko um" id="br-sb"></div></section>
    <section class="panel">
      <h2>Chance de chegar a cada fase</h2>
      <p class="sub">Nas mesmas __NSIM__ temporadas sorteadas: fase regular e, a partir dela, os playoffs inteiros.</p>
      <div class="tbl-wrap"><table>
        <thead><tr><th class="l">Time</th><th>Playoff</th><th>Folga (seed 1)</th><th>Divisional</th><th>Final de conf.</th><th>Super Bowl</th><th>Campeão</th></tr></thead>
        <tbody id="tb-po"></tbody>
      </table></div>
    </section>
  </div>

  <details class="method" id="metodo">
    <summary>Como a simulação funciona</summary>
    <p id="m1"></p>
    <p>Força de cada time em pontos acima da média: 70% vem do saldo de pontos por jogo (puxado para zero quando há poucos jogos) e 30% do aproveitamento. Não há mais ajuste por sequência de vitórias ou derrotas. O mandante ganha 1,5 ponto. A margem de cada jogo segue uma curva normal com desvio de 13,5 pontos.</p>
    <p>Rivalidade: em jogos de divisão, a diferença de força cai 15%; nas rivalidades históricas (Packers x Bears, Cowboys x Eagles, Steelers x Ravens, Chiefs x Raiders, 49ers x Seahawks e outras) cai 25%. Motivação: antes de cada semana, quem já está eliminado da briga por playoff ou já garantiu o seed 1 perde 1 ponto de força; quem ainda briga por vaga ganha meio ponto.</p>
    <p id="m-mercado"></p>
    <p>Simulador: toque no vencedor de cada jogo (a porcentagem é a chance na simulação) ou em Empate, ou digite o placar. Ao tocar num resultado, o placar é preenchido sozinho: o placar projetado quando o resultado bate com a projeção, vitória por 3 pontos na zebra e o meio-termo no empate; dá para ajustar depois. Com placar, o saldo de pontos usa a diferença digitada; placar igual conta como empate (meia vitória). "Sortear resultados" sorteia todos os jogos restantes pelas chances de cada um, com placar; a cada toque sai uma temporada diferente. Toque de novo no mesmo resultado para limpar. Jogos sem palpite ficam de fora. Para guardar os palpites e ver em qualquer aparelho, entre com um @ e um PIN de 4 números (criado na primeira vez, sem e-mail) no campo do Simulador; cada mudança é salva sozinha.</p>
    <p>"O que cada time precisa" e "Jogos que mais mexem": nas __NSIM__ temporadas sorteadas, separadas pelo resultado de cada jogo da semana, compara a chance de playoff de cada time quando o mandante vence e quando o visitante vence. "Garante vaga se vencer" quer dizer que o time foi aos playoffs em todas as temporadas sorteadas em que venceu (o modelo não testa todas as combinações possíveis, então é quase certo, não matemático).</p>
    <p>Classificação projetada: é a média das __NSIM__ temporadas. "Fim proj." mostra as vitórias em número cheio (média arredondada, com o total da liga fechando: vitórias somadas = derrotas somadas); o campeão de cada divisão é quem tem a maior média de vitórias na divisão, e os seeds seguem a ordem das médias (empate decidido pela chance de playoff). O vencedor mais provável de cada jogo aparece só como informação do jogo e nos botões de projeção do Simulador.</p>
    <p>Seeds dentro de cada temporada sorteada: os 4 campeões de divisão de cada conferência ficam com os seeds 1 a 4 e os 3 melhores restantes com 5 a 7; só o seed 1 folga na primeira rodada. O desempate segue a regra oficial da NFL (desde 11/12/2026): confronto direto, campanha na divisão, jogos comuns, campanha na conferência, força das vitórias (aproveitamento dos times derrotados), força da tabela (aproveitamento de todos os adversários) e saldo de pontos; só os critérios de ranking de pontos e touchdowns ficam de fora. Placar igual depois do tempo normal vira empate em 1 de cada 10 jogos (nos outros, a prorrogação decide).</p>
    <p>Playoffs: em cada uma das __NSIM__ temporadas, a chave é jogada com a força de cada time no fim da fase regular. Wild card: 2 x 7, 3 x 6 e 4 x 5, com o seed 1 de folga. Divisional: o seed 1 recebe o pior seed vivo e os outros dois se enfrentam. Final de conferência na casa do melhor seed. Super Bowl em campo neutro.</p>
    <p id="m-brier"></p>
    <p>Quarterback: se o relatório de lesões da ESPN indica que o QB titular (o líder de jardas passadas do time) está fora, o time perde 4 pontos de força naquele jogo (3 se ele for dúvida); se ele foi para a lista de lesionados, vale para todos os jogos seguintes. O efeito diminui com as semanas (até 30%), porque o saldo de pontos passa a mostrar o time com o reserva. O jogo afetado mostra o aviso.</p>
    <p>É uma estimativa estatística, não uma previsão: outras lesões, escalações e clima não entram no modelo.</p>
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
  const M = D.meta;
  const T = Object.fromEntries(D.tabela.map((r) => [r.time, r]));
  const times = D.tabela.map((r) => r.time).sort((a, b) => a.localeCompare(b));
  const wl = (w, l, t) => `${w}-${l}${t ? '-' + t : ''}`;
  const DIAS = { Mon: 'seg', Tue: 'ter', Wed: 'qua', Thu: 'qui', Fri: 'sex', Sat: 'sáb', Sun: 'dom' };
  const MESES = { Sep: 9, Oct: 10, Nov: 11, Dec: 12, Jan: 1 };
  const fmtQuando = (j) => {  // data e horário de Brasília (10/12/2026)
    const m = /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/.exec(j.inicio || '');
    if (!m) return fmtData(j.data);
    const dia = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'][new Date(+m[1], +m[2] - 1, +m[3]).getDay()];
    return `${dia} ${m[3]}/${m[2]} · ${m[4]}h${m[5] === '00' ? '' : m[5]} (Brasília)`;
  };
  const fmtData = (s) => { const p = (s || '').split(' '); return p.length === 3 ? `${DIAS[p[0]] || p[0]} ${String(p[2]).padStart(2, '0')}/${String(MESES[p[1]] || p[1]).padStart(2, '0')}` : s; };
  const fmtW = (x) => Number.isInteger(x) ? String(x) : x.toLocaleString('pt-BR');
  function el(tag, attrs, parent, text) {
    const e = tag === 'svg' || ['g','rect','line','path','text','circle','title'].includes(tag) ? document.createElementNS(NS, tag) : document.createElement(tag);
    for (const k in (attrs || {})) { if (k === 'style') e.setAttribute('style', attrs[k]); else e.setAttribute(k, attrs[k]); }
    if (text !== undefined) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }
  function selo(c) {
    const s = SELO[c] || [c.slice(0, 3).toUpperCase(), '#888', '#fff', '#333'];
    const sp = el('span', { class: 'badge', 'aria-hidden': 'true', title: c, style: `--pat:${s[1]};--tx:${s[2]};--in:${s[3]};--pat0:${s[4] || s[1]};--tx0:${s[2]};--sh:${s[3]}` }, null, s[0]);
    if (ESC[c]) {  // logo do time, sem borda (10/12/2026); se a imagem falhar, volta a sigla
      sp.classList.add('esc'); sp.textContent = ''; el('b', { class: 'sg' }, sp, s[0]);
      const im = el('img', { src: ESC[c], alt: '', loading: 'lazy', decoding: 'async' }, sp);
      im.onerror = () => { sp.classList.remove('esc'); sp.textContent = s[0]; };
    }
    // clicar no logo/selo filtra o time (10/12/2026); dentro de botões vale a ação do botão
    sp.addEventListener('click', (e) => { if (sp.closest('button, select, a')) return; e.stopPropagation(); const liga = st.time !== c; setTime(c); if (liga) window.scrollTo({ top: 0, behavior: 'smooth' }); });
    return sp;
  }
  // logos baixados pela automação (nfl/escudos/escudos.json)
  let ESC = {};
  try { fetch('escudos/escudos.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : {})).then((m) => { if (m && Object.keys(m).length) { ESC = m; render(); } }).catch(() => {}); } catch (e) {}
  function nome(parent, c, direita) {
    const w = el('span', { class: 'cl' }, parent);
    if (!direita) w.appendChild(selo(c));
    const nm = el('span', { class: 'nm' }, w);
    // no celular o nome quebra em duas linhas: cidade em cima, apelido embaixo, como na Champions (10/12/2026)
    const k = c.lastIndexOf(' ');
    if (k > 0) { el('span', { class: 'cid' }, nm, c.slice(0, k)); nm.appendChild(document.createTextNode(' ')); el('span', { class: 'ap' }, nm, c.slice(k + 1)); }
    else nm.textContent = c;
    if (direita) w.appendChild(selo(c));
    return parent;
  }
  const cel = (tr, c) => nome(el('td', { class: 'club' }, tr), c);
  function lista(parent, cs) { const w = el('div', { class: 'clist' }, parent); for (const c of cs) nome(w, c); return w; }


  // selo: miolo na cor principal com a sigla, anel na cor secundária (não é o logo oficial)
  const C = (sig, a, b, txt) => [sig, b, txt || '#fff', a, `linear-gradient(180deg,${a} 0 62%,${b} 62%)`];
  const SELO = {
    'Arizona Cardinals': C('ARI', '#97233F', '#000'), 'Atlanta Falcons': C('ATL', '#A71930', '#000'), 'Baltimore Ravens': C('BAL', '#241773', '#9E7C0C'),
    'Buffalo Bills': C('BUF', '#00338D', '#C60C30'), 'Carolina Panthers': C('CAR', '#0085CA', '#101820'), 'Chicago Bears': C('CHI', '#0B162A', '#C83803'),
    'Cincinnati Bengals': C('CIN', '#FB4F14', '#000'), 'Cleveland Browns': C('CLE', '#311D00', '#FF3C00'), 'Dallas Cowboys': C('DAL', '#003594', '#869397'),
    'Denver Broncos': C('DEN', '#FB4F14', '#002244'), 'Detroit Lions': C('DET', '#0076B6', '#B0B7BC'), 'Green Bay Packers': C('GB', '#203731', '#FFB612'),
    'Houston Texans': C('HOU', '#03202F', '#A71930'), 'Indianapolis Colts': C('IND', '#002C5F', '#A2AAAD'), 'Jacksonville Jaguars': C('JAX', '#006778', '#D7A22A'),
    'Kansas City Chiefs': C('KC', '#E31837', '#FFB81C'), 'Las Vegas Raiders': C('LV', '#000', '#A5ACAF'), 'Los Angeles Chargers': C('LAC', '#0080C6', '#FFC20E'),
    'Los Angeles Rams': C('LAR', '#003594', '#FFA300'), 'Miami Dolphins': C('MIA', '#008E97', '#FC4C02'), 'Minnesota Vikings': C('MIN', '#4F2683', '#FFC62F'),
    'New England Patriots': C('NE', '#002244', '#C60C30'), 'New Orleans Saints': C('NO', '#101820', '#D3BC8D'), 'New York Giants': C('NYG', '#0B2265', '#A71930'),
    'New York Jets': C('NYJ', '#125740', '#fff'), 'Philadelphia Eagles': C('PHI', '#004C54', '#A5ACAF'), 'Pittsburgh Steelers': C('PIT', '#101820', '#FFB612'),
    'San Francisco 49ers': C('SF', '#AA0000', '#B3995D'), 'Seattle Seahawks': C('SEA', '#002244', '#69BE28'), 'Tampa Bay Buccaneers': C('TB', '#D50A0A', '#34302B'),
    'Tennessee Titans': C('TEN', '#0C2340', '#4B92DB'), 'Washington Commanders': C('WSH', '#5A1414', '#FFB612')
  };

  // ---- filtros
  for (const c of times) el('option', { value: c }, $('f-time'), c);
  const semanas = [...new Set(D.jogos.map((j) => j.semana))];
  for (const w of semanas) el('option', { value: String(w) }, $('f-rod'), 'Semana ' + w);
  const semPadrao = semanas.length ? String(semanas.find((w) => D.jogos.filter((j) => j.semana === w).length > 2) ?? semanas[0]) : '';
  if (!semanas.length) $('f-rod').closest('label').hidden = true;
  st.rod = semPadrao;
  const slug = (c) => c.toLowerCase().replace(/[^a-z0-9]+/g, '-');
  function lerHash() { const h = decodeURIComponent(location.hash.slice(1)); if (h.startsWith('p=')) return; st.time = times.find((x) => slug(x) === h) || ''; }
  try { lerHash(); } catch (e) {}
  $('f-time').onchange = () => { st.time = $('f-time').value; try { history.replaceState(null, '', st.time ? '#' + slug(st.time) : location.pathname + location.search); } catch (e) {} render(); };
  $('f-rod').onchange = () => { st.rod = $('f-rod').value; render(); };
  $('f-reset').onclick = () => { st.time = ''; st.rod = ''; try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {} render(); };
  window.addEventListener('hashchange', () => { lerHash(); render(); });
  const setTime = (c) => { st.time = st.time === c ? '' : c; $('f-time').value = st.time; $('f-time').onchange(); };

  $('base-txt').textContent = `Base: classificação de ${M.data_base}, até a semana ${M.semana_base.replace('ª', '')}${M.nota ? ' (' + M.nota + ')' : ''}. Cada um dos ${D.jogos.length} jogos restantes foi sorteado ${ptn(M.N)} vezes, semana a semana. Fonte: ${M.fonte}.${M.n_linhas ? ' Linhas de aposta: ' + M.linhas_fonte + '.' : ''} Atualizado em ${M.gerado} (Brasília).`;
  $('base-sum').textContent = `Atualizado em ${M.gerado.replace(/ (\d\d):(\d\d)$/, ' às $1h$2')} · semana ${String(M.semana_base).replace('ª', '').split(' ')[0]}`;

  try {
    const bt = $('base-txt'); bt.title = 'Toque para ver o texto todo'; bt.onclick = () => bt.classList.toggle('aberto');
    const poeDicas = () => document.querySelectorAll('.tbl-wrap').forEach((w) => {
      const tem = w.previousElementSibling && w.previousElementSibling.classList.contains('dica-arraste');
      if (w.scrollWidth > w.clientWidth + 4 && !tem) { const p = document.createElement('p'); p.className = 'dica-arraste'; p.textContent = 'Arraste a tabela para o lado para ver todas as colunas →'; w.before(p); }
    });
    poeDicas(); new MutationObserver(poeDicas).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['hidden', 'class', 'style'] }); window.addEventListener('resize', poeDicas);
  } catch (e) {}
  $('m1').textContent = `Modelo ${M.versao}. São sorteadas ${ptn(M.N)} temporadas completas, semana a semana; dentro de cada uma, a força dos times é atualizada antes da semana seguinte. A chance de cada jogo é a fração das temporadas em que cada time venceu.`;
  $('m-mercado').textContent = M.n_linhas ? `Mercado: nos ${M.n_linhas} jogos com linha de aposta publicada (próxima semana e o Monday Night pendente), a margem esperada é ${Math.round(100 - 100 * (M.peso_mercado ?? 0.5))}% do modelo e ${Math.round(100 * (M.peso_mercado ?? 0.5))}% do spread do mandante com o sinal trocado. Esse peso é ajustado sozinho: a cada jogo disputado, o modelo compara quem acertou mais (o próprio modelo ou a linha) e move o peso aos poucos, entre 25% e 85% (começou em 50%). Fonte das linhas: ${M.linhas_fonte}. Semanas sem linha publicada usam só o modelo.` : 'Mercado: nenhuma linha de aposta registrada nesta atualização; todos os jogos usam só o modelo.';
  $('m-brier').textContent = M.brier_n ? `Acerto do modelo até agora: ${ptn(M.brier_n)} jogos, Brier ${M.brier.toLocaleString('pt-BR', { minimumFractionDigits: 3 })} (quanto menor, melhor; chutar 50% para tudo dá 0,25).` : `Acerto do modelo até agora: 0 jogos avaliados. As chances dos ${ptn(M.n_gravadas)} jogos da próxima rodada foram gravadas antes de serem disputados (a partir de 23/11/2026); o Brier (quanto menor, melhor; chutar 50% para tudo dá 0,25) aparece quando houver resultados.`;
  { const CM = M.mercado || {}; if (CM.n) $('m-brier').textContent += ` Modelo x linha (${ptn(CM.n)} jogos com linha já disputados): só o modelo teria Brier ${CM.brier_modelo.toLocaleString('pt-BR', { minimumFractionDigits: 3 })}, só a linha ${CM.brier_mercado.toLocaleString('pt-BR', { minimumFractionDigits: 3 })} e a melhor mistura ${CM.brier_mistura.toLocaleString('pt-BR', { minimumFractionDigits: 3 })}.`; }
  if (M.fim_regular) {                     // v7: temporada regular encerrada -> abre nos playoffs
    $('titulo').textContent = 'NFL: Playoffs'; $('eyebrow').textContent = `NFL 2026 · playoffs · ${ptn(M.N)} simulações da chave`;
  }
  /* linhas-txt removido com a seção Jogos que faltam (09/12/2026) */

  const CHIP = { 'Seed 1 quase certo': 'camp', 'Playoff quase certo': 'camp', 'Praticamente fora': 'reb', 'Divisão': 'tit', 'Wild card': 'g6' };
  const chip = (p, txt) => el('span', { class: 'chip ' + (CHIP[txt] ?? '') }, p, txt);

  // ---- cartões
  function cards() {
    const box = $('cards'); box.replaceChildren();
    const card = (cls, lbl, big, small) => { const c = el('div', { class: 'card ' + cls }, box); el('div', { class: 'lbl' }, c, lbl); if (big !== null) el('div', { class: 'big' }, c, big); if (small) el('div', { class: 'small' }, c, small); return c; };
    if (!st.time) {
      for (const cf of ['AFC', 'NFC']) {
        const top = D.tabela.filter((r) => r.conf === cf).sort((a, b) => b.prob_seed1 - a.prob_seed1)[0];
        const c = card('gold', `Favorito ao seed 1 da ${cf}`, null, `${pct(top.prob_seed1)} de chance · hoje ${wl(top.W, top.L, top.T)}`);
        const bg = el('div', { class: 'big' }); nome(bg, top.time); c.insertBefore(bg, c.lastChild);
      }
    } else {
      const r = T[st.time];
      card(r.seed_final === 1 ? 'gold' : '', 'Hoje → fim (projeção)', `${wl(r.W, r.L, r.T)} → ${wl(r.W_final, r.L_final, r.T_final)}`, r.seed_final ? `Seed ${r.seed_final} projetado` : 'Fora dos playoffs na projeção');
      const c2 = card('', 'Briga por', null, null); const d2 = el('div', { class: 'clist' }, c2); nome(d2, st.time); chip(d2, r.briga);
      card('blue', 'Chance de playoff', pct(r.prob_playoff), `Projeção: ${r.W_final} vitórias`);
      card('', 'Chance de vencer a divisão', pct(r.prob_div), r.div);
      card('gold', 'Chance de seed 1', pct(r.prob_seed1), 'Folga na 1ª rodada dos playoffs');
      const x = (D.precisa || {})[st.time];
      if (x) card('blue', `Semana ${x.semana}: ${x.casa ? 'vs' : '@'} ${x.adv.split(' ').slice(-1)[0]}`, `${pct(x.po_vence)} / ${pct(x.po_perde)}`, 'Chance de playoff vencendo / perdendo');
    }
  }

  function seedBox(parent, cf, rows, titulo) {
    const sec = el('section', { class: 'panel' }, parent); el('h2', {}, sec, titulo);
    const ul = el('ul', { class: 'seedlist' }, sec);
    for (const r of rows) {
      const li = el('li', {}, ul); el('span', { class: 'sn' }, li, r.seed);
      const n = el('span', { class: 'info' }, li); nome(n, r.time);
      el('small', { class: r.seed === 1 && /folga/.test(r.extra) ? 'bye' : '' }, n, r.extra);
      const ds = el('span', { class: 'dest' }, li, r.dest || ''); if (r.destLbl) el('small', {}, ds, r.destLbl);
      li.style.cursor = 'pointer'; li.addEventListener('click', () => setTime(r.time));
      if (st.time === r.time) li.style.background = 'var(--sel)';
    }
  }
  function seedsProj() {
    const box = $('seeds'); box.replaceChildren();
    for (const cf of ['AFC', 'NFC']) {
      const rows = D.tabela.filter((r) => r.conf === cf && r.seed_final).sort((a, b) => a.seed_final - b.seed_final)
        .map((r) => ({ seed: r.seed_final, time: r.time, extra: (r.seed_final === 1 ? 'folga · ' : '') + `fim proj. ${wl(r.W_final, r.L_final, r.T_final)}`, dest: pct(r.prob_playoff), destLbl: 'playoff' }));
      seedBox(box, cf, rows, `Playoffs projetados: ${cf}`);
    }
  }

  function confTables() {
    const box = $('confs'); box.replaceChildren();
    for (const cf of ['AFC', 'NFC']) {
      const sec = el('section', { class: 'panel' }, box); el('h2', {}, sec, cf);
      const wrap = el('div', { class: 'tbl-wrap' }, sec); const tb = el('table', { class: 'nfl-tbl' }, wrap);
      const hr = el('tr', {}, el('thead', {}, tb));
      ['Time', 'V-D', 'Dif', 'Div', 'Conf', 'Seq.', 'Briga por', 'Fim proj.', 'Playoff', 'Divisão', 'Seed 1'].forEach((h, i) => el('th', { class: i === 0 || i === 6 ? 'l' : '' }, hr, h));
      const body = el('tbody', {}, tb);
      for (const dv of D.divs.filter((x) => x.startsWith(cf))) {
        const h = el('tr', { class: 'divhead' }, body); el('td', { colspan: '11' }, h, dv);
        const rows = D.tabela.filter((r) => r.div === dv).sort((a, b) => (b.W + b.T / 2) / Math.max(1, b.W + b.L + b.T) - (a.W + a.T / 2) / Math.max(1, a.W + a.L + a.T) || (b.PF - b.PA) - (a.PF - a.PA));
        for (const r of rows) {
          const tr = el('tr', { class: (r.campeao_final ? 'dc' : r.seed_final ? 'sd' : '') + (st.time === r.time ? ' sel' : '') }, body);
          cel(tr, r.time); el('td', { class: 'strong' }, tr, wl(r.W, r.L, r.T)); const dif = r.PF - r.PA; el('td', {}, tr, dif > 0 ? '+' + dif : dif);
          el('td', { class: 'muted' }, tr, r.div_rec); el('td', { class: 'muted' }, tr, r.conf_rec); el('td', { class: 'muted' }, tr, r.strk);
          chip(el('td', { class: 'l' }, tr), r.briga);
          el('td', {}, tr, wl(r.W_final, r.L_final, r.T_final) + (r.seed_final ? ` · ${r.seed_final}º` : ''));
          el('td', {}, tr, pct(r.prob_playoff)); el('td', {}, tr, pct(r.prob_div)); el('td', {}, tr, pct(r.prob_seed1));
          tr.addEventListener('click', () => setTime(r.time));
        }
      }
    }
  }

  function jogos() {
    const box = $('jogos'); box.replaceChildren();
    const lista = D.jogos.filter((j) => (!st.rod || String(j.semana) === st.rod) && (!st.time || j.mandante === st.time || j.visitante === st.time));
    $('t-jogos').textContent = st.time ? `Jogos que faltam: ${st.time}` : 'Jogos que faltam';
    if (!lista.length) { el('p', { class: 'empty' }, box, 'Nenhum jogo restante para este filtro.'); return; }
    let w = null;
    for (const j of lista) {
      if (j.semana !== w) { w = j.semana; el('h3', {}, box, `Semana ${w}`); }
      const me = st.time && (j.mandante === st.time || j.visitante === st.time);
      const row = el('div', { class: 'jrow' + (me ? ' me' : '') }, box);
      const a = el('div', { class: 'side' + (j.vencedor === j.visitante ? ' w' : '') }, row); nome(a, j.visitante); chip(a, T[j.visitante].briga);
      const mid = el('div', { class: 'mid' }, row);
      el('div', { class: 'sc' }, mid, '@'); el('div', { class: 'cnt' }, mid, fmtData(j.data));
      const b = el('div', { class: 'bar', role: 'img', 'aria-label': `Visitante ${Math.round(j.p_visitante)}%, mandante ${Math.round(j.p_mandante)}%` }, mid);
      el('i', { class: 'bv', style: `width:${j.p_visitante}%` }, b, j.p_visitante >= 12 ? Math.round(j.p_visitante) + '%' : '');
      el('i', { class: 'bm', style: `width:${j.p_mandante}%` }, b, j.p_mandante >= 12 ? Math.round(j.p_mandante) + '%' : '');
      const h = el('div', { class: 'side r' + (j.vencedor === j.mandante ? ' w' : '') }, row); nome(h, j.mandante, true); chip(h, T[j.mandante].briga);
      const info = el('div', { class: 'h2h' }, row);
      for (const q of (j.qb || [])) el('span', { class: 'chip riv' }, info, q);
      if (j.rival) el('span', { class: 'chip hist' }, info, 'Rivalidade histórica: ' + j.rival);
      else if (j.divisional) el('span', { class: 'chip riv' }, info, 'Jogo de divisão');
      const nf = (x) => Math.abs(x).toLocaleString('pt-BR');
      const fav = (x) => x > 0 ? j.mandante : j.visitante;
      const lt = j.spread === null || j.spread === undefined ? '' : ` Linha: ${j.spread === 0 ? 'pick\'em' : (j.spread < 0 ? j.mandante : j.visitante) + ' −' + nf(j.spread)} (${j.fonte_linha}); modelo sozinho: ${fav(j.margem_modelo)} por ${nf(j.margem_modelo)}.`;
      el('span', {}, info, `${ptn(M.N)} sorteios: ${ptn(j.sim_vit_visitante)} vitórias do ${j.visitante} · ${ptn(j.sim_vit_mandante)} do ${j.mandante}. Margem esperada: ${fav(j.margem)} por ${nf(j.margem)} pontos.${lt}`);
    }
  }

  // ---- abas
  let aba = 'proj';
  try { const a0 = localStorage.getItem(M.fim_regular ? 'nfl-aba-po' : 'nfl-aba'); aba = M.fim_regular ? (a0 === 'proj' ? 'proj' : 'po') : (['sim', 'po'].includes(a0) ? a0 : 'proj'); } catch (e) { if (M.fim_regular) aba = 'po'; }
  function setAba(a) {
    aba = a; try { localStorage.setItem(M.fim_regular ? 'nfl-aba-po' : 'nfl-aba', a); } catch (e) {}
    for (const k of ['proj', 'sim', 'po']) { $('v-' + k).hidden = k !== a; $('tab-' + k).setAttribute('aria-selected', String(k === a)); }
    document.body.classList.toggle('aba-sim', a === 'sim');
    render();
  }
  for (const k of ['proj', 'sim', 'po']) $('tab-' + k).addEventListener('click', () => setAba(k));

  // ---- simulador
  const SKEY = 'nfl-sim:2026';   // fixa (14/12/2026): o palpite não some a cada atualização
  const gid = (j) => j.semana + '|' + j.visitante + '|' + j.mandante;
  let sim = {};
  try { sim = JSON.parse(localStorage.getItem(SKEY) || '{}') || {}; } catch (e) { sim = {}; }
  const salvar = () => { try { localStorage.setItem(SKEY, JSON.stringify(sim)); } catch (e) {} };
  // palpite de cada jogo (11/12/2026): nome do vencedor, 'EMPATE' ou placar {v: pontos do visitante, m: do mandante}
  const EMP = 'EMPATE';
  const res = (j) => {
    const x = sim[gid(j)]; if (!x) return null;
    if (typeof x === 'object') {
      const v = Number(x.v), m = Number(x.m);
      if (!Number.isInteger(v) || !Number.isInteger(m) || v < 0 || m < 0) return null;
      return { w: v > m ? j.visitante : m > v ? j.mandante : EMP, pv: v, pm: m };
    }
    return x === EMP || x === j.mandante || x === j.visitante ? { w: x } : null;
  };
  // placar projetado (visitante x mandante) e placar sugerido ao clicar num resultado, como na Champions (11/12/2026)
  const proj = (j) => (j.placar_projetado || '').split('x').map(Number);
  function placarDe(j, r) {
    const pj = proj(j); if (pj.length !== 2 || pj.some(isNaN)) return null;
    const [pv, pm] = pj, alto = Math.max(pv, pm), baixo = Math.min(pv, pm);
    if (r === EMP) { const e = Math.round((pv + pm) / 2); return { v: e, m: e }; }
    if (r === j.vencedor) return { v: pv, m: pm };
    const perde = Math.max(0, alto - 3);  // zebra: vence pelo placar maior, por 3 pontos (um field goal)
    return r === j.visitante ? { v: alto, m: perde } : { v: perde, m: alto };
  }
  const preenche = (j, r) => placarDe(j, r) || r;
  $('sim-fill-empty').onclick = () => { for (const j of D.jogos) if (!res(j)) sim[gid(j)] = preenche(j, j.vencedor); salvar(); simJogos(); simTabela(); };
  // Sorteio: vencedor de cada jogo pelas chances da simulação; cada clique sorteia de novo.
  // Sorteio com placar: margem ~ Normal(margem esperada, desvio do modelo) com o sinal do vencedor sorteado; total perto do projetado.
  const normal = () => { let u = 0, v = 0; while (!u) u = Math.random(); while (!v) v = Math.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); };
  function sorteiaPlacar(j) {
    const u = Math.random() * (j.p_mandante + j.p_visitante + (j.p_empate || 0));
    if (u >= j.p_mandante + j.p_visitante) { const e = placarDe(j, EMP); return e || EMP; }
    const vm = u < j.p_mandante;
    const pj = proj(j); if (pj.length !== 2 || pj.some(isNaN)) return vm ? j.mandante : j.visitante;
    let d = 0; for (let t = 0; t < 200; t++) { d = Math.round(j.margem + normal() * M.sd); if (vm ? d > 0 : d < 0) break; }
    if (vm ? d <= 0 : d >= 0) d = vm ? 3 : -3;
    const tot = Math.max(Math.abs(d), Math.round(pj[0] + pj[1] + normal() * 8));
    const pm = Math.round((tot + d) / 2), pv = pm - d;
    return pv < 0 ? { v: 0, m: d } : { v: pv, m: pm };
  }
  $('sim-fill-all').onclick = () => { for (const j of D.jogos) sim[gid(j)] = sorteiaPlacar(j); salvar(); simJogos(); simTabela(); };
  $('sim-clear').onclick = () => { sim = {}; salvar(); simJogos(); simTabela(); };
  const divOf = Object.fromEntries(D.tabela.map((r) => [r.time, r.div]));
  const parse = (s) => s.split('-').map(Number).concat([0, 0, 0]).slice(0, 3);
  // desempate oficial da NFL (11/12/2026), mesma regra do simula.py: confronto direto, divisão, jogos comuns,
  // conferência, força das vitórias, força da tabela, saldo de pontos e sorteio (fixo por time)
  function desempate(m, jogosFeitos) {
    const ts = Object.keys(m); const H = {}, G = {};
    for (const t of ts) { H[t] = {}; G[t] = {}; }
    for (const [a, b, wh] of jogosFeitos) {
      if (!H[a] || !H[b]) continue;
      H[a][b] = (H[a][b] || 0) + wh; H[b][a] = (H[b][a] || 0) + 2 - wh; G[a][b] = (G[a][b] || 0) + 1; G[b][a] = (G[b][a] || 0) + 1;
    }
    const hw = (a, b) => H[a][b] || 0, hg = (a, b) => G[a][b] || 0;
    const pc = (w2, g) => g ? w2 / (2 * g) : 0.5;
    const w2 = (t) => 2 * m[t].W + m[t].T, gg = (t) => m[t].W + m[t].L + m[t].T;
    const wp = (t) => pc(w2(t), gg(t));
    const sorteio = (t) => { let h = 7; for (const ch of t + M.data_base) h = (h * 31 + ch.charCodeAt(0)) % 100003; return h; };
    function passos(grupo, tipo) {
      const n = grupo.length;
      const h2h = (t) => {
        if (tipo === 'div' || n === 2) {
          let w = 0, g = 0; for (const o of grupo) if (o !== t) { w += hw(t, o); g += hg(t, o); }
          if (tipo === 'wc' && n === 2 && !g) return 0; return pc(w, g);
        }
        const outros = grupo.filter((o) => o !== t);
        if (outros.every((o) => hg(t, o) > 0)) {
          if (outros.every((o) => hw(t, o) === 2 * hg(t, o))) return 1;
          if (outros.every((o) => hw(t, o) === 0)) return -1;
        }
        return 0;
      };
      let ops = null;
      for (const x of grupo) { const s = new Set(ts.filter((o) => hg(x, o) > 0 && !grupo.includes(o))); ops = ops === null ? s : new Set([...ops].filter((o) => s.has(o))); }
      const comuns = (t) => {
        if (tipo === 'wc' && Math.min(...grupo.map((x) => [...ops].reduce((a, o) => a + hg(x, o), 0))) < 4) return 0;
        let w = 0, g = 0; for (const o of ops) { w += hw(t, o); g += hg(t, o); } return pc(w, g);
      };
      const forca = (t, vit) => { let w = 0, g = 0; for (const o of ts) { const k = vit ? hw(t, o) : hg(t, o); if (k) { w += k * w2(o); g += k * gg(o); } } return g ? w / (2 * g) : 0; };
      const dv = (t) => m[t].DG ? m[t].DW / m[t].DG : 0.5, cf = (t) => m[t].CG ? m[t].CW / m[t].CG : 0.5;
      const sov = (t) => forca(t, true), sos = (t) => forca(t, false), sal = (t) => m[t].PD;
      return tipo === 'div' ? [h2h, dv, comuns, cf, sov, sos, sal, sorteio] : [h2h, cf, comuns, sov, sos, sal, sorteio];
    }
    function quebra(grupo, tipo) {
      while (grupo.length > 1) {
        const dvs = new Set(grupo.map((t) => m[t].div));
        if (tipo === 'wc' && dvs.size < grupo.length) {
          const por = {}; for (const t of grupo) (por[m[t].div] = por[m[t].div] || []).push(t);
          const novo = Object.values(por).map((l) => l.length > 1 ? ordem(l, 'div')[0] : l[0]);
          if (novo.length === 1) return novo[0];
          if (novo.length < grupo.length) { grupo = novo; continue; }
        }
        const tp = dvs.size === 1 ? 'div' : tipo; let mudou = false;
        for (const f of passos(grupo, tp)) {
          const v = grupo.map(f); const mx = Math.max(...v); const novo = grupo.filter((t, i) => v[i] >= mx - 1e-12);
          if (novo.length < grupo.length) { grupo = novo; mudou = true; break; }
        }
        if (!mudou) return grupo[0];
      }
      return grupo[0];
    }
    function ordem(lst, tipo) {
      const rest = lst.slice(), out = [];
      while (rest.length) {
        const mx = Math.max(...rest.map(wp)); const grupo = rest.filter((t) => wp(t) >= mx - 1e-12);
        const b = grupo.length === 1 ? grupo[0] : quebra(grupo, tipo);
        out.push(b); rest.splice(rest.indexOf(b), 1);
      }
      return out;
    }
    return { ordem };
  }
  function calcSim() {
    const m = {}; const feitos = (D.feitos || []).slice();
    for (const r of D.tabela) { const dr = parse(r.div_rec), cr = parse(r.conf_rec); m[r.time] = { time: r.time, div: r.div, conf: r.conf, W: r.W, L: r.L, T: r.T, PD: r.PF - r.PA, DW: dr[0] + dr[2] / 2, DG: dr[0] + dr[1] + dr[2], CW: cr[0] + cr[2] / 2, CG: cr[0] + cr[1] + cr[2] }; }
    for (const j of D.jogos) {
      const r = res(j); if (!r) continue;
      feitos.push([j.mandante, j.visitante, r.w === EMP ? 1 : r.w === j.mandante ? 2 : 0]);
      const dv = divOf[j.mandante] === divOf[j.visitante], cf = divOf[j.mandante].slice(0, 3) === divOf[j.visitante].slice(0, 3);
      if (r.w === EMP) {  // empate: meia vitória para cada um, também na divisão e na conferência
        for (const x of [m[j.mandante], m[j.visitante]]) { x.T++; if (dv) { x.DW += 0.5; x.DG++; } if (cf) { x.CW += 0.5; x.CG++; } }
        continue;
      }
      const w = m[r.w], l = m[r.w === j.mandante ? j.visitante : j.mandante];
      const mg = r.pv !== undefined ? Math.abs(r.pm - r.pv) : Math.max(1, Math.round(Math.abs(j.margem)));
      w.W++; l.L++; w.PD += mg; l.PD -= mg;
      if (dv) { w.DW++; w.DG++; l.DG++; }
      if (cf) { w.CW++; w.CG++; l.CG++; }
    }
    const out = {}; const O = desempate(m, feitos);
    for (const cf of ['AFC', 'NFC']) {
      const ds = D.divs.filter((x) => x.startsWith(cf)).map((dv) => Object.keys(m).filter((t) => m[t].div === dv));
      const champs = ds.map((d) => O.ordem(d, 'div')[0]);
      const rest = ds.flat().filter((t) => !champs.includes(t));
      const ord = O.ordem(champs, 'wc').concat(O.ordem(rest, 'wc'));
      out[cf] = ord.map((t, i) => ({ ...m[t], seed: i < 7 ? i + 1 : 0, campeao: i < 4 }));
    }
    return out;
  }
  function simTabela() {
    const n = D.jogos.filter((j) => res(j)).length;
    $('sim-count').textContent = `${n} de ${D.jogos.length} jogos preenchidos`;
    const t = calcSim(); const box = $('sim-seeds'); box.replaceChildren();
    for (const cf of ['AFC', 'NFC']) {
      seedBox(box, cf, t[cf].filter((r) => r.seed).map((r) => ({ seed: r.seed, time: r.time, extra: (r.seed === 1 ? 'folga · ' : '') + (r.campeao ? 'campeão de divisão' : 'wild card'), dest: wl(r.W, r.L, r.T) })), `Seus playoffs: ${cf}`);
      const fora = t[cf].filter((r) => !r.seed).slice(0, 3);
      const p = el('p', { class: 'sub' }, box.lastChild, 'Primeiros de fora: ' + fora.map((r) => `${r.time} (${wl(r.W, r.L, r.T)})`).join(', '));
    }
    // barra fixa no celular: os 7 seeds de cada conferência (e o time filtrado)
    const bar = $('sim-bar'); bar.replaceChildren();
    for (const cf of ['AFC', 'NFC']) {
      const ln = el('div', { class: 'ln' }, bar); el('b', {}, ln, cf);
      t[cf].filter((r) => r.seed).forEach((r) => { if (r.seed === 5) el('i', { class: 'sep' }, ln); el('span', { class: 'n' }, ln, r.seed); ln.appendChild(selo(r.time)); });
    }
    if (st.time) {
      const r = Object.values(t).flat().find((x) => x.time === st.time);
      el('div', { class: 'me' }, bar, r ? `${st.time}: ${wl(r.W, r.L, r.T)} · ${r.seed ? r.seed + 'º seed' : 'fora dos playoffs'}` : st.time);
    }
    bar.onclick = () => $('sim-seeds').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  function simJogos() {
    const box = $('sim-games'); box.replaceChildren();
    const lista = D.jogos.filter((j) => (!st.rod || String(j.semana) === st.rod) && (!st.time || j.mandante === st.time || j.visitante === st.time))
      .slice().sort((a, b) => a.semana - b.semana || String(a.inicio || '').localeCompare(String(b.inicio || '')));
    if (!lista.length) { el('p', { class: 'empty' }, box, 'Nenhum jogo restante para este filtro.'); return; }
    let w = null, q0 = null;
    for (const j of lista) {
      if (j.semana !== w) { w = j.semana; q0 = null; el('h3', {}, box, `Semana ${w}`); }
      const qd = fmtQuando(j); if (qd !== q0) { q0 = qd; el('div', { class: 'slot' }, box, qd); }
      const id = gid(j);
      const card = el('div', { class: 'game g2' + (res(j) ? ' done' : '') + (st.time && (j.mandante === st.time || j.visitante === st.time) ? ' me' : '') }, box);
      const row = el('div', { class: 'grow' }, card); const bts = {};
      const botao = (tm, p, lado) => {
        const b = el('button', { type: 'button', class: 'tb ' + lado, 'aria-pressed': 'false', title: tm + ' vence (toque de novo para limpar)' }, row);
        b.appendChild(selo(tm)); const tx = el('span', { class: 'tx' }, b); el('b', {}, tx, tm.split(' ').slice(-1)[0]); el('span', {}, tx, pct(p));
        bts[tm] = b; return b;
      };
      botao(j.visitante, j.p_visitante, 'v');
      const sc = el('span', { class: 'score' }, row);
      const ent = (tm) => el('input', { type: 'number', inputmode: 'numeric', min: '0', max: '99', step: '1', placeholder: '–', 'aria-label': 'Pontos do ' + tm, title: 'Placar (opcional)' }, sc);
      const iv = ent(j.visitante); el('span', { class: 'at' }, sc, '@'); const im = ent(j.mandante);
      botao(j.mandante, j.p_mandante, 'm');
      const r2 = el('div', { class: 'grow2' }, card);
      const be = el('button', { type: 'button', class: 'te', 'aria-pressed': 'false', title: 'Empate (toque de novo para limpar)' }, r2, `Empate ${pct(j.p_empate || 0)}`); bts[EMP] = be;
      el('span', { class: 'hint' }, r2, (j.rival ? 'Rivalidade histórica · ' : j.divisional ? 'Divisão · ' : '') + 'proj. ' + j.vencedor.split(' ').slice(-1)[0] + (j.placar_projetado ? ' ' + j.placar_projetado.replace('x', '–') : '') + (j.qb_fora ? ' · QB fora: ' + j.qb_fora : ''));
      const marca = () => {
        const r = res(j);
        for (const k in bts) bts[k].setAttribute('aria-pressed', String(!!r && r.w === k));
        card.classList.toggle('done', !!r); card.classList.toggle('placar', !!r && r.pv !== undefined);
      };
      const enche = () => { const x = sim[id]; const o = x && typeof x === 'object'; iv.value = o ? x.v : ''; im.value = o ? x.m : ''; };
      const digita = () => {
        const v = iv.value.trim(), m = im.value.trim();
        if (v !== '' && m !== '') sim[id] = { v: Math.max(0, Math.round(+v)), m: Math.max(0, Math.round(+m)) };
        else if (sim[id] && typeof sim[id] === 'object') delete sim[id];
        salvar(); marca(); simTabela();
      };
      iv.addEventListener('input', digita); im.addEventListener('input', digita);
      for (const tm in bts) bts[tm].addEventListener('click', () => { const r = res(j); if (r && r.w === tm) delete sim[id]; else sim[id] = preenche(j, tm); salvar(); enche(); marca(); simTabela(); });
      enche(); marca();
    }
  }

  // ---- compartilhar o palpite por link (11/12/2026): #p=SEMANA+SIGLAS:resultado,...
  const sig = (c) => (SELO[c] ? SELO[c][0] : c.slice(0, 3).toUpperCase());
  const chaveCurta = (j) => j.semana + sig(j.visitante) + sig(j.mandante);
  function codifica() {
    const p = [];
    for (const j of D.jogos) {
      const x = sim[gid(j)]; if (!res(j)) continue;
      p.push(chaveCurta(j) + ':' + (typeof x === 'object' ? x.v + '-' + x.m : x === EMP ? 'e' : x === j.mandante ? 'm' : 'v'));
    }
    return p.join(',');
  }
  function decodifica(txt) {
    const mapa = Object.fromEntries(D.jogos.map((j) => [chaveCurta(j), j])); const out = {}; let n = 0;
    for (const par of txt.split(',')) {
      const [k, v] = par.split(':'); const j = mapa[k]; if (!j || !v) continue;
      const m = /^(\d+)-(\d+)$/.exec(v);
      out[gid(j)] = m ? { v: +m[1], m: +m[2] } : v === 'e' ? EMP : v === 'm' ? j.mandante : j.visitante; n++;
    }
    return [out, n];
  }
  $('sim-share').onclick = () => {
    const url = location.origin + location.pathname + '#p=' + encodeURIComponent(codifica());
    const ok = () => { $('sim-share').textContent = 'Link copiado!'; setTimeout(() => { $('sim-share').textContent = 'Copiar link do palpite'; }, 2500); };
    if (navigator.share && matchMedia('(max-width:600px)').matches) navigator.share({ title: 'Meu palpite da NFL', url }).catch(() => {});
    else if (navigator.clipboard) navigator.clipboard.writeText(url).then(ok, () => prompt('Copie o link:', url)); else prompt('Copie o link:', url);
  };
  try {
    const h = location.hash.slice(1);
    if (h.startsWith('p=')) {
      const [rec, n] = decodifica(decodeURIComponent(h.slice(2)));
      if (n) {
        const box = $('share-in'); box.hidden = false;
        el('span', {}, box, `Você abriu um palpite compartilhado com ${n} jogo${n > 1 ? 's' : ''} preenchido${n > 1 ? 's' : ''}.`);
        const usa = el('button', { type: 'button', class: 'btn pri' }, box, 'Usar este palpite');
        const ign = el('button', { type: 'button', class: 'btn' }, box, 'Ignorar');
        const limpaHash = () => { try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {} box.hidden = true; };
        usa.onclick = () => { sim = rec; salvar(); limpaHash(); simJogos(); simTabela(); };
        ign.onclick = limpaHash;
        try { localStorage.setItem('nfl-aba', 'sim'); } catch (e) {}
        aba = 'sim';
      }
    }
  } catch (e) {}

  // ---- playoffs
  const RT = Object.fromEntries(D.tabela.map((r) => [r.time, r.rating]));
  const HFA = M.hfa, SDV = M.sd;
  const erf = (x) => { const t = 1 / (1 + 0.3275911 * Math.abs(x)); const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x); return x >= 0 ? y : -y; };
  const Phi = (z) => 0.5 * (1 + erf(z / Math.SQRT2));
  const pVence = (h, a, neutro) => Phi((RT[h] - RT[a] + (neutro ? 0 : HFA)) / SDV);
  const PKEY = 'nfl-po:2026';
  let picksP = {}; try { picksP = JSON.parse(localStorage.getItem(PKEY) || '{}') || {}; } catch (e) {}
  const salvaP = () => { try { localStorage.setItem(PKEY, JSON.stringify(picksP)); } catch (e) {} };
  let poModo = null;                       // 'proj' = completa vazios com o favorito; 'sorteio' = sorteia tudo
  $('po-clear').onclick = () => { picksP = {}; salvaP(); poRender(); };
  $('po-fill-empty').onclick = () => { poModo = 'proj'; poRender(); };
  $('po-sorteia').onclick = () => { picksP = {}; poModo = 'sorteio'; poRender(); };
  const POJ = D.po_jogos || [];
  const poReal = (x, y) => POJ.find((g) => (g.mandante === x && g.visitante === y) || (g.mandante === y && g.visitante === x));
  function poJogos() {
    const box = $('po-jogos'); box.replaceChildren();
    const lista = POJ.filter((j) => !st.time || j.mandante === st.time || j.visitante === st.time);
    $('p-po-jogos').hidden = !lista.length;
    let w = null;
    for (const j of lista) {
      if (j.rodada !== w) { w = j.rodada; el('h3', {}, box, w); }
      const row = el('div', { class: 'jrow' }, box);
      const a = el('div', { class: 'side' + (j.pm != null && j.pv > j.pm ? ' w' : '') }, row); nome(a, j.visitante);
      const mid = el('div', { class: 'mid' }, row);
      if (j.pm != null) { el('div', { class: 'sc' }, mid, `${j.pv} x ${j.pm}`); el('div', { class: 'cnt' }, mid, j.provisorio ? 'provisório (aguardando a 2ª fonte)' : 'final'); }
      else {
        el('div', { class: 'sc' }, mid, '@'); el('div', { class: 'cnt' }, mid, j.inicio ? j.inicio.slice(8, 10) + '/' + j.inicio.slice(5, 7) + ' ' + j.inicio.slice(11) : (j.data || ''));
        const pv = Math.round(100 - j.p_mandante), pm = Math.round(j.p_mandante);
        const b = el('div', { class: 'bar' }, mid); el('i', { class: 'bv', style: `width:${100 - j.p_mandante}%` }, b, pv >= 12 ? pv + '%' : ''); el('i', { class: 'bm', style: `width:${j.p_mandante}%` }, b, pm >= 12 ? pm + '%' : '');
      }
      const h = el('div', { class: 'side r' + (j.pm != null && j.pm > j.pv ? ' w' : '') }, row); nome(h, j.mandante, true);
      const info = el('div', { class: 'h2h' }, row);
      for (const q of (j.qb || [])) el('span', { class: 'chip riv' }, info, q);
      if (j.pm == null && j.spread != null) el('span', {}, info, `Linha: ${j.spread === 0 ? "pick'em" : (j.spread < 0 ? j.mandante : j.visitante) + ' −' + Math.abs(j.spread).toLocaleString('pt-BR')} (${j.fonte_linha}).`);
    }
  }
  function poRender() {
    poJogos();
    let seedsDe, aviso = '';
    if (!D.jogos.length) seedsDe = (cf) => D.tabela.filter((r) => r.conf === cf && r.seed_final).sort((a, b) => a.seed_final - b.seed_final).map((r) => r.time);
    else {
      const n = D.jogos.filter((j) => res(j)).length; const t = calcSim();
      seedsDe = (cf) => t[cf].filter((r) => r.seed).sort((a, b) => a.seed - b.seed).map((r) => r.time);
      aviso = n < D.jogos.length ? `Base: sua tabela do simulador, com ${n} de ${D.jogos.length} jogos preenchidos (os vazios ficam de fora). Preencha ou sorteie na aba Simulador.` : 'Base: sua tabela do simulador, com todos os jogos preenchidos.';
    }
    $('po-aviso').textContent = aviso;
    // confronto no estilo da chave da NBA (21/12/2026): time | chance ou placar | time; quem avança fica em destaque
    function lado(card, tm, sd, dir, ven, travado, clique) {
      const bt = el('button', { type: 'button', class: 'lado' + (dir ? ' r' : '') + (ven ? ' ven' : '') }, card);
      if (!tm || travado) bt.setAttribute('disabled', 'true');
      if (!tm) { el('span', { class: 'vaz' }, bt, 'A definir'); return bt; }
      const s = sd ? el('span', { class: 'sd' }, null, sd + 'º') : null;
      const nw = el('span', {}, null); nome(nw, tm, dir);
      if (dir) { bt.append(nw); if (s) bt.append(s); } else { if (s) bt.append(s); bt.append(nw); }
      if (!travado) { bt.title = 'Toque para escolher quem avança (toque de novo para desfazer)'; if (clique) bt.addEventListener('click', clique); }
      return bt;
    }
    function vazio(colEl, a, sa) {
      const card = el('div', { class: 'ser' + (a && st.time === a ? ' sel' : '') }, colEl);
      lado(card, a, sa, false, false, true); el('div', { class: 'p' }, card, ''); lado(card, null, 0, true, false, true);
      return null;
    }
    function jogo(colEl, id, a, b, sa, sb, neutro) {
      if (!a || !b) return vazio(colEl, a || b, a ? sa : sb);
      let [h, v, sh, sv] = neutro || sa < sb ? [a, b, sa, sb] : [b, a, sb, sa];
      const R_ = poReal(h, v);
      if (R_ && R_.mandante !== h) [h, v, sh, sv] = [v, h, sv, sh];
      const ph = R_ ? R_.p_mandante / 100 : pVence(h, v, neutro);
      let pk = picksP[id];
      const fixo = R_ && R_.pm != null && R_.pm !== R_.pv;
      if (fixo) pk = picksP[id] = R_.pm > R_.pv ? R_.mandante : R_.visitante;
      const scP = M.fim_regular && !fixo ? (picksP[id + '#'] || {}) : {};   // placar digitado (playoffs) define quem vence
      if (scP[h] != null && scP[v] != null && scP[h] !== scP[v]) picksP[id] = pk = scP[h] > scP[v] ? h : v;
      if (pk !== h && pk !== v) {
        pk = poModo === 'proj' ? (ph >= 0.5 ? h : v) : poModo === 'sorteio' ? (Math.random() < ph ? h : v) : null;
        if (pk) picksP[id] = pk; else delete picksP[id];
      }
      const card = el('div', { class: 'ser' + (st.time && (st.time === h || st.time === v) ? ' sel' : '') }, colEl);
      const clique = (tm) => () => { if (picksP[id] === tm) delete picksP[id]; else picksP[id] = tm; delete picksP[id + '#']; salvaP(); poRender(); };
      lado(card, h, sh, false, pk === h, fixo, clique(h));
      el('div', { class: 'p' }, card, fixo ? `${R_.pm} x ${R_.pv}` : Math.round(ph * 100) + '%');
      lado(card, v, sv, true, pk === v, fixo, clique(v));
      if (M.fim_regular && !fixo) {
        const row = el('div', { class: 'scores' }, card); const cur = picksP[id + '#'] || {};
        [h, v].forEach((t, k) => {
          if (k) el('span', {}, row, '×');
          const i = el('input', { type: 'number', min: '0', max: '200', inputmode: 'numeric', 'aria-label': 'Pontos de ' + t }, row);
          if (cur[t] != null) i.value = String(cur[t]);
          i.addEventListener('change', () => {
            const x = i.value === '' ? null : Math.max(0, Math.round(+i.value));
            const nv = { ...(picksP[id + '#'] || {}) }; if (x == null) delete nv[t]; else nv[t] = x;
            if (Object.keys(nv).length) picksP[id + '#'] = nv; else delete picksP[id + '#'];
            poRender(); salvaP();
          });
        });
      }
      return pk || null;
    }
    const camp = {};
    for (const cf of ['AFC', 'NFC']) {
      const S = seedsDe(cf); const sOf = (t) => S.indexOf(t) + 1;
      const box = $('br-' + cf); box.replaceChildren();
      const col = (titulo) => { const c = el('div', { class: 'bcol' }, box); el('h3', {}, c, titulo); return c; };
      const c1 = col('Wild card');
      const fol = el('div', { class: 'ser' + (S[0] && st.time === S[0] ? ' sel' : '') }, c1);
      lado(fol, S[0], 1, false, true, true); el('div', { class: 'p' }, fol, 'folga'); el('div', {}, fol);
      const vivos = [S[0]];
      for (const [x, y] of [[2, 7], [3, 6], [4, 5]]) vivos.push(jogo(c1, cf + 'wc' + x, S[x - 1], S[y - 1], x, y));
      const c2 = col('Divisional'); let d1 = null, d2 = null;
      if (vivos.every(Boolean)) {
        vivos.sort((a, b) => sOf(a) - sOf(b));
        d1 = jogo(c2, cf + 'd1|' + vivos[3], vivos[0], vivos[3], sOf(vivos[0]), sOf(vivos[3]));
        d2 = jogo(c2, cf + 'd2|' + vivos[1] + vivos[2], vivos[1], vivos[2], sOf(vivos[1]), sOf(vivos[2]));
      } else { vazio(c2, S[0], 1); vazio(c2, null); }
      const c3 = col('Final da ' + cf);
      camp[cf] = jogo(c3, cf + 'cc|' + d1 + d2, d1, d2, sOf(d1), sOf(d2));
      const cc = el('div', { class: 'campeao' }, c3); el('div', { class: 'lbl' }, cc, 'Campeão da ' + cf);
      if (camp[cf]) nome(el('div', { class: 'big' }, cc), camp[cf]); else el('div', { class: 'small' }, cc, 'A definir');
    }
    const sb = $('br-sb'); sb.replaceChildren();
    const sbCol = el('div', { class: 'bcol' }, sb);
    const ch = jogo(sbCol, 'sb|' + camp.AFC + camp.NFC, camp.AFC, camp.NFC, 0, 0, true);
    if (poModo) { poModo = null; salvaP(); }
    const cc = el('div', { class: 'campeao' }, sb); el('div', { class: 'lbl' }, cc, 'Campeão do Super Bowl nesta chave');
    if (ch) nome(el('div', { class: 'big' }, cc), ch); else el('div', { class: 'small' }, cc, 'A definir');
    // cartões e tabela
    const kc = $('po-cards'); kc.replaceChildren();
    const fav = D.tabela.slice().sort((a, b) => b.po_campeao - a.po_campeao || b.prob_playoff - a.prob_playoff);
    const card = (cls, lbl) => { const c = el('div', { class: 'card ' + cls }, kc); el('div', { class: 'lbl' }, c, lbl); return c; };
    if (!st.time) {
      const c = card('gold', 'Favorito ao Super Bowl'); nome(el('div', { class: 'big' }, c), fav[0].time); el('div', { class: 'small' }, c, `${pct(fav[0].po_campeao)} de chance`);
      for (const cf of ['AFC', 'NFC']) {
        const f = D.tabela.filter((r) => r.conf === cf).sort((a, b) => b.po_sb - a.po_sb)[0];
        const c2 = card('', `Favorito na ${cf}`); nome(el('div', { class: 'big' }, c2), f.time); el('div', { class: 'small' }, c2, `${pct(f.po_sb)} de chegar ao Super Bowl`);
      }
    } else {
      const r = T[st.time];
      for (const [l, k] of [['Chance de playoff', 'prob_playoff'], ['Chance de rodada divisional', 'po_div'], ['Chance de final de conferência', 'po_conf'], ['Chance de Super Bowl', 'po_sb'], ['Chance de título', 'po_campeao']]) {
        const c = card(k === 'po_campeao' ? 'gold' : '', l); el('div', { class: 'big' }, c, pct(r[k]));
      }
    }
    const tb = $('tb-po'); tb.replaceChildren();
    for (const r of fav) {
      const tr = el('tr', { class: st.time === r.time ? 'sel' : '' }, tb); cel(tr, r.time);
      ['prob_playoff', 'prob_seed1', 'po_div', 'po_conf', 'po_sb', 'po_campeao'].forEach((k) => el('td', { class: k === 'po_campeao' ? 'strong' : '' }, tr, pct(r[k])));
      tr.addEventListener('click', () => setTime(r.time));
    }
  }

  // ---- jogos do time filtrado (10/12/2026): disputados e próximos, em lista compacta
  let JT_RES = [];
  try { fetch('resultados.json', { cache: 'no-cache' }).then((r) => r.json()).then((l) => { JT_RES = (l || []).map((r) => ({ r: r.semana, data: r.data, m: r.mandante, v: r.visitante, gm: r.pm, gv: r.pv })); if (st.time) render(); }).catch(() => {}); } catch (e) {}
  const MESES2 = { Jan: 1, Feb: 2, Mar: 3, Apr: 4, May: 5, Jun: 6, Jul: 7, Aug: 8, Sep: 9, Oct: 10, Nov: 11, Dec: 12 };
  function dataNfl(s) { const m = String(s).match(/([A-Z][a-z]{2}) (\d+)/); return m && MESES2[m[1]] ? String(m[2]).padStart(2, '0') + '/' + String(MESES2[m[1]]).padStart(2, '0') : String(s); }
  function jogosTime() {
    const p = $('p-jogos'); p.hidden = !st.time; if (!st.time) return;
    $('jt-tit').textContent = 'Jogos: ' + st.time;
    const box = $('jt'); box.replaceChildren();
    const meu = (j) => j.m === st.time || j.v === st.time;
    const feitos = JT_RES.filter(meu).sort((a, b) => a.r - b.r);
    const prox = D.jogos.map((j) => ({ r: j.semana, data: dataNfl(j.data), m: j.mandante, v: j.visitante, pm: j.p_mandante, pv: j.p_visitante })).filter(meu).sort((a, b) => a.r - b.r);
    const linha = (j, fut) => {
      const casa = j.m === st.time, adv = casa ? j.v : j.m;
      const row = el('div', { class: 'jt-row' }, box);
      el('span', { class: 'jt-r' }, row, 'S' + j.r); el('span', { class: 'jt-d' }, row, j.data);
      el('span', { class: 'jt-l', title: casa ? 'em casa' : 'fora de casa' }, row, casa ? 'vs' : '@');
      nome(el('span', { style: 'min-width:0' }, row), adv);
      if (!fut) {
        const a = casa ? j.gm : j.gv, b = casa ? j.gv : j.gm, k = a > b ? 'v' : a < b ? 'd' : 'e';
        el('span', { class: 'jt-p' }, row, a + '–' + b); el('span', { class: 'jt-k ' + k }, row, k.toUpperCase());
      } else {
        el('span', { class: 'jt-p muted', title: 'chance de vitória' }, row, pct(casa ? j.pm : j.pv)); el('span', { class: 'jt-k f' }, row, 'vit.');
      }
    };
    if (feitos.length) { el('h3', {}, box, 'Disputados'); feitos.forEach((j) => linha(j, false)); }
    if (prox.length) { el('h3', {}, box, 'Próximos'); prox.forEach((j) => linha(j, true)); }
    if (!feitos.length && !prox.length) el('p', { class: 'sub' }, box, 'Carregando os jogos…');
  }

  // ---- o que cada time precisa / jogos que mais mexem (11/12/2026)
  const apel = (c) => c.split(' ').slice(-1)[0];
  let precTodos = false;
  function precisa() {
    const P = D.precisa || {}; const sec = $('p-prec'); const box = $('prec'); box.replaceChildren();
    let ts = Object.keys(P).filter((t) => (!st.time || t === st.time));
    ts = ts.filter((t) => st.time || Math.abs(P[t].po_vence - P[t].po_perde) >= 1);
    ts.sort((a, b) => Math.abs(P[b].po_vence - P[b].po_perde) - Math.abs(P[a].po_vence - P[a].po_perde));
    sec.hidden = !ts.length; if (!ts.length) return;
    const total = ts.length; if (!st.time && !precTodos) ts = ts.slice(0, 10);
    $('prec-tit').textContent = `O que cada time precisa · semana ${P[ts[0]].semana}`;
    const hd = el('div', { class: 'pr hd' }, box); el('span', {}, hd, 'Time e adversário'); el('span', { class: 'v' }, hd, 'Vencendo'); el('span', { class: 'd' }, hd, 'Perdendo');
    for (const t of ts) {
      const x = P[t]; const r = T[t]; const row = el('div', { class: 'pr' }, box);
      const a = el('span', {}, row); nome(a, t);
      const tags = [];
      if (x.po_vence >= 99.95 && r.prob_playoff < 99.95) tags.push(['Garante vaga se vencer', '']);
      if (x.div_vence >= 99.95 && r.prob_div < 99.95) tags.push(['Garante a divisão se vencer', '']);
      if (x.po_perde < 0.05 && r.prob_playoff >= 0.05) tags.push(['Eliminado se perder', 'r']);
      const sm = el('small', {}, a, `${x.casa ? 'vs' : '@'} ${apel(x.adv)}` + (Math.max(x.div_vence, x.div_perde) >= 0.5 ? ` · divisão: ${pct(x.div_vence)} / ${pct(x.div_perde)}` : ''));
      for (const [tx, c] of tags) el('span', { class: 'tag ' + c }, sm, tx);
      el('b', {}, el('span', { class: 'v' }, row), pct(x.po_vence)); el('b', {}, el('span', { class: 'd' }, row), pct(x.po_perde));
      row.addEventListener('click', () => setTime(t));
    }
    if (!st.time && total > 10) { const b = el('button', { type: 'button', class: 'btn' }, box, precTodos ? 'Mostrar só os 10 mais em jogo' : `Mostrar todos (${total})`); b.style.justifySelf = 'start'; b.onclick = () => { precTodos = !precTodos; precisa(); }; }
  }
  function impactos() {
    const L = (D.impactos || []).filter((g) => !st.time || g.mandante === st.time || g.visitante === st.time || g.times.some((x) => x[0] === st.time));
    const sec = $('p-imp'); const box = $('imp'); box.replaceChildren(); sec.hidden = !L.length; if (!L.length) return;
    $('imp-tit').textContent = `Jogos que mais mexem · semana ${L[0].semana}`;
    for (const g of L.slice(0, st.time ? 6 : 5)) {
      const c = el('div', { class: 'imp' }, box); const ih = el('div', { class: 'ih' }, c);
      el('span', {}, ih, `${apel(g.visitante)} @ ${apel(g.mandante)}`); el('span', { class: 'q' }, ih, fmtQuando(g));
      const tb = el('table', {}, c); const hr = el('tr', {}, el('thead', {}, tb));
      el('th', {}, hr, 'Chance de playoff'); el('th', {}, hr, `se ${apel(g.mandante)} vence`); el('th', {}, hr, `se ${apel(g.visitante)} vence`);
      const bd = el('tbody', {}, tb);
      for (const [t, ph, pa] of g.times) {
        const tr = el('tr', { style: st.time === t ? 'background:var(--sel)' : '' }, bd); nome(el('td', {}, tr), t);
        el('td', { class: ph > pa ? 'up' : '' }, tr, pct(ph)); el('td', { class: pa > ph ? 'up' : '' }, tr, pct(pa));
      }
    }
  }
  // ---- evolução da chance de playoff (11/12/2026)
  const CORES = ['#1f6feb', '#d1242f', '#1a7f37', '#9a6700', '#8250df', '#bf3989', '#0a7a8a', '#6e7781'];
  let evolSel = null;
  function evolucao() {
    const H = (D.historico || []); const sec = $('p-evol'); sec.hidden = H.length < 2; if (H.length < 2) return;
    let ts;
    if (st.time) ts = [st.time];
    else if (evolSel) ts = evolSel;
    else ts = D.tabela.filter((r) => r.prob_playoff > 3 && r.prob_playoff < 97).sort((a, b) => b.prob_playoff - a.prob_playoff).slice(0, 8).map((r) => r.time);
    $('evol-sub').textContent = (st.time ? '' : 'Os times mais na briga agora (entre 3% e 97%). Filtre um time para ver só ele. ') + `${H.length} atualizações desde ${H[0].rotulo}.`;
    const W = Math.max(300, Math.min(900, $('evol').clientWidth || 640)), Hh = W < 500 ? 200 : 240, ml = 34, mr = 10, mt = 10, mb = 26; const box = $('evol'); box.replaceChildren();
    const svg = el('svg', { viewBox: `0 0 ${W} ${Hh}`, role: 'img', 'aria-label': 'Evolução da chance de playoff' }, box);
    const x = (i) => ml + (W - ml - mr) * (H.length === 1 ? 0.5 : i / (H.length - 1)); const y = (v) => mt + (Hh - mt - mb) * (1 - v / 100);
    for (const v of [0, 25, 50, 75, 100]) { el('line', { x1: ml, x2: W - mr, y1: y(v), y2: y(v), stroke: 'currentColor', 'stroke-opacity': v === 50 ? .25 : .1 }, svg); el('text', { x: ml - 6, y: y(v) + 4, 'text-anchor': 'end', 'font-size': 11, fill: 'currentColor', 'fill-opacity': .6 }, svg, v + '%'); }
    const passo = Math.max(1, Math.ceil(H.length / 7));
    H.forEach((h, i) => { if (i % passo === 0 || i === H.length - 1) el('text', { x: x(i), y: Hh - 8, 'text-anchor': i === H.length - 1 ? 'end' : i === 0 ? 'start' : 'middle', 'font-size': 11, fill: 'currentColor', 'fill-opacity': .6 }, svg, h.rotulo); });
    const leg = $('evol-leg'); leg.replaceChildren();
    ts.forEach((t, k) => {
      const cor = st.time ? 'var(--accent)' : CORES[k % CORES.length];
      const pts = H.map((h, i) => (h.chances[t] === undefined ? null : [x(i), y(h.chances[t])])).filter(Boolean);
      if (!pts.length) return;
      el('path', { d: 'M' + pts.map((p) => p.join(',')).join('L'), fill: 'none', stroke: cor, 'stroke-width': 2.2, 'stroke-linejoin': 'round' }, svg);
      const u = pts[pts.length - 1]; el('circle', { cx: u[0], cy: u[1], r: 3.2, fill: cor }, svg);
      const sp = el('span', {}, leg); el('i', { style: `background:${cor}` }, sp); el('span', {}, sp, `${apel(t)} ${pct(H[H.length - 1].chances[t] ?? 0)}`);
      sp.onclick = () => setTime(t);
    });
  }

  function render() {
    $('f-time').value = st.time; $('f-rod').value = st.rod;
    $('f-state').textContent = (st.time || 'Todos os times') + ' · ' + (st.rod ? 'semana ' + st.rod : 'todas as semanas');
    if (aba === 'proj') { cards(); jogosTime(); seedsProj(); precisa(); impactos(); evolucao(); confTables(); } else if (aba === 'sim') { simJogos(); simTabela(); } else poRender();
  }
  setAba(aba);
})();
</script>
<script>window.APP_TABS = {"chave": "nfl-app-aba", "proximos": true, "apelido": true, "tabs": [{"id": "tabela", "rotulo": "Tabela", "aba": "proj", "paineis": ["#confs", "#confs + p.sub"]}, {"id": "jogos", "rotulo": "Jogos", "aba": "proj", "paineis": ["#p-proximos", "#p-jogos", "#p-imp", "#p-prec"]}, {"id": "chances", "rotulo": "Chances", "aba": "proj", "paineis": ["#cards", "#seeds", "#p-evol"]}, {"id": "simulador", "rotulo": "Simulador", "aba": "sim"}, {"id": "playoffs", "rotulo": "Playoffs", "aba": "po"}]};</script>
<script>(function () { /* playoffs/mata-mata em andamento: a aba Simulador some (a de playoffs já tem os placares) */
  var m = JSON.parse(document.getElementById('br-data').textContent).meta; if (!m.fim_regular) return;
  window.APP_TABS.tabs = window.APP_TABS.tabs.filter(function (t) { return t.id !== 'simulador'; }); })();</script>
<script src="../comum/app.js"></script>
<script>window.PALPITES = {"simulador": "nfl", "chaves": ["nfl-sim:2026", "nfl-po:2026"], "ancora": "#sim-share"};</script>
<script src="../comum/palpites.js"></script>
<script src="../comum/liga.js"></script>  <!-- liga.js também busca a versão nova da página ao abrir -->
<script>(function () { /* playoffs/mata-mata: o login dos palpites vai para a aba (a chave), como na NBA */
  var d = JSON.parse(document.getElementById('br-data').textContent); if (!(d.meta && (d.meta.fim_regular))) return;
  var p = document.querySelector('.palp'); if (!p) return; var s = document.createElement('section'); s.className = 'panel';
  s.appendChild(p); document.getElementById('v-po').prepend(s); })();</script>
'''

if __name__ == "__main__":
    main()
