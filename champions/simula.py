#!/usr/bin/env python3
"""
Simulação da fase de liga da UEFA Champions League 2026-27  (v6 (23/11/2026) — PADRÃO DOS SIMULADORES v6)

USO:  python3 ucl.py dados.json pasta_saida [sorteios=50000]

dados.json:
  data_base, rodada_base, nota_base, fonte,
  classificacao: {clube: {J,V,E,D,GP,GC,P,GPF,VF}}  # tabela atual (36 clubes); GPF = gols marcados fora, VF = vitórias fora
  resultados: [{rodada, data, mandante, visitante, gm, gv}]   # jogos já disputados (conferência e calibração)
  historico_previsoes: [{rodada, data, mandante, visitante, p_mandante, p_empate, p_visitante, gravado_em, modelo,
                         gm, gv}]  # previsões gravadas ANTES dos jogos; o script acrescenta a próxima rodada
                                   # e preenche gm/gv a partir de "resultados" (ATENÇÃO: regrava o dados.json)
  pote: {clube: 1..4}, pais: {clube: "ENG"...}        # pote do sorteio e país (força de base)
  jogos_restantes: [{rodada, data, inicio (opcional, 'AAAA-MM-DDTHH:MM' de Brasília), mandante, visitante}]
O script confere J + jogos restantes = 8 para todos.

MODELO
- Força de base (antes dos jogos): pote do sorteio (reflete o coeficiente UEFA dos últimos 5 anos) + força da liga
  nacional, em escala log: pote 1 +0,30, 2 +0,10, 3 −0,05, 4 −0,22; Inglaterra +0,12, Espanha +0,08,
  Alemanha/Itália +0,05, França 0, Portugal −0,02, Holanda −0,04, Bélgica −0,06, Turquia −0,07, Ucrânia −0,08,
  Noruega/Rep. Tcheca/Grécia −0,10, Áustria −0,12, Eslováquia/Azerbaijão −0,18.
- Fase na Champions: gols pró e contra por jogo na competição, mesclados à força de base com peso J/(J+10)
  (com 4 jogos, 29% fase e 71% base; até 14/12/2026 era J/(J+6)). Atualizado a cada jogo simulado.
- Gols esperados: média de gols da competição (puxada 50% para 1,6; antes 1,45) × ataque × defesa do adversário,
  mando ×1,15 / visitante ÷1,15 (antes 1,12); acima de 2,5 gols esperados só metade do excesso conta. Gols ~ Poisson.
- Calibração de 14/12/2026 (scripts/calibra_champions.py): teste de volta com os 108 jogos das rodadas 1 a 6, cada
  um previsto só com o que se sabia antes da rodada. Brier 0,539 -> 0,528 (chutar 1/3 dá 0,667); a mudança também
  melhorou as rodadas 5 e 6 quando ajustada só com as rodadas 1 a 4 (sem sobreajuste). Os números mais agressivos da
  grade (peso 16-24, mando 1,18-1,24) pioravam fora da amostra e ficaram de fora.
- Motivação (v6), recalculada antes de cada rodada pela tabela: quem ainda briga por vaga (top 8 ou top 24) tem
  ataque ×1,06 e defesa ×0,94 (+6%); quem já está eliminado (não alcança mais o 24º) tem ataque ×0,95 e defesa
  ×1,05 (−5%; antes −12%); quem já tem o top 8 garantido NÃO sofre redução (1º a 8º ainda define o lado da chave e
  o mando no jogo de volta), nem quem já tem o playoff garantido sem chance de top 8.
- TABELA FINAL PROJETADA (v6) = MÉDIA de N (50 000) fases de liga sorteadas rodada a rodada: "Final proj." mostra os
  pontos em números cheios (17/12/2026: V/E/D e gols arredondados com a soma da liga fechada, pontos = 3V + E) e a
  posição pela ordem desses pontos (desempate: saldo, depois pontos médios e posição média).
  o mata-mata com base "Projeção" seguem essa ordem.
- Jogo a jogo (só informação de cada jogo e botões "projeção" do Simulador): cada jogo sorteado N (50 000) vezes; o
  resultado mais frequente com o placar mais frequente desse resultado alimenta a fase dos times nas rodadas seguintes.
- Confronto direto (pedido do Juninho): mesmo cálculo do painel do Brasileirão — histórico oficial entre os dois
  clubes (geral 30%, na casa do mandante 20%, últimos jogos 30%, mata-matas/finais 20%), puxado para o
  equilíbrio quando há poucos jogos; clubes que nunca se enfrentaram ficam neutros. Gols esperados do mandante
  × exp(e) e do visitante × exp(−e). v6: o efeito total do confronto direto (vantagem + rivalidade) no gol esperado
  de cada time fica limitado a ±5%. Fica em "confrontos" no dados.json (fixo; jogos já disputados são ignorados).
- Fase final (mata-mata, v8 14/12/2026), simulada a partir de cada fase de liga sorteada, com o chaveamento do
  regulamento (art. 19 e Anexo B; ver champions/mata_mata.py): pares de posições com sorteio (9/10 x 23/24 ... 15/16 x
  17/18; oitavas contra 7/8, 5/6, 3/4 e 1/2), 1º e 2º em lados opostos, 3/4, 5/6 e 7/8 sorteados um para cada lado;
  volta em casa para a melhor posição de chave (quem elimina um cabeça herda a posição dele); final em campo neutro.
  Prorrogação com 1/3 dos gols esperados e pênaltis 50%. Força no mata-mata = força ao fim da fase de liga; jogos com
  cotação usam a mesma mistura modelo + mercado. Depois do sorteio, os confrontos reais ("mata_mata" no dados.json)
  ficam fixos; jogos disputados entram com o placar real e confrontos encerrados com o classificado real. Quando a
  fase de liga acaba (sem jogos restantes), o script roda só o mata-mata a partir da classificação final.
- Classificação (v6, Regulamento da UEFA Champions League 2026/27, art. 18, em vigor desde 29/07/2026): pontos;
  saldo de gols; gols marcados; gols marcados fora de casa; vitórias; vitórias fora de casa (persistindo, sorteio
  no modelo). Gols e vitórias fora são acumulados em cada sorteio e no Simulador da página. Top 8 vai às oitavas,
  9º–24º aos playoffs, 25º–36º eliminados.
- Mercado (v7, 09/12/2026): nos jogos com cotação publicada (1X2 da DraftKings, via ESPN), as cotações viram
  probabilidades (normalizadas para somar 100%) e o modelo acha os gols esperados de Poisson que reproduzem essas
  chances; o gol esperado usado é uma mistura modelo + mercado. Fica em "linhas_mercado" no dados.json (opcional);
  jogos sem cotação usam só o modelo.
- Peso do mercado automático (v8, 14/12/2026): cada previsão gravada guarda também a chance só do modelo e só do
  mercado. Com os resultados, o peso que daria o menor Brier é puxado para 50% conforme o número de jogos avaliados
  (n/(n+50)) e limitado a 25%-85%. Sem jogos avaliados, fica em 50%.
- Calibração (v6): as probabilidades (mandante/empate/visitante) dos jogos da próxima rodada são gravadas em
  "historico_previsoes" antes dos jogos; com resultados, Brier médio = média de Σ(p − resultado)² nas 3 saídas
  (chutar 1/3 para tudo dá 0,667), mostrado em "Como a simulação funciona".
"""
import json, sys, os, csv, math
from datetime import datetime, timezone, timedelta
import numpy as np
from mata_mata import FASES, NOME_FASE, le_reais, simula as simula_mata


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

POTE = {1: 0.30, 2: 0.10, 3: -0.05, 4: -0.22}
LIGA = {"ENG": .12, "ESP": .08, "GER": .05, "ITA": .05, "FRA": 0, "POR": -.02, "NED": -.04, "BEL": -.06, "TUR": -.07,
        "UKR": -.08, "NOR": -.10, "CZE": -.10, "GRE": -.10, "AUT": -.12, "SVK": -.18, "AZE": -.18}
CASA = 1.15; MU_REF = 1.6; K_FASE = 10; LAMBDA_SOFT = 2.5; SEED = 2026
MOT_ALTO = (1.06, 0.94); MOT_ELIM = (0.95, 1.05); H2H_MAX = 0.05; VERSAO = "v9 (14/12/2026)"; PESO_PADRAO = 0.5
FAIXAS = {"top8": 8, "top24": 24}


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
                  vantagem=round(float(np.clip(np.exp(e) - 1, -H2H_MAX, H2H_MAX)) * 100, 1))
    return e, r, resumo


def ajusta_confronto(lh, la, e, r):
    """Vantagem histórica + rivalidade; o efeito total em cada gol esperado fica limitado a ±H2H_MAX (v6)."""
    lh0, la0 = lh, la
    lh, la = lh * np.exp(e), la * np.exp(-e)
    if r:
        gm = np.sqrt(lh * la); lh, la = lh ** (1 - r) * gm ** r, la ** (1 - r) * gm ** r
    lh = lh0 * np.clip(lh / lh0, 1 - H2H_MAX, 1 + H2H_MAX); la = la0 * np.clip(la / la0, 1 - H2H_MAX, 1 + H2H_MAX)
    return lh, la



def poisson_do_mercado(ph, pe, pa):
    """Gols esperados (mandante, visitante) de Poisson independentes que reproduzem as chances 1X2 do mercado."""
    g = np.arange(0.10, 4.01, 0.02); k = np.arange(11)
    lg = np.array([np.exp(-l) * l ** k / np.cumprod(np.r_[1, k[1:]]) for l in g])      # P(gols = k) para cada λ
    J = lg[:, None, :, None] * lg[None, :, None, :]                                       # (λh, λa, gh, ga)
    gh, ga = np.meshgrid(k, k, indexing="ij")
    PH = (J * (gh > ga)).sum((2, 3)); PE = (J * (gh == ga)).sum((2, 3)); PA = (J * (gh < ga)).sum((2, 3))
    err = (PH - ph) ** 2 + (PE - pe) ** 2 + (PA - pa) ** 2
    i, j = np.unravel_index(np.argmin(err), err.shape)
    return float(g[i]), float(g[j])


def p1x2(lh, la):
    """Chances (mandante, empate, visitante) de dois Poisson independentes, sem sorteio."""
    k = np.arange(16); f = np.cumprod(np.r_[1, k[1:]]).astype(float)
    J = np.outer(np.exp(-lh) * lh ** k / f, np.exp(-la) * la ** k / f)
    return float(np.tril(J, -1).sum()), float(np.trace(J)), float(np.triu(J, 1).sum())


def peso_do_mercado(hist):
    """Peso do mercado (v8): o que daria o menor Brier nas previsões já avaliadas, puxado para 50% com poucos jogos."""
    av = [x for x in hist if x.get("gm") is not None and x.get("p_modelo") and x.get("p_mercado")]
    if not av:
        return PESO_PADRAO, dict(n=0)
    O = np.array([[x["gm"] > x["gv"], x["gm"] == x["gv"], x["gm"] < x["gv"]] for x in av], float)
    PM = np.array([x["p_modelo"] for x in av]) / 100; PK = np.array([x["p_mercado"] for x in av]) / 100
    ws = np.round(np.arange(0, 1.0001, 0.05), 2)
    b = [float((((1 - w) * PM + w * PK - O) ** 2).sum(1).mean()) for w in ws]
    wo = float(ws[int(np.argmin(b))]); n = len(av)
    w = float(np.clip(PESO_PADRAO + (wo - PESO_PADRAO) * n / (n + 50), 0.25, 0.85))
    return round(w, 2), dict(n=n, brier_modelo=round(b[0], 3), brier_mercado=round(b[-1], 3), brier_mistura=round(min(b), 3),
                             peso_otimo=wo)


def suave(l):
    return np.where(l > LAMBDA_SOFT, LAMBDA_SOFT + (l - LAMBDA_SOFT) * 0.5, l)


def disputa(P, rem):
    maxp = P + 3 * rem
    podem_passar = (maxp[..., None, :] >= P[..., :, None]).sum(-1) - 1
    ja_acima = (P[..., None, :] > maxp[..., :, None]).sum(-1)
    em = {f: (ja_acima < k) & (podem_passar >= k) for f, k in FAIXAS.items()}
    elim = ja_acima >= FAIXAS["top24"]
    nivel = np.where(em["top24"] | em["top8"], 2, np.where(elim, 0, 1))
    return em, nivel, ja_acima, podem_passar


def rotulo(em, ac, pp, t):
    if em["top8"][t] and em["top24"][t]: return "Top 8 / Playoff"
    if em["top8"][t]: return "Top 8"
    if em["top24"][t]: return "Vaga no playoff"
    if pp[t] < 8: return "Top 8 garantido"
    if ac[t] >= 24: return "Eliminado"
    return "Playoff garantido"


def main():
    dp, out = sys.argv[1], sys.argv[2]
    N = int(sys.argv[3]) if len(sys.argv) > 3 else 50000
    os.makedirs(out, exist_ok=True)
    d = json.load(open(dp, encoding="utf-8"))
    cl = d["classificacao"]; clubes = sorted(cl); n = len(clubes); idx = {c: i for i, c in enumerate(clubes)}
    jr = sorted(d["jogos_restantes"], key=lambda j: j["rodada"])
    rest = {c: 0 for c in clubes}
    for j in jr:
        for k in ("mandante", "visitante"):
            if j[k] not in rest: sys.exit(f"ERRO: clube desconhecido: {j[k]}")
            rest[j[k]] += 1
    erros = {c: cl[c]["J"] + rest[c] for c in clubes if cl[c]["J"] + rest[c] != 8}
    if erros: sys.exit(f"ERRO: J + restantes != 8: {erros}")
    liga_acabou = not jr                     # v8: sem jogos restantes, roda só o mata-mata
    rodadas = sorted({j["rodada"] for j in jr})
    PESO_MERCADO, info_peso = peso_do_mercado(d.get("historico_previsoes", []))
    g = lambda k: np.array([cl[c][k] for c in clubes], dtype=float)
    falta = [c for c in clubes if "GPF" not in cl[c] or "VF" not in cl[c]]
    if falta: sys.exit(f"ERRO: faltam GPF/VF (gols e vitórias fora) em: {falta}")
    base = {k: g(k) for k in ("P", "J", "V", "GP", "GC", "GPF", "VF")}
    r0 = np.array([POTE[d["pote"][c]] + LIGA.get(d["pais"][c], -0.12) for c in clubes])
    mu_obs = base["GP"].sum() / max(base["J"].sum(), 1)
    mu = 0.5 * mu_obs + 0.5 * MU_REF

    def forcas(S):
        J = S["J"]; w = J / (J + K_FASE)
        ao = np.maximum(S["GP"] / np.maximum(J, 1) / mu, 0.25); do = np.maximum(S["GC"] / np.maximum(J, 1) / mu, 0.25)
        att = np.exp(r0 * (1 - w)) * ao ** w; dfn = np.exp(-r0 * (1 - w)) * do ** w
        return att, dfn

    def motiva(att, dfn, nivel):
        fa = np.where(nivel == 2, MOT_ALTO[0], np.where(nivel == 0, MOT_ELIM[0], 1.0))
        fd = np.where(nivel == 2, MOT_ALTO[1], np.where(nivel == 0, MOT_ELIM[1], 1.0))
        return att * fa, dfn * fd

    def aplica(S, h, a, gh, ga):
        ph = np.where(gh > ga, 3, np.where(gh == ga, 1, 0)); pa = np.where(ga > gh, 3, np.where(gh == ga, 1, 0))
        for t, gp, gc, p in ((h, gh, ga, ph), (a, ga, gh, pa)):
            S["P"][..., t] += p; S["J"][..., t] += 1; S["V"][..., t] += (p == 3)
            S["GP"][..., t] += gp; S["GC"][..., t] += gc
        S["GPF"][..., a] += ga; S["VF"][..., a] += (pa == 3)

    def snapshot(S):
        SG = S["GP"] - S["GC"]
        o = sorted(range(n), key=lambda t: (-S["P"][t], -SG[t], -S["GP"][t], -S["GPF"][t], -S["V"][t], -S["VF"][t], clubes[t]))
        res = []
        for i, t in enumerate(o):
            P, J, V = int(S["P"][t]), int(S["J"][t]), int(S["V"][t]); E = P - 3 * V
            res.append(dict(pos=i + 1, clube=clubes[t], P=P, J=J, V=V, E=E, D=J - V - E,
                            GP=int(S["GP"][t]), GC=int(S["GC"][t]), SG=int(SG[t]), GPF=int(S["GPF"][t]), VF=int(S["VF"][t])))
        return res

    conf = {(c["mandante"], c["visitante"]): c for c in d.get("confrontos", [])}
    cf = [confronto(conf.get((j["mandante"], j["visitante"]))) for j in jr]
    LM = d.get("linhas_mercado") or {}
    lmk = {(x["mandante"], x["visitante"]): x for x in LM.get("jogos", [])}
    mk = []
    for j in jr:
        x = lmk.get((j["mandante"], j["visitante"]))
        if x:
            lhm, lam = poisson_do_mercado(x["p_mandante"] / 100, x["p_empate"] / 100, x["p_visitante"] / 100)
            mk.append(dict(lh=lhm, la=lam, p_mandante=x["p_mandante"], p_empate=x["p_empate"], p_visitante=x["p_visitante"],
                           fonte=x.get("fonte", LM.get("fonte", ""))))
        else:
            mk.append(None)
    def mercado(gi, lh, la):
        m_ = mk[gi]
        if not m_: return lh, la
        return (1 - PESO_MERCADO) * lh + PESO_MERCADO * m_["lh"], (1 - PESO_MERCADO) * la + PESO_MERCADO * m_["la"]
    rem = {r: np.array([sum(1 for j in jr if j["rodada"] >= r and c in (j["mandante"], j["visitante"])) for c in clubes], float)
           for r in rodadas}
    em0, _, ac0, pp0 = disputa(base["P"].copy(), rem[rodadas[0]] if rodadas else np.zeros(n))
    briga = {c: rotulo(em0, ac0, pp0, t) for t, c in enumerate(clubes)}
    NIV = {2: "briga por vaga (+6%)", 1: "normal", 0: "eliminado (−5%)"}

    # ---- jogo a jogo
    st = {k: v.copy() for k, v in base.items()}
    evol = {str(rodadas[0] - 1 if rodadas else 8): snapshot(st)}; jogos = []
    for r in rodadas:
        att, dfn = forcas(st); emj, niv, ac, pp = disputa(st["P"], rem[r]); att, dfn = motiva(att, dfn, niv)
        res = []
        for gi, j in enumerate(jr):
            if j["rodada"] != r: continue
            h, a = idx[j["mandante"]], idx[j["visitante"]]
            lh, la = ajusta_confronto(mu * CASA * att[h] * dfn[a], mu / CASA * att[a] * dfn[h], cf[gi][0], cf[gi][1])
            lh_mod, la_mod = float(suave(lh)), float(suave(la))
            lh, la = mercado(gi, lh_mod, la_mod)
            rng = np.random.default_rng([SEED, gi]); gh = rng.poisson(lh, N); ga = rng.poisson(la, N)
            vm, e_, vv = int((gh > ga).sum()), int((gh == ga).sum()), int((gh < ga).sum())
            k = int(np.argmax([vm, e_, vv])); m = (gh > ga) if k == 0 else (gh == ga) if k == 1 else (gh < ga)
            cnt = np.bincount(np.minimum(gh[m], 15) * 16 + np.minimum(ga[m], 15), minlength=256); sh, sa = divmod(int(cnt.argmax()), 16)
            jogos.append(dict(rodada=r, data=j.get("data", ""), inicio=j.get("inicio", ""), mandante=j["mandante"], visitante=j["visitante"],
                              xg_mandante=round(lh, 2), xg_visitante=round(la, 2),
                              sim_vit_mandante=vm, sim_empates=e_, sim_vit_visitante=vv,
                              p_mandante=round(vm / N * 100, 1), p_empate=round(e_ / N * 100, 1), p_visitante=round(vv / N * 100, 1),
                              resultado=["Mandante", "Empate", "Visitante"][k], placar_projetado=f"{sh}x{sa}", vezes_placar=int(cnt.max()),
                              briga_mandante=rotulo(emj, ac, pp, h), briga_visitante=rotulo(emj, ac, pp, a),
                              motiv_mandante=NIV[int(niv[h])], motiv_visitante=NIV[int(niv[a])], confronto=cf[gi][2],
                              xg_modelo=[round(lh_mod, 2), round(la_mod, 2)],
                              p_modelo=[round(x_ * 100, 1) for x_ in p1x2(lh_mod, la_mod)],
                              mercado=({k_: mk[gi][k_] for k_ in ("p_mandante", "p_empate", "p_visitante", "fonte")} if mk[gi] else None)))
            res.append((h, a, sh, sa))
        for h, a, sh, sa in res: aplica(st, h, a, sh, sa)
        evol[str(r)] = snapshot(st)

    # ---- chances
    rng = np.random.default_rng(SEED)
    S = {k: np.tile(v, (N, 1)) for k, v in base.items()}
    RESC = np.zeros((N, len(jr)), np.int8)   # 1 = mandante vence, 0 = empate, −1 = visitante vence (11/12/2026)
    for r in rodadas:
        att, dfn = forcas(S); _, niv, _, _ = disputa(S["P"], rem[r]); att, dfn = motiva(att, dfn, niv)
        dr = []
        for gi, j in enumerate(jr):
            if j["rodada"] != r: continue
            h, a = idx[j["mandante"]], idx[j["visitante"]]
            lh, la = ajusta_confronto(mu * CASA * att[:, h] * dfn[:, a], mu / CASA * att[:, a] * dfn[:, h], cf[gi][0], cf[gi][1])
            lh, la = mercado(gi, suave(lh), suave(la))
            gh_, ga_ = rng.poisson(lh), rng.poisson(la); RESC[:, gi] = np.sign(gh_ - ga_)
            dr.append((h, a, gh_, ga_))
        for h, a, gh, ga in dr: aplica(S, h, a, gh, ga)
    I = lambda k, hi: np.clip(S[k], 0, hi).astype(np.int64)
    key = I("P", 24)
    for k_, b_ in ((np.clip(S["GP"] - S["GC"] + 200, 0, 400).astype(np.int64), 401), (I("GP", 127), 128), (I("GPF", 63), 64),
                   (I("V", 8), 9), (I("VF", 4), 5),
                   (np.tile(rng.integers(0, 100, size=(1, n)), (N, 1)) if liga_acabou else rng.integers(0, 100, size=(N, n)), 100)):
        key = key * b_ + k_
    order = np.argsort(-key, axis=1); ranks = np.empty_like(order); ranks[np.arange(N)[:, None], order] = np.arange(n)[None, :]
    prob = np.stack([np.bincount(ranks[:, t], minlength=n) for t in range(n)]) / N
    pos_med = (prob * np.arange(1, n + 1)[None, :]).sum(1); pts_med = S["P"].mean(0)

    # ---- o que cada time precisa e jogos que mais mexem (11/12/2026): chances de top 8 e de top 24 por resultado
    t8_, t24_ = ranks < 8, ranks < 24
    precisa = {}; impactos = []
    for gi, j in enumerate(jr):
        if j["rodada"] != rodadas[0]: continue
        h, a = idx[j["mandante"]], idx[j["visitante"]]
        ms = [RESC[:, gi] == 1, RESC[:, gi] == 0, RESC[:, gi] == -1]
        if min(int(m_.sum()) for m_ in ms) < 30: continue
        c8 = np.stack([t8_[m_].mean(0) for m_ in ms]); c24 = np.stack([t24_[m_].mean(0) for m_ in ms])   # (3, n): mandante, empate, visitante
        r1 = lambda v: round(float(v) * 100, 1)
        for t, adv, casa, ordem_ in ((h, a, True, (0, 1, 2)), (a, h, False, (2, 1, 0))):
            precisa[clubes[t]] = dict(rodada=j["rodada"], adv=clubes[adv], casa=casa,
                                      t8=[r1(c8[k, t]) for k in ordem_], t24=[r1(c24[k, t]) for k in ordem_])
        sw8 = c8.max(0) - c8.min(0); sw24 = c24.max(0) - c24.min(0); sw = np.maximum(sw8, sw24)
        top = [t for t in np.argsort(-sw) if sw[t] >= 0.01][:5]
        impactos.append(dict(rodada=j["rodada"], data=j.get("data", ""), inicio=j.get("inicio", ""), mandante=j["mandante"], visitante=j["visitante"],
                             peso=round(float((sw8 + sw24).sum()) * 100, 1),
                             times=[[clubes[t], "top 8" if sw8[t] >= sw24[t] else "top 24"] + [r1(x) for x in (c8 if sw8[t] >= sw24[t] else c24)[:, t]] for t in top]))
    impactos.sort(key=lambda z: -z["peso"])

    # ---- fase final (mata-mata, v8) em cada uma das N fases de liga, com o chaveamento do regulamento
    attK, dfnK = forcas(S); R = np.arange(N)
    pend_liga = {(j["mandante"], j["visitante"]) for j in jr}
    LMK = {}
    for x in LM.get("jogos", []):
        if x["mandante"] in idx and x["visitante"] in idx and (x["mandante"], x["visitante"]) not in pend_liga:
            LMK[(idx[x["mandante"]], idx[x["visitante"]])] = (poisson_do_mercado(x["p_mandante"] / 100, x["p_empate"] / 100,
                                                                                  x["p_visitante"] / 100), x)
    def lam_ko(h, a, neutro=False):
        c1 = 1.0 if neutro else CASA
        return suave(mu * c1 * attK[R, h] * dfnK[R, a]), suave(mu / c1 * attK[R, a] * dfnK[R, h])
    def jogo(h, a, neutro=False, fator=1.0):
        lh, la = lam_ko(h, a, neutro)
        if fator == 1.0:
            for (H, A), ((mh, ma), _) in LMK.items():
                m = (h == H) & (a == A)
                if m.any():
                    lh = np.where(m, (1 - PESO_MERCADO) * lh + PESO_MERCADO * mh, lh)
                    la = np.where(m, (1 - PESO_MERCADO) * la + PESO_MERCADO * ma, la)
        return rng.poisson(lh * fator), rng.poisson(la * fator)
    mm = d.get("mata_mata") or {}
    reais, chave_real = le_reais(mm, idx)
    ko, p_real, validas = simula_mata(order, jogo, rng, reais, chave_real)
    # próximos jogos do mata-mata já marcados (chances 1X2 sem sorteio) e confrontos reais para a página
    proximos, conf_out = [], []
    for c in mm.get("confrontos", []):
        if c.get("a") not in idx or c.get("b") not in idx: continue
        a_, b_ = idx[c["a"]], idx[c["b"]]
        p_ = p_real.get((a_, b_)); p_ = p_ if p_ is not None else (1 - p_real[(b_, a_)] if (b_, a_) in p_real else None)
        conf_out.append(dict(fase=c["fase"], a=c["a"], b=c["b"], jogos=c.get("jogos", []), vencedor=c.get("vencedor"),
                             p_a=None if p_ is None else round(p_ * 100, 1)))
        if c.get("vencedor"): continue
        for k_, jg in enumerate(c.get("jogos", [])):
            if jg.get("gm") is not None or jg["mandante"] not in idx or jg["visitante"] not in idx: continue
            h_, v_ = idx[jg["mandante"]], idx[jg["visitante"]]; neutro = c["fase"] == "final"
            lh_m, la_m = (float(x_[0]) for x_ in lam_ko(np.array([h_]), np.array([v_]), neutro))
            lh_, la_ = lh_m, la_m; mk_ = LMK.get((h_, v_))
            if mk_:
                lh_ = (1 - PESO_MERCADO) * lh_m + PESO_MERCADO * mk_[0][0]; la_ = (1 - PESO_MERCADO) * la_m + PESO_MERCADO * mk_[0][1]
            perna = "jogo único" if neutro else ("ida" if k_ == 0 else "volta")
            proximos.append(dict(rodada=f'{NOME_FASE[c["fase"]]} ({perna})', fase=c["fase"], data=jg.get("data", ""), inicio=jg.get("inicio", ""),
                                 mandante=jg["mandante"], visitante=jg["visitante"],
                                 p_mandante=round(p1x2(lh_, la_)[0] * 100, 1), p_empate=round(p1x2(lh_, la_)[1] * 100, 1),
                                 p_visitante=round(p1x2(lh_, la_)[2] * 100, 1), xg=[round(lh_, 2), round(la_, 2)],
                                 p_modelo=[round(x_ * 100, 1) for x_ in p1x2(lh_m, la_m)],
                                 mercado=({k2: mk_[1][k2] for k2 in ("p_mandante", "p_empate", "p_visitante", "fonte")} if mk_ else None)))
            break                                # só a próxima perna de cada confronto

    # v6: tabela final projetada = média das N fases de liga (pontos médios; desempate pela posição média)
    med = {k: S[k].mean(0) for k in ("V", "GP", "GC", "GPF", "VF")}
    # números cheios (17/12/2026): V/E/D, gols e pontos inteiros, coerentes na liga (vitórias = derrotas, gols pró = contra)
    V0 = base["V"]; E0 = base["P"] - 3 * base["V"]; D0 = base["J"] - V0 - E0
    Vi, Ei, Di, GPi, GCi = campanha_cheia(med["V"], pts_med, med["GP"], med["GC"], V0, E0, D0, base["GP"], base["GC"], 8)
    Pi = 3 * Vi + Ei
    ordem = sorted(range(n), key=lambda t: (-int(Pi[t]), -int(GPi[t] - GCi[t]), -round(float(pts_med[t]), 6), float(pos_med[t]), clubes[t]))
    tabela = []
    for i, t in enumerate(ordem):
        c = clubes[t]; pm = int(Pi[t])
        tabela.append(dict(pos=i + 1, clube=c, P_atual=int(base["P"][t]), P_final=pm, ganhos=pm - int(base["P"][t]),
                           J=8, V=int(Vi[t]), E=int(Ei[t]), D=int(Di[t]), GP=int(GPi[t]), GC=int(GCi[t]),
                           SG=int(GPi[t] - GCi[t]), GPF=int(round(float(med["GPF"][t]))),
                           VF=int(round(float(med["VF"][t]))), briga=briga[c],
                           pote=d["pote"][c], pais=d["pais"][c],
                           pts_medio=round(float(pts_med[t]), 1), pos_media=round(float(pos_med[t]), 1),
                           prob_top8=round(float(prob[t, :8].sum()) * 100, 1), prob_playoff=round(float(prob[t, 8:24].sum()) * 100, 1),
                           prob_elim=round(float(prob[t, 24:].sum()) * 100, 1), prob_1=round(float(prob[t, 0]) * 100, 1),
                           probs_pos=[round(float(x) * 100, 1) for x in prob[t]],
                           ko_oitavas=round(float(ko["oitavas"][t]) * 100, 1), ko_quartas=round(float(ko["quartas"][t]) * 100, 1),
                           ko_semi=round(float(ko["semi"][t]) * 100, 1), ko_final=round(float(ko["final"][t]) * 100, 1),
                           ko_campeao=round(float(ko["campeao"][t]) * 100, 1)))
    with open(os.path.join(out, "tabela_projecao_media.csv"), "w", newline="", encoding="utf-8") as f:
        cols = ["pos", "clube", "briga", "P_atual", "P_final", "V", "GP", "GC", "SG", "GPF", "VF", "pts_medio", "pos_media",
                "prob_top8", "prob_playoff", "prob_elim"]
        w = csv.writer(f); w.writerow(cols); [w.writerow([r[k] for k in cols]) for r in tabela]
    with open(os.path.join(out, "jogos_restantes.csv"), "w", newline="", encoding="utf-8") as f:
        if jogos:
            cols = list(jogos[0].keys()); w = csv.writer(f); w.writerow(cols); [w.writerow([r[k] for k in cols]) for r in jogos]
    # ---- calibração (v6): grava previsões da próxima rodada antes dos jogos; Brier com os resultados disponíveis
    hist = d.setdefault("historico_previsoes", [])
    hk = lambda x: (str(x["rodada"]), x["mandante"], x["visitante"])
    ja = {hk(x) for x in hist}
    hoje = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y")
    novos = 0
    for j in [j for j in jogos if rodadas and j["rodada"] == rodadas[0]] + proximos:
        if hk(j) not in ja:
            mk_j = j.get("mercado")
            hist.append(dict(rodada=j["rodada"], data=j["data"], mandante=j["mandante"], visitante=j["visitante"],
                             p_mandante=j["p_mandante"], p_empate=j["p_empate"], p_visitante=j["p_visitante"],
                             p_modelo=j.get("p_modelo"),
                             p_mercado=[mk_j["p_mandante"], mk_j["p_empate"], mk_j["p_visitante"]] if mk_j else None,
                             peso_mercado=PESO_MERCADO if mk_j else 0, gravado_em=hoje, modelo=VERSAO, gm=None, gv=None)); novos += 1
    resd = {hk(x): x for x in d.get("resultados", [])}
    for c in mm.get("confrontos", []):
        for k_, jg in enumerate(c.get("jogos", [])):
            if jg.get("gm") is None: continue
            perna = "jogo único" if c["fase"] == "final" else ("ida" if k_ == 0 else "volta")
            resd[(f'{NOME_FASE[c["fase"]]} ({perna})', jg["mandante"], jg["visitante"])] = jg
    for x in hist:
        r_ = resd.get(hk(x))
        if r_ is not None and x.get("gm") is None: x["gm"], x["gv"] = r_["gm"], r_["gv"]
    bs = []
    for x in hist:
        if x.get("gm") is None: continue
        o = (1, 0, 0) if x["gm"] > x["gv"] else (0, 1, 0) if x["gm"] == x["gv"] else (0, 0, 1)
        p = (x["p_mandante"] / 100, x["p_empate"] / 100, x["p_visitante"] / 100)
        bs.append(sum((pi - oi) ** 2 for pi, oi in zip(p, o)))
    pend = [x for x in hist if x.get("gm") is None]
    calib = dict(n=len(bs), brier=round(sum(bs) / len(bs), 3) if bs else None, gravados=len(hist), pendentes=len(pend),
                 peso_mercado=PESO_MERCADO, mercado=info_peso,
                 rodadas_pend=sorted({str(x["rodada"]) for x in pend}), gravado_em=(pend[0]["gravado_em"] if pend else None))
    # evolução das chances (11/12/2026): uma entrada por base (data + rodada); a mesma base é substituída
    base_txt = f'{d["data_base"]} · {d["rodada_base"]}'
    hc = [x for x in d.get("historico_chances", []) if x.get("base") != base_txt or liga_acabou]
    if not liga_acabou: hc.append(dict(base=base_txt, rotulo=f'R{str(d["rodada_base"]).split("ª")[0]} {d["data_base"][:5]}',
                   chances={clubes[t]: [round(float(prob[t, :8].sum()) * 100, 1), round(float(prob[t, :24].sum()) * 100, 1)] for t in range(n)}))
    d["historico_chances"] = hc
    json.dump(d, open(dp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"historico_previsoes: +{novos} gravados, {len(hist)} no total, {len(bs)} com resultado")

    resumo = dict(data_base=d["data_base"], rodada_base=d["rodada_base"], lider=tabela[0]["clube"],
                  top8=[r["clube"] for r in tabela[:8]], eliminados=[r["clube"] for r in tabela[24:]],
                  tabela=[(r["pos"], r["clube"], r["P_final"]) for r in tabela])
    json.dump(resumo, open(os.path.join(out, "resumo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    agora = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M")
    D = dict(meta=dict(data_base=d["data_base"], rodada_base=d["rodada_base"], nota=d.get("nota_base", ""), fonte=d.get("fonte", ""),
                       N=N, gerado=agora, mu=round(mu, 3), casa=CASA, versao=VERSAO, calib=calib,
                       n_linhas=sum(1 for x in mk if x), linhas_fonte=LM.get("fonte", ""),
                       peso_mercado=PESO_MERCADO, liga_encerrada=liga_acabou), tabela=tabela, jogos=jogos, evol=evol, precisa=precisa, impactos=impactos[:6], historico=hc,
             forca={c: [round(float(fa), 4), round(float(fd), 4)] for c, fa, fd in zip(clubes, *forcas(st))},
             mata=dict(confrontos=conf_out, chaves_validas=validas, chave=mm.get("chave"), proximos=proximos))
    html = TEMPLATE.replace("__NSIM__", f"{N:,}".replace(",", ".")).replace("__DATA__", json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    open(os.path.join(out, "ucl_simulacao.html"), "w", encoding="utf-8").write(_versao_comum(html))
    print(json.dumps(resumo, ensure_ascii=False)[:600])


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
<title>Simulador da Champions</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Inter:wght@400;500;600&display=swap">
<style>
/* Layout: painel de placar — barra de filtros fixa no topo, cartões de resumo, gráficos em grade, tabela e jogos abaixo */
:root {
  --bg:#f3f5f2; --surface:#ffffff; --fg:#14211b; --muted:#5d6b64; --line:#dbe2dd; --faint:#c9d3cd;
  --accent:#0d3b8e; --gold:#b8860b; --g6:#1f63c6; --z4:#c2362b; --heat:15,122,74; --sel:#e8f3ec;
  --display:"Barlow Condensed","Arial Narrow",system-ui,sans-serif; --body:Inter,system-ui,-apple-system,"Segoe UI",sans-serif;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg:#0e1612; --surface:#15201a; --fg:#e6eee9; --muted:#93a39a; --line:#26342c; --faint:#33443a;
  --accent:#6ea8ff; --gold:#e0b53e; --g6:#6aa2f0; --z4:#f0756a; --heat:63,191,127; --sel:#1d3326; color-scheme:dark } }
:root[data-theme="dark"] { --bg:#0e1612; --surface:#15201a; --fg:#e6eee9; --muted:#93a39a; --line:#26342c; --faint:#33443a;
  --accent:#6ea8ff; --gold:#e0b53e; --g6:#6aa2f0; --z4:#f0756a; --heat:63,191,127; --sel:#1d3326; color-scheme:dark }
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
.clist .cl .nm, .card .big .cl .nm { white-space:normal; overflow-wrap:anywhere }
.card { overflow:hidden }
.card .big .cl { gap:10px } .card .big .badge { width:44px; height:44px; font-size:11px; --ring:4px }
.quick .opt .on { display:inline-flex; align-items:center; gap:5px; justify-content:center }
.quick .opt .on .badge { width:20px; height:20px; font-size:6.5px; box-shadow:none; --ring:2.5px }
.quick .opt .on > span:last-child { min-width:0; overflow:hidden; text-overflow:ellipsis }
.h2h { grid-column:1 / -1; font-size:.72rem; color:var(--muted); display:flex; flex-wrap:wrap; gap:6px; align-items:center; justify-content:center; text-align:center }
.chip.riv { color:var(--accent); border-color:var(--accent) }

.bracket { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:12px; align-items:start }
@media (max-width:980px) { .bracket { grid-template-columns:repeat(2,minmax(0,1fr)) } }
@media (max-width:560px) { .bracket { grid-template-columns:minmax(0,1fr) } }
@media (max-width:560px) { #ko-cards { grid-template-columns:minmax(0,1fr) } }
.bcol { display:grid; gap:8px; min-width:0; align-content:start }
.bcol h3 { font-size:.95rem }
.tie { border:1px solid var(--line); border-radius:8px; background:var(--surface); display:grid; overflow:hidden }
.tie button { all:unset; cursor:pointer; display:grid; grid-template-columns:minmax(0,1fr) auto; gap:6px; align-items:center; padding:6px 8px; font-size:.82rem }
.tie button + button { border-top:1px solid var(--line) }
.scores { display:flex; gap:6px; align-items:center; justify-content:center; padding:6px 8px; font-size:.8rem; color:var(--muted); flex-wrap:wrap }
.scores .scl { min-width:2.8em; font-weight:600 }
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
#p-ko-prox .rod, #ko-prox, #ko-prox li { min-width:0 } #ko-prox li { overflow:hidden } #ko-prox .teams { grid-template-columns:minmax(0,1fr) auto minmax(0,1fr) }
.tie .legs { font-size:.7rem; color:var(--muted); padding:4px 8px; border-top:1px dashed var(--line); font-variant-numeric:tabular-nums }
.tie .tag { font-size:.62rem; letter-spacing:.06em; text-transform:uppercase; color:var(--accent); font-weight:700; padding:4px 8px 0 }
.campeao { border:2px solid var(--gold); border-radius:10px; padding:10px; display:grid; gap:6px; justify-items:start }
@media (prefers-reduced-motion: no-preference) { .chart rect, .chart path { transition:opacity .2s } }

/* selos dentro de botões: padrão antigo (pedido de 09/12/2026) */
button .badge { width:26px; height:26px; --ring:0px; background:var(--pat0); color:var(--tx0); padding-top:var(--pt,0px);
  font:800 8.5px/1 var(--body); letter-spacing:.02em; border:1px solid rgba(0,0,0,.3); box-shadow:0 0 0 1px var(--line);
  text-shadow:0 0 2px var(--sh),0 0 2px var(--sh),0 0 3px var(--sh) }
.quick .opt .on .badge { width:18px; height:18px; font-size:6.5px; box-shadow:none }
/* sem borda e logo maior (10/12/2026) */
.badge.esc { background:none; border:0; box-shadow:none; border-radius:0; padding-top:0 }
.badge .sg { font:inherit; display:none }
/* nos botões continua o selo de sigla, sem borda (10/12/2026) */
button .badge.esc { background:var(--pat0); border-radius:50%; border:0; box-shadow:none; padding-top:var(--pt,0px) }
button .badge.esc img { display:none } button .badge.esc .sg { display:inline }
/* no mata-mata os botões mostram o logo (10/12/2026) */
#v-ko button .badge.esc { background:none; border-radius:0 } #v-ko button .badge.esc img { display:block } #v-ko button .badge.esc .sg { display:none }
.badge { cursor:pointer } button .badge { cursor:inherit }
.badge.esc img { width:100%; height:100%; object-fit:contain; display:block; filter:drop-shadow(0 1px 1px rgba(0,0,0,.18)) }
.tbl-wrap td.club .badge.esc { width:26px; height:26px }
/* celular (ajuste de 09/12/2026) */
@media (max-width:600px) {
  .filters { position:static; padding-block:6px; gap:6px }
  .filters select, .filters button { font-size:.9rem }
  .cards { grid-template-columns:minmax(0,1fr) }
  .card .big { font-size:1.5rem }
  .card .big .cl .nm { overflow-wrap:normal; word-break:normal }
  .clist .cl .nm { overflow-wrap:normal; word-break:normal }
  #base-txt { display:-webkit-box; -webkit-line-clamp:4; -webkit-box-orient:vertical; overflow:hidden; cursor:pointer }
  #base-txt.aberto { display:block; -webkit-line-clamp:unset }
  .dica-arraste { display:block; font-size:.78rem; color:var(--muted); margin:0 0 6px }
  /* posição e clube fixos ao arrastar a tabela (ajuste de 10/12/2026) */
  .tbl-wrap table:not(.heat) td.pos, .tbl-wrap table:not(.heat):has(td.pos) thead th:first-child { position:sticky; left:0; z-index:2; background:var(--surface); width:34px; min-width:34px; max-width:34px }
  .tbl-wrap table:not(.heat) td.pos + td.club, .tbl-wrap table:not(.heat):has(td.pos) thead th:nth-child(2) { position:sticky; left:34px; z-index:1; background:var(--surface); box-shadow:inset -1px 0 0 var(--line) }
  .tbl-wrap table:not(.heat) tr.sel td.pos, .tbl-wrap table:not(.heat) tr.sel td.club { background:var(--sel) }
  .tbl-wrap table:not(.heat) td.pos { border-left:0; padding-left:7px; box-shadow:inset 4px 0 0 var(--zc,transparent) }
  tr.z-tit td.pos { --zc:var(--gold) } tr.z-g6 td.pos { --zc:var(--g6) } tr.z-z4 td.pos { --zc:var(--z4) }
  /* nomes dos clubes mais estreitos nas tabelas (ajuste de 10/12/2026) */
  .tbl-wrap th, .tbl-wrap td { padding-left:4px; padding-right:4px }
  .tbl-wrap td.pos { font-size:1rem; padding-right:3px }
  .tbl-wrap td.club { white-space:normal; font-size:.86rem; line-height:1.15 }
  .tbl-wrap td.club .cl { gap:5px }
  .tbl-wrap td.club .nm { white-space:normal; overflow:visible; text-overflow:clip; width:6em; max-width:6em; overflow-wrap:break-word }
  .tbl-wrap td.club .badge { width:22px; height:22px; font-size:6px; --ring:2px }
  table.heat td.club { padding-left:5px; padding-right:5px }
}
.dica-arraste { display:none }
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
.prec .pr { display:grid; grid-template-columns:minmax(0,1fr) auto auto auto; gap:10px; align-items:center; font-size:.84rem; padding:5px 0; border-top:1px solid var(--line); cursor:pointer }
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
  /* tabela: só #, Clube, Pts, Top 8 e Playoff; o resto aparece ao tocar no clube */
  #p-tabela th:nth-child(4), #p-tabela td:nth-child(4), #p-tabela th:nth-child(5), #p-tabela td:nth-child(5),
  #p-tabela th:nth-child(6), #p-tabela td:nth-child(6), #p-tabela th:nth-child(7), #p-tabela td:nth-child(7),
  #p-tabela th:nth-child(8), #p-tabela td:nth-child(8), #p-tabela th:nth-child(11), #p-tabela td:nth-child(11) { display:none }
  #p-tabela td:nth-child(9) { font-weight:700; color:var(--accent) }
  #p-tabela table, #sim-tbl { font-size:.85rem } #p-tabela td, #p-tabela th, #sim-tbl td, #sim-tbl th { padding-left:4px !important; padding-right:4px !important }
  .prec .pr .v, .prec .pr .d, .prec .pr .e { min-width:3.7em !important }
  #tb-sim td:nth-child(4), #tb-sim td:nth-child(5), #sim-tbl th:nth-child(4), #sim-tbl th:nth-child(5) { display:none }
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
.prec .pr .e { font-variant-numeric:tabular-nums; text-align:right; min-width:4.4em; color:var(--muted) }
.evol .tog { display:flex; gap:6px }
.evol .tog button[aria-pressed="true"] { background:var(--accent); border-color:var(--accent); color:var(--surface) }
.imp th:not(:first-child), .imp td:not(:first-child) { width:18% !important }
</style>
<script>document.documentElement.dataset.liga = "champions"; document.documentElement.dataset.theme = "dark";</script>
<link rel="stylesheet" href="../comum/app.css">
<link rel="stylesheet" href="../comum/liga.css">
<link rel="icon" type="image/png" href="../logos/icones/champions.png">
<script>/* sem @ com PIN, o palpite não fica guardado: a página recarregada começa em branco (01/01/2027) */
try { if (!localStorage.getItem('palpites-usuario') || !/^[0-9]{4}$/.test(localStorage.getItem('palpites-pin') || '')) for (const k of ["ucl-sim:2026-27", "ucl-ko:2026-27", "ucl-sorteio:2026-27"]) localStorage.removeItem(k); } catch (e) {}</script>
<script type="application/json" id="br-data">__DATA__</script>
<div class="wrap">
  <header>
    <a class="app-home" href="../"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>Tabelas e simuladores</a>
    <div class="eyebrow" id="eyebrow">UEFA Champions League 2026-27 · fase de liga · média de __NSIM__ simulações</div>
    <h1 id="titulo">Champions League: fase de liga</h1>
    <details class="base"><summary id="base-sum">Atualizado</summary><p class="sub" id="base-txt"></p></details>
  </header>

  <div class="tabs" role="tablist" aria-label="Seções">
    <button type="button" class="tab" role="tab" id="tab-proj" aria-controls="v-proj" aria-selected="true">Projeção</button>
    <button type="button" class="tab" role="tab" id="tab-sim" aria-controls="v-sim" aria-selected="false">Simulador</button>
    <button type="button" class="tab" role="tab" id="tab-ko" aria-controls="v-ko" aria-selected="false">Mata-mata</button>
  </div>

  <div class="filters" role="search">
    <label for="f-time">Time<select id="f-time"><option value="">Todos os times</option></select></label>
    <label for="f-rod">Rodada<select id="f-rod"><option value="">Todas as rodadas</option></select></label>
    <button type="button" id="f-reset">Limpar</button>
    <span class="state" id="f-state"></span>
  </div>

  <div class="view" id="v-proj" role="tabpanel" aria-labelledby="tab-proj">
    <div class="cards" id="cards"></div>
    <section class="panel" id="p-jogos" hidden>
      <h2 id="jt-tit">Jogos</h2>
      <div class="jt" id="jt"></div>
    </section>

    <section class="panel" id="p-prec" hidden>
      <h2 id="prec-tit">O que cada time precisa</h2>
      <p class="sub">Chance de top 8 (direto às oitavas) e, embaixo, de top 24 (vaga no playoff) conforme o resultado do jogo da próxima rodada, nas __NSIM__ fases de liga sorteadas. Toque num clube para filtrar.</p>
      <div class="prec" id="prec"></div>
    </section>
    <section class="panel" id="p-imp" hidden>
      <h2 id="imp-tit">Jogos que mais mexem</h2>
      <p class="sub">Os jogos da próxima rodada que mais mudam as chances de top 8 e de top 24, somando todos os clubes. Em cada linha, a chance indicada (top 8 ou top 24) conforme o resultado.</p>
      <div class="imp-list" id="imp"></div>
    </section>
    <section class="panel evol" id="p-evol" hidden>
      <h2 id="evol-tit">Evolução das chances</h2>
      <div class="tog"><button type="button" class="btn" id="ev-8" aria-pressed="false">Top 8</button><button type="button" class="btn" id="ev-24" aria-pressed="true">Top 24</button></div>
      <p class="sub" id="evol-sub"></p>
      <div id="evol"></div>
      <div class="leg" id="evol-leg"></div>
    </section>
    <p class="sub so-cel">Na tabela do celular aparecem só os pontos e as chances de top 8 e de playoff. Toque num clube para ver a projeção completa.</p>
    <section class="panel" id="p-tabela">
      <h2>Tabela</h2>
      <p class="sub" id="s-tabela"></p>
      <div class="legend"><span style="--c:var(--gold)">Líder</span><span style="--c:var(--g6)">Top 8 (direto às oitavas)</span><span style="--c:var(--muted)">9º–24º (playoff)</span><span style="--c:var(--z4)">25º–36º (eliminado)</span></div>
      <div class="tbl-wrap"><table>
        <thead><tr><th>#</th><th class="l">Clube</th><th>Pts</th><th>J</th><th>V-E-D</th><th>SG</th><th class="l">Briga por</th><th>Final proj.</th><th>Top 8</th><th>Playoff</th><th>Fora</th></tr></thead>
        <tbody id="tb"></tbody>
      </table></div>
      <p class="sub">"Final proj." são os pontos ao fim da 8ª rodada em número cheio, a partir da média de __NSIM__ fases de liga sorteadas, arredondados de forma que a liga feche (vitórias somadas = derrotas somadas); a posição segue esses pontos (empate: saldo e depois a média). Top 8, Playoff (9º–24º) e Fora (25º–36º) são as chances em __NSIM__ fases de liga sorteadas. Clique num time para filtrar.</p>
    </section>
  </div>

  <div class="view" id="v-sim" role="tabpanel" aria-labelledby="tab-sim" hidden>
    <section class="panel" id="p-sim-head">
      <h2>Simulador</h2>
      <p class="sub">Toque no resultado ou digite o placar. A tabela muda na hora.</p>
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
      <div class="sim-bar" id="sim-bar" title="Toque para ver a tabela completa"></div>
      <div class="sim-side">
        <div class="mini-cards" id="sim-cards"></div>
        <section class="panel">
          <h2>Sua tabela</h2>
          <div class="tbl-wrap"><table id="sim-tbl">
            <thead><tr><th>#</th><th class="l">Clube</th><th>Pts</th><th>J</th><th>V-E-D</th><th>SG</th><th>Mov.</th></tr></thead>
            <tbody id="tb-sim"></tbody>
          </table></div>
          <p class="sub">"Mov." compara com a posição na tabela atual. Desempate (regulamento 2026/27, art. 18): pontos, saldo, gols marcados, gols marcados fora, vitórias, vitórias fora.</p>
        </section>
      </div>
    </div>
  </div>

  <div class="view" id="v-ko" role="tabpanel" aria-labelledby="tab-ko" hidden>
    <div class="cards" id="ko-cards"></div>
    <section class="panel" id="p-ko-prox" hidden>
      <h2>Próximos jogos do mata-mata</h2>
      <p class="sub">Chance de cada resultado no tempo normal (mandante, empate, visitante). Jogos com cotação publicada misturam o modelo com o mercado.</p>
      <div class="rod"><ul id="ko-prox"></ul></div>
    </section>
    <section class="panel">
      <h2>Chave do mata-mata</h2>
      <p class="sub">Chave montada com as regras do regulamento: pares de posições no playoff (9º/10º x 23º/24º, 11º/12º x 21º/22º, 13º/14º x 19º/20º, 15º/16º x 17º/18º), vencedores contra 7º/8º, 5º/6º, 3º/4º e 1º/2º nas oitavas, 1º e 2º em lados opostos. O que a UEFA decide no sorteio (quem pega quem dentro de cada par e de que lado fica cada um) aparece como uma das possibilidades; "Sortear chave" mostra outra. Depois do sorteio real, os confrontos e placares reais ficam fixos. Clique em quem avança em cada confronto (clique de novo para desfazer). A porcentagem é a chance de cada time avançar. A volta é na casa de quem tem a melhor posição de chave (quem elimina um cabeça herda a posição dele); final em jogo único.</p>
      <div class="sim-tools">
        <button type="button" class="btn pri" id="ko-fill-empty">Completar vazios com a projeção</button>
        <button type="button" class="btn" id="ko-sorteia" title="Cada clique sorteia de novo todos os confrontos, pelas chances de cada um">Sortear resultados</button>
        <button type="button" class="btn" id="ko-clear">Limpar tudo</button>
        <button type="button" class="btn" id="ko-draw" title="Sorteia de novo o que a UEFA ainda vai sortear">Sortear chave</button>
        <span class="sub" id="ko-aviso"></span>
      </div>
      <div class="bracket ko" id="bracket"></div>
    </section>
    <section class="panel">
      <h2>Chance de chegar a cada fase</h2>
      <p class="sub">Em __NSIM__ simulações completas: fase de liga e, a partir dela, o mata-mata inteiro.</p>
      <div class="tbl-wrap"><table>
        <thead><tr><th class="l">Clube</th><th>Top 8</th><th>Oitavas</th><th>Quartas</th><th>Semi</th><th>Final</th><th>Campeão</th></tr></thead>
        <tbody id="tb-ko"></tbody>
      </table></div>
    </section>
  </div>

  <details class="method" id="metodo">
    <summary>Como a simulação funciona</summary>
    <p id="m1"></p>
    <p>Simulador: Clique no resultado de cada jogo (a porcentagem é a chance na simulação) ou digite o placar, e veja a tabela final mudar na hora. "Sortear resultados" sorteia todos os jogos restantes pelas chances de cada um; a cada clique sai uma fase de liga diferente. Clique de novo na mesma opção para limpar o palpite. Jogos sem palpite ficam de fora. Sem entrar com um @, o que você preenche some ao recarregar a página; com o @ e o PIN (campo logo abaixo dos botões), fica salvo e aparece em qualquer aparelho. Para guardar os palpites e ver em qualquer aparelho, entre com um @ e um PIN de 4 números (criado na primeira vez, sem e-mail) no campo do Simulador; cada mudança é salva sozinha.</p>
    <p>"O que cada time precisa" e "Jogos que mais mexem": nas __NSIM__ fases de liga sorteadas, separadas pelo resultado de cada jogo da próxima rodada (vitória do mandante, empate, vitória do visitante), compara a chance de top 8 e de top 24 de cada clube. "Garante" quer dizer que aconteceu em todas as fases sorteadas com aquele resultado (quase certo, não matemático).</p>
    <p>Tabela projetada: é a média das __NSIM__ fases de liga sorteadas. "Final proj." mostra os pontos de cada time em número cheio: vitórias, empates, derrotas e gols médios são arredondados de forma que a conta da liga feche (cada vitória projetada é a derrota de um adversário, empates aos pares, gols marcados = gols sofridos) e os pontos saem de 3 × vitórias + empates. A posição segue esses pontos; empatou, decide o saldo e depois a média exata. Os cartões e a chave do mata-mata com base "Projeção" seguem essa ordem. O placar que aparece em cada jogo é só o resultado mais frequente daquele jogo (também usado nos botões de projeção do Simulador), não entra na tabela projetada.</p>
    <p>Força de cada time: uma base que vem do pote do sorteio (que reflete o coeficiente UEFA dos últimos 5 anos) e da força da liga do país, mesclada com o desempenho nesta Champions (gols feitos e sofridos por jogo). Com 4 jogos disputados, a fase na competição vale 29% e a base 71%; esse peso cresce a cada rodada. Calibração de 14/12/2026: refazendo a previsão dos 108 jogos das rodadas 1 a 6, cada uma só com o que se sabia antes da rodada, o modelo teve Brier 0,528 (chutar 1/3 para tudo dá 0,667); as rodadas 5 e 6 foram as mais imprevisíveis da fase.</p>
    <p>Motivação: antes de cada rodada, o modelo vê pela tabela o que cada time ainda disputa. Quem briga por vaga (top 8 ou top 24) joga com ataque 6% maior e defesa 6% mais firme; quem já está eliminado joga com ataque 5% menor e defesa 5% mais vulnerável. Quem já garantiu o top 8 não sofre redução, porque a posição de 1º a 8º ainda define o lado da chave e o mando no jogo de volta.</p>
    <p>Confronto direto: cada jogo leva em conta o histórico oficial entre os dois clubes (retrospecto geral, em casa, últimos jogos e mata-matas e finais europeias, com decisões recentes valendo mais). O efeito total no gol esperado de cada time fica limitado a 5% para mais ou para menos. Clubes que nunca se enfrentaram ficam neutros. Mata-mata: a partir de cada uma das __NSIM__ fases de liga sorteadas, o modelo joga o playoff, oitavas, quartas, semifinal e final, com a força de cada time ao fim da fase de liga.</p>
    <p>Classificação e desempate, conforme o Regulamento da UEFA Champions League 2026/27 (art. 18, em vigor desde 29/07/2026): pontos; saldo de gols; gols marcados; gols marcados fora de casa; vitórias; vitórias fora de casa. Gols e vitórias fora são contados em cada sorteio e no Simulador; se ainda assim houver empate, o modelo sorteia. Top 8 vai direto às oitavas, 9º a 24º disputam os playoffs, 25º a 36º estão fora.</p>
    <p id="m-mercado"></p>
    <p id="m-calib"></p>
    <p>É uma estimativa estatística, não uma previsão: lesões, escalações, viagens e rodízio de elenco por causa das ligas nacionais não entram no modelo.</p>
    <p id="m-versao" class="cnt"></p>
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
  const zona = (p) => p === 1 ? 'z-tit' : p <= 8 ? 'z-g6' : p >= 25 ? 'z-z4' : '';
  const zcor = (p) => p === 1 ? 'var(--gold)' : p <= 8 ? 'var(--g6)' : p >= 25 ? 'var(--z4)' : 'var(--muted)';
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


  // ---- selos dos clubes: anel com o padrão da camisa titular, miolo liso com a sigla (não são os escudos oficiais)
  const hoops = (a, b) => `repeating-linear-gradient(180deg,${a} 0 4.33px,${b} 4.33px 8.66px)`;
  const listras = (a, b) => `repeating-linear-gradient(90deg,${a} 0 4.33px,${b} 4.33px 8.66px)`;
  const tri = (a, b) => `repeating-linear-gradient(90deg,${a} 0 4px,#fff 4px 5.2px,${b} 5.2px 9.2px,#fff 9.2px 10.4px)`;
  const faixa = (bg, ...cs) => { let s = `linear-gradient(180deg,${bg} 0 14%`, p = 14; for (const c of cs) { s += `,${c} ${p}% ${p + 12}%`; p += 12; } return s + `,${bg} ${p}%)`; };
  const half = (a, b) => `linear-gradient(90deg,${a} 0 50%,${b} 50%)`;
  // [sigla, anel (padrão da camisa titular), cor da sigla, miolo]
  const SELO = {
    'Paris Saint-Germain': ['PSG', 'linear-gradient(90deg,#0B1F4B 0 36%,#E30613 36% 64%,#0B1F4B 64%)', '#fff', '#0B1F4B'],
    'Real Madrid': ['RMA', '#fff', '#1B3B8C', '#fff'], 'Arsenal': ['ARS', '#DB0007', '#fff', '#7a0000'],
    'Como': ['COM', '#1A4B9C', '#fff', '#0d254e'], 'Barcelona': ['BAR', listras('#A50044', '#004D98'), '#fff', '#111'],
    'Aston Villa': ['AVL', '#670E36', '#95BFE5', '#2a0516'], 'Manchester City': ['MCI', '#6CABDD', '#1C2C5B', '#6CABDD'],
    'Liverpool': ['LIV', '#C8102E', '#fff', '#6b0818'], 'Club Brugge': ['BRU', listras('#0A0A0A', '#0057B8'), '#fff', '#000'],
    'Sporting CP': ['SCP', hoops('#00A651', '#fff'), '#fff', '#00552a'], 'Real Betis': ['BET', listras('#00954C', '#fff'), '#fff', '#00552a'],
    'Borussia Dortmund': ['BVB', '#FDE100', '#111', '#FDE100'], 'Bayern Munich': ['FCB', '#DC052D', '#fff', '#7a0318'],
    'Stuttgart': ['VFB', faixa('#fff', '#E32219'), '#E32219', '#fff', 1], 'Inter Milan': ['INT', listras('#0068A8', '#111'), '#fff', '#000'],
    'LASK': ['LAS', listras('#111', '#fff'), '#fff', '#111'], 'Manchester United': ['MUN', '#DA291C', '#fff', '#7a1610'],
    'Galatasaray': ['GAL', half('#A90432', '#FDB912'), '#fff', '#5a0219'], 'Fenerbahce': ['FEN', listras('#002D72', '#FFED00'), '#fff', '#001a42'],
    'Roma': ['ROM', '#8E1F2F', '#F0BC42', '#4a0f18'], 'Shakhtar Donetsk': ['SHK', listras('#F26522', '#111'), '#fff', '#111'],
    'Viking': ['VIK', '#00205B', '#fff', '#00102e'], 'Atletico Madrid': ['ATM', listras('#CB3524', '#fff'), '#fff', '#6e1c13'],
    'PSV Eindhoven': ['PSV', listras('#E30613', '#fff'), '#fff', '#7a0309'], 'Bodo/Glimt': ['BOD', '#FFE500', '#111', '#FFE500'],
    'Porto': ['POR', listras('#0A3C8C', '#fff'), '#fff', '#051e46'], 'Napoli': ['NAP', '#12A0D7', '#fff', '#09506b'],
    'Villarreal': ['VIL', '#FFE667', '#005187', '#FFE667'], 'AEK Athens': ['AEK', '#FFD700', '#111', '#FFD700'],
    'RB Leipzig': ['RBL', '#fff', '#DD0741', '#fff'], 'Sabah': ['SAB', '#0A2A66', '#fff', '#051533'],
    'Feyenoord': ['FEY', half('#fff', '#E2001A'), '#111', '#fff'], 'Lens': ['RCL', listras('#FFD100', '#E30613'), '#fff', '#7a0309'],
    'Slavia Prague': ['SLA', half('#E30613', '#fff'), '#111', '#fff'], 'Lille': ['LIL', '#E01E13', '#fff', '#701009'],
    'Slovan Bratislava': ['SLO', '#6CABDD', '#0B1F4B', '#6CABDD']
  };
  // miolo (cor principal lisa) e cor da sigla de cada clube
  const MIOLO = {
    'Real Madrid': ['#fff', '#1B3B8C'], 'Barcelona': ['#A50044', '#fff'], 'Paris Saint-Germain': ['#0B1F4B', '#fff'],
    'Borussia Dortmund': ['#FDE100', '#111'], 'Liverpool': ['#C8102E', '#fff'], 'Real Betis': ['#00954C', '#fff'],
    'Como': ['#1A4B9C', '#fff'], 'Arsenal': ['#DB0007', '#fff'], 'Stuttgart': ['#fff', '#E32219'], 'Viking': ['#00205B', '#fff'],
    'Shakhtar Donetsk': ['#F26522', '#111'], 'LASK': ['#111', '#fff'], 'Bodo/Glimt': ['#FFE500', '#111'], 'PSV Eindhoven': ['#E30613', '#fff'],
    'Lens': ['#E30613', '#FFD100'], 'Slavia Prague': ['#fff', '#E30613'], 'AEK Athens': ['#FFD700', '#111'], 'Feyenoord': ['#E2001A', '#fff'],
    'Sabah': ['#0A2A66', '#fff'], 'Slovan Bratislava': ['#6CABDD', '#0B1F4B'], 'Sporting CP': ['#00A651', '#fff'], 'Aston Villa': ['#670E36', '#95BFE5'],
    'Manchester City': ['#6CABDD', '#1C2C5B'], 'Galatasaray': ['#A90432', '#FDB912'], 'Inter Milan': ['#0068A8', '#fff'], 'Porto': ['#0A3C8C', '#fff'],
    'Club Brugge': ['#0057B8', '#fff'], 'Villarreal': ['#FFE667', '#005187'], 'Fenerbahce': ['#002D72', '#FFED00'], 'Bayern Munich': ['#DC052D', '#fff'],
    'Atletico Madrid': ['#CB3524', '#fff'], 'Manchester United': ['#DA291C', '#fff'], 'Napoli': ['#12A0D7', '#fff'], 'RB Leipzig': ['#fff', '#DD0741'],
    'Lille': ['#E01E13', '#fff'], 'Roma': ['#8E1F2F', '#F0BC42']
  };
  const ANEL = { 'Real Madrid': '#C9A227', 'RB Leipzig': 'linear-gradient(90deg,#DD0741 0 50%,#0C2043 50%)', 'Stuttgart': '#E32219' };
  function selo(c) {
    const b = SELO[c] || [c.slice(0, 3).toUpperCase(), '#888', '#fff', '#333'];
    const m = MIOLO[c] || [b[3], b[2]];
    const s = [b[0], ANEL[c] || b[1], m[1], m[0]];
    const sp = el('span', { class: 'badge', 'aria-hidden': 'true', title: c, style: `--pat:${s[1]};--tx:${s[2]};--in:${s[3]};--pat0:${b[1]};--tx0:${b[2]};--sh:${b[3]};--pt:${b[4] ? '7px' : '0px'}` }, null, s[0]);
    if (ESC[c]) {  // escudo do clube dentro do anel colorido (10/12/2026); se a imagem falhar, volta a sigla
      sp.classList.add('esc'); sp.textContent = ''; el('b', { class: 'sg' }, sp, s[0]);
      const im = el('img', { src: ESC[c], alt: '', loading: 'lazy', decoding: 'async' }, sp);
      im.onerror = () => { sp.classList.remove('esc'); sp.textContent = s[0]; };
    }
    // clicar no logo/selo filtra o time (10/12/2026); dentro de botões vale a ação do botão
    sp.addEventListener('click', (e) => { if (sp.closest('button, select, a')) return; e.stopPropagation(); const liga = st.time !== c; setTime(c); if (liga) window.scrollTo({ top: 0, behavior: 'smooth' }); });
    return sp;
  }
  // escudos baixados pela automação (champions/escudos/escudos.json)
  let ESC = {};
  try { fetch('escudos/escudos.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : {})).then((m) => { if (m && Object.keys(m).length) { ESC = m; render(); } }).catch(() => {}); } catch (e) {}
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
    const h = decodeURIComponent(location.hash.slice(1)); if (h.startsWith('p=')) return;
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
  $('base-txt').textContent = `Base: classificação de ${M.data_base}, (${M.rodada_base})${M.nota ? ' (' + M.nota + ')' : ''}. Cada um dos ${D.jogos.length} jogos restantes foi sorteado ${ptn(M.N)} vezes, rodada a rodada. Fonte: ${M.fonte}.${M.n_linhas ? ' Cotações: ' + M.linhas_fonte + '.' : ''} Atualizado em ${M.gerado} (Brasília).`;
  $('base-sum').textContent = `Atualizado em ${M.gerado.replace(/ (\d\d):(\d\d)$/, ' às $1h$2')} · ${String(M.rodada_base).split(' ')[0]} rodada`;

  try {
    const bt = $('base-txt'); bt.title = 'Toque para ver o texto todo'; bt.onclick = () => bt.classList.toggle('aberto');
    const poeDicas = () => document.querySelectorAll('.tbl-wrap').forEach((w) => {
      const tem = w.previousElementSibling && w.previousElementSibling.classList.contains('dica-arraste');
      if (w.scrollWidth > w.clientWidth + 4 && !tem) { const p = document.createElement('p'); p.className = 'dica-arraste'; p.textContent = 'Arraste a tabela para o lado para ver todas as colunas →'; w.before(p); }
    });
    poeDicas(); new MutationObserver(poeDicas).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['hidden', 'class', 'style'] }); window.addEventListener('resize', poeDicas);
  } catch (e) {}
  $('m1').textContent = `As rodadas são simuladas em ordem, ${ptn(M.N)} vezes: em cada fase de liga sorteada, os gols de cada jogo seguem uma distribuição de Poisson e a fase dos times é atualizada antes da rodada seguinte. Média de gols usada: ${M.mu.toLocaleString('pt-BR')} por time por jogo, com 15% a mais para o mandante.`;
  const dec = (x, n = 1) => Number(x).toLocaleString('pt-BR', { minimumFractionDigits: n, maximumFractionDigits: n });
  const C = M.calib || {};
  const rotRod = (r) => /^\d+$/.test(String(r)) ? r + 'ª rodada' : String(r);
  const CM = C.mercado || {};
  $('m-calib').textContent = (C.n ? `Acerto do modelo até agora: ${C.n} jogos, Brier ${dec(C.brier, 3)} (quanto menor, melhor; chutar 1/3 para tudo dá 0,667).` + (C.pendentes ? ` Previsões de mais ${C.pendentes} jogos já gravadas antes de serem disputados.` : '')
    : `Acerto do modelo: as chances dos ${C.pendentes || 0} jogos (${(C.rodadas_pend || []).map(rotRod).join(', ')}) foram gravadas em ${C.gravado_em || M.gerado.slice(0, 10)}, antes dos jogos. Quando houver resultados, aparece aqui o Brier médio (quanto menor, melhor; chutar 1/3 para tudo dá 0,667).`)
    + (CM.n ? ` Modelo x mercado (desde 14/12/2026, ${CM.n} jogos com cotação já disputados): só o modelo teria Brier ${dec(CM.brier_modelo, 3)}, só o mercado ${dec(CM.brier_mercado, 3)} e a melhor mistura ${dec(CM.brier_mistura, 3)}.` : '');
  $('m-versao').textContent = `Modelo ${M.versao || ''}.`;
  $('m-mercado').textContent = M.n_linhas ? `Mercado: nos ${M.n_linhas} jogos com cotação publicada, as cotações (1, X, 2) viram chances e o gol esperado usado é ${Math.round(100 - 100 * (M.peso_mercado ?? 0.5))}% do modelo e ${Math.round(100 * (M.peso_mercado ?? 0.5))}% do que o mercado indica. Esse peso é ajustado sozinho: a cada jogo disputado, o modelo compara quem acertou mais (o próprio modelo ou o mercado) e move o peso aos poucos, entre 25% e 85% (começa em 50%). Fonte: ${M.linhas_fonte}. Jogos sem cotação usam só o modelo.` : 'Mercado: nenhuma cotação publicada para os próximos jogos nesta atualização; todos os jogos usam só o modelo. As cotações costumam sair poucos dias antes de cada rodada.';

  // ---- briga por
  const CHIP = { 'Top 8': 'g6', 'Top 8 / Playoff': 'tit', 'Vaga no playoff': 'z4', 'Top 8 garantido': 'camp', 'Eliminado': 'reb', 'Playoff garantido': '' };
  const chip = (parent, txt) => el('span', { class: 'chip ' + (CHIP[txt] ?? '') }, parent, txt);
  const baseTab = D.evol[baseR];
  const posFinal = Object.fromEntries(D.tabela.map((r) => [r.clube, r.pos]));

  // ---- cartões
  function cards() {
    const box = $('cards'); box.replaceChildren();
    const card = (cls, lbl, big, small) => { const c = el('div', { class: 'card ' + cls }, box); el('div', { class: 'lbl' }, c, lbl); if (big !== null) el('div', { class: 'big' }, c, big); if (small) el('div', { class: 'small' }, c, small); return c; };
    if (!st.time) {
      const lid = D.tabela[0];
      const c0 = card('gold', 'Líder projetado', null, `${lid.P_final} pontos na projeção · ${pct(lid.prob_1)} de chance de terminar em 1º`);
      const bg = el('div', { class: 'big' }); nome(bg, lid.clube); c0.insertBefore(bg, c0.lastChild);
      lista(card('blue', 'Top 8 projetado', null, null), D.tabela.slice(0, 8).map((r) => r.clube));
      lista(card('red', 'Eliminados projetados', null, null), D.tabela.slice(24).map((r) => r.clube));
    } else {
      const f = final[st.time], b = baseTab.find((x) => x.clube === st.time);
      const c1 = card(f.pos === 1 ? 'gold' : '', 'Hoje → fim (projeção)', `${b.pos}º → ${f.pos}º`, `${b.P} → ${f.P_final} pontos`);
      const c2 = card('', 'Briga por', null, null); const d2 = el('div', { class: 'clist' }, c2); nome(d2, st.time); chip(d2, f.briga);
      card('', 'Chance de terminar em 1º', pct(f.prob_1), `Pote ${f.pote} · ${f.pais}`);
      card('blue', 'Chance de top 8', pct(f.prob_top8), `Posição mais provável: ${f.probs_pos.indexOf(Math.max(...f.probs_pos)) + 1}º`);
      card('red', 'Chance de eliminação', pct(f.prob_elim), `Playoff (9º–24º): ${pct(f.prob_playoff)}`);
      const x = (D.precisa || {})[st.time];
      if (x) card('blue', `${x.rodada}ª rodada: ${x.casa ? 'vs' : '@'} ${x.adv}`, `${pct(x.t8[0])} / ${pct(x.t8[2])}`, `Top 8 vencendo / perdendo (top 24: ${pct(x.t24[0])} / ${pct(x.t24[2])})`);
    }
  }

  // ---- tabela (atual + projeção)
  function tabelaPrincipal() {
    $('s-tabela').textContent = `Classificação real de ${M.data_base}, com a projeção até o fim da fase de liga ao lado.`;
    const tb = $('tb'); tb.replaceChildren();
    for (const r of baseTab) {
      const f = final[r.clube];
      const tr = el('tr', { class: zona(r.pos) + (st.time === r.clube ? ' sel' : '') }, tb);
      el('td', { class: 'pos' }, tr, r.pos); cel(tr, r.clube);
      el('td', { class: 'strong' }, tr, r.P); el('td', {}, tr, r.J); el('td', {}, tr, `${r.V}-${r.E}-${r.D}`);
      el('td', {}, tr, r.SG > 0 ? '+' + r.SG : r.SG);
      chip(el('td', { class: 'l' }, tr), f.briga);
      const mov = r.pos - f.pos;
      const tdp = el('td', {}, tr); el('span', { class: 'strong' }, tdp, f.P_final + ' · ' + f.pos + 'º ');
      el('span', { class: mov > 0 ? 'up' : mov < 0 ? 'down' : 'muted' }, tdp, mov > 0 ? '▲' + mov : mov < 0 ? '▼' + (-mov) : '');
      el('td', {}, tr, pct(f.prob_top8)); el('td', {}, tr, pct(f.prob_playoff)); el('td', {}, tr, pct(f.prob_elim));
      tr.addEventListener('click', () => setTime(r.clube));
    }
  }

  // ---- chance de cada posição (ordem da tabela de hoje)
  function heat() {
    const hh = $('hh'); hh.replaceChildren(); const tr0 = el('tr', {}, hh);
    el('th', {}, tr0, '#'); el('th', { class: 'l' }, tr0, 'Clube'); el('th', {}, tr0, 'Pts');
    for (let i = 1; i <= 20; i++) el('th', { style: `color:${i === 1 || i <= 6 || i >= 17 ? zcor(i) : 'var(--muted)'}` }, tr0, i + 'º');
    const hb = $('hb'); hb.replaceChildren();
    for (const r of baseTab) {
      const f = final[r.clube];
      const tr = el('tr', { class: zona(r.pos) + (st.time === r.clube ? ' sel' : '') }, hb);
      el('td', { class: 'pos' }, tr, r.pos); cel(tr, r.clube); el('td', { class: 'strong' }, tr, r.P);
      f.probs_pos.forEach((p, i) => el('td', { class: 'hm' + (i + 1 === r.pos ? ' cur' : ''), style: `--a:${Math.min(p / 60, 1).toFixed(2)}`, title: `${r.clube} em ${i + 1}º: ${pct(p)}` }, tr, p < 0.5 ? '' : Math.round(p)));
      tr.addEventListener('click', () => setTime(r.clube));
    }
  }

  function textoConfronto(j) {
    const cf = j.confronto; if (!cf) return '';
    if (!cf.jogos) return 'Primeiro confronto oficial entre os dois · peso do confronto: neutro';
    const p = [`Histórico (${j.mandante}): ${cf.jogos} jogos, ${cf.geral}`];
    if (cf.casa) p.push(`em casa ${cf.casa}`);
    if (cf.n_recentes) p.push(`últimos ${cf.n_recentes}: ${cf.recentes}`);
    if (cf.decisivos) p.push(`mata-matas ${cf.decisivos}`);
    const v = cf.vantagem, quem = v > 0 ? j.mandante : j.visitante;
    p.push(Math.abs(v) < 1 ? 'peso do confronto: neutro' : `peso do confronto: ${quem} +${Math.abs(v).toLocaleString('pt-BR')}% de gols esperados`);
    return p.join(' · ');
  }

  function textoMercado(j) {
    const m = j.mercado; if (!m) return '';
    const f = (x) => Math.round(x) + '%';
    return `Mercado (${m.fonte}): ${j.mandante} ${f(m.p_mandante)} · empate ${f(m.p_empate)} · ${j.visitante} ${f(m.p_visitante)} · entra com 50% no cálculo deste jogo`;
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
      if (j.mercado) el('div', { class: 'h2h' }, row, textoMercado(j));
    }
  }

  // ---- abas
  let aba = 'proj';
  try { aba = ['sim', 'ko'].includes(localStorage.getItem('ucl-aba')) ? localStorage.getItem('ucl-aba') : 'proj'; } catch (e) {}
  function setAba(a) {
    aba = a; try { localStorage.setItem(M.liga_encerrada ? 'ucl-aba-mm' : 'ucl-aba', a); } catch (e) {}
    for (const k of ['proj', 'sim', 'ko']) { $('v-' + k).hidden = k !== a; $('tab-' + k).setAttribute('aria-selected', String(k === a)); }
    document.body.classList.toggle('aba-sim', a === 'sim');
    render();
  }
  for (const k of ['proj', 'sim', 'ko']) $('tab-' + k).addEventListener('click', () => setAba(k));

  // ---- simulador
  const SKEY = 'ucl-sim:2026-27';   // fixa (14/12/2026)
  const gid = (j) => j.rodada + '|' + j.mandante + '|' + j.visitante;
  let sim = {};
  try { sim = JSON.parse(localStorage.getItem(SKEY) || '{}') || {}; } catch (e) { sim = {}; }
  const salvar = () => { try { localStorage.setItem(SKEY, JSON.stringify(sim)); } catch (e) {} };
  const valido = (v) => v && Number.isInteger(v[0]) && Number.isInteger(v[1]) && v[0] >= 0 && v[1] >= 0;
  const proj = (j) => j.placar_projetado.split('x').map(Number);
  $('sim-fill-empty').onclick = () => { for (const j of D.jogos) if (!valido(sim[gid(j)])) sim[gid(j)] = proj(j); salvar(); simJogos(); simTabela(); };
  // Sorteio: primeiro o resultado pelas chances do jogo, depois um placar compatível pelos gols esperados.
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

  function calcSim() {
    const m = {}; for (const r of baseTab) m[r.clube] = { ...r };
    for (const j of D.jogos) {
      const v = sim[gid(j)]; if (!valido(v)) continue;
      const h = m[j.mandante], a = m[j.visitante], [gh, ga] = v;
      h.J++; a.J++; h.GP += gh; h.GC += ga; a.GP += ga; a.GC += gh; a.GPF += ga;
      if (gh > ga) { h.P += 3; h.V++; a.D++; } else if (gh < ga) { a.P += 3; a.V++; a.VF++; h.D++; } else { h.P++; a.P++; h.E++; a.E++; }
    }
    const arr = Object.values(m).map((r) => ({ ...r, SG: r.GP - r.GC }));
    arr.sort((x, y) => y.P - x.P || y.SG - x.SG || y.GP - x.GP || y.GPF - x.GPF || y.V - x.V || y.VF - x.VF || x.clube.localeCompare(y.clube, 'pt-BR'));
    arr.forEach((r, i) => { r.pos = i + 1; });
    return arr;
  }
  function simTabela() {
    const t = calcSim(); const bpos = Object.fromEntries(baseTab.map((r) => [r.clube, r.pos]));
    const n = D.jogos.filter((j) => valido(sim[gid(j)])).length;
    $('sim-count').textContent = `${n} de ${D.jogos.length} jogos preenchidos`;
    const cb = $('sim-cards'); cb.replaceChildren();
    const mk = (cls, lbl) => { const c = el('div', { class: 'card ' + cls }, cb); el('div', { class: 'lbl' }, c, lbl); return c; };
    const cl = mk('gold', 'Líder'); const bl = el('div', { class: 'big' }, cl); nome(bl, t[0].clube); el('div', { class: 'small' }, cl, t[0].P + ' pontos');
    lista(mk('blue', 'Top 8'), t.slice(0, 8).map((r) => r.clube));
    lista(mk('red', 'Fora (25º–36º)'), t.slice(24).map((r) => r.clube));
    const tb = $('tb-sim'); tb.replaceChildren();
    for (const r of t) {
      const tr = el('tr', { class: zona(r.pos) + (st.time === r.clube ? ' sel' : '') }, tb); const mov = bpos[r.clube] - r.pos;
      el('td', { class: 'pos' }, tr, r.pos); cel(tr, r.clube); el('td', { class: 'strong' }, tr, r.P);
      el('td', {}, tr, r.J); el('td', {}, tr, `${r.V}-${r.E}-${r.D}`); el('td', {}, tr, r.SG > 0 ? '+' + r.SG : r.SG);
      el('td', { class: mov > 0 ? 'up' : mov < 0 ? 'down' : 'muted' }, tr, mov > 0 ? '▲' + mov : mov < 0 ? '▼' + (-mov) : '–');
      tr.addEventListener('click', () => setTime(r.clube));
    }
    const bar = $('sim-bar'); bar.replaceChildren();
    const l1 = el('div', { class: 'ln' }, bar); el('b', {}, l1, 'Top 8'); t.slice(0, 8).forEach((r) => l1.appendChild(selo(r.clube)));
    const l2 = el('div', { class: 'ln' }, bar); el('b', {}, l2, '24º'); l2.appendChild(selo(t[23].clube)); el('span', {}, l2, ` ${t[23].clube} · ${t[23].P} pts`);
    if (st.time) { const r = t.find((x) => x.clube === st.time); if (r) el('div', { class: 'me' }, bar, `${st.time}: ${r.pos}º · ${r.P} pts`); }
    bar.onclick = () => $('sim-tbl').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  // horário de Brasília (25/12/2026): "2027-01-19T14:45" -> "14h45"
  const hora = (j) => { const m = /T(\d\d):(\d\d)/.exec(j.inicio || ''); return m ? `${m[1]}h${m[2] === '00' ? '' : m[2]}` : ''; };
  const ordemData = (j) => String(j.data).split('/').reverse().join('') + (j.inicio || '').slice(10);
  function simJogos() {
    const box = $('sim-games'); box.replaceChildren();
    const rf = st.rod;
    const lista = D.jogos.filter((j) => (!rf || String(j.rodada) === rf) && (!st.time || j.mandante === st.time || j.visitante === st.time))
      .slice().sort((a, b) => a.rodada - b.rodada || ordemData(a).localeCompare(ordemData(b)));
    if (!lista.length) { el('p', { class: 'empty' }, box, 'Nenhum jogo restante para este filtro.'); return; }
    const DS = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
    const quando = (j) => { const m = /^(\d\d)\/(\d\d)\/(\d{4})/.exec(String(j.data)); return m ? `${DS[new Date(+m[3], +m[2] - 1, +m[1]).getDay()]} ${m[1]}/${m[2]}${j.inicio ? ' · ' + hora(j) + ' (Brasília)' : ''}` : String(j.data); };
    let rodAtual = null, q0 = null;
    for (const j of lista) {
      if (j.rodada !== rodAtual) { rodAtual = j.rodada; q0 = null; el('h3', {}, box, `${j.rodada}ª rodada`); }
      const qd = quando(j); if (qd !== q0) { q0 = qd; el('div', { class: 'slot' }, box, qd); }
      const id = gid(j), v = sim[id];
      const card = el('div', { class: 'game g2' + (valido(v) ? ' done' : '') + (st.time && (j.mandante === st.time || j.visitante === st.time) ? ' me' : '') }, box);
      const row = el('div', { class: 'grow' }, card); const bts = {};
      const botao = (k, tm, p, lado) => {
        const b = el('button', { type: 'button', class: 'tb ' + lado, 'aria-pressed': 'false', title: tm + ' vence (toque de novo para limpar)' }, row);
        b.appendChild(selo(tm)); const tx = el('span', { class: 'tx' }, b); el('b', {}, tx, tm); el('span', {}, tx, pct(p)); bts[k] = b;
      };
      botao('m', j.mandante, j.p_mandante, 'v');
      const sc = el('span', { class: 'score' }, row);
      const mkIn = (k, lbl) => { const i = el('input', { type: 'number', inputmode: 'numeric', min: '0', max: '20', placeholder: '–', 'aria-label': lbl }, sc); i.value = v && Number.isInteger(v[k]) ? v[k] : ''; return i; };
      const ih = mkIn(0, 'Gols do ' + j.mandante); el('span', { class: 'at' }, sc, '×'); const ia = mkIn(1, 'Gols do ' + j.visitante);
      botao('v', j.visitante, j.p_visitante, 'm');
      const r2 = el('div', { class: 'grow2' }, card);
      bts.e = el('button', { type: 'button', class: 'te', 'aria-pressed': 'false', title: 'Empate (toque de novo para limpar)' }, r2, `Empate ${pct(j.p_empate)}`);
      const ht = `proj. ${j.placar_projetado.replace('x', '–')}` + (j.confronto ? ' · ' + textoConfronto(j) : '') + (j.mercado ? ' · ' + textoMercado(j) : '');
      el('span', { class: 'hint', title: ht }, r2, ht);
      const upd = () => {
        const a = ih.value === '' ? null : Math.max(0, Math.min(20, parseInt(ih.value, 10))), b = ia.value === '' ? null : Math.max(0, Math.min(20, parseInt(ia.value, 10)));
        if (a === null && b === null) delete sim[id]; else sim[id] = [a, b];
        card.classList.toggle('done', valido(sim[id])); salvar(); simTabela();
      };
      const pj = proj(j), pjRes = pj[0] > pj[1] ? 'm' : pj[0] < pj[1] ? 'v' : 'e';
      const placarDe = (r) => r === pjRes ? pj : r === 'm' ? [1, 0] : r === 'v' ? [0, 1] : [1, 1];
      const resAtual = () => { const x = sim[id]; return valido(x) ? (x[0] > x[1] ? 'm' : x[0] < x[1] ? 'v' : 'e') : null; };
      const marca = () => { const r = resAtual(); for (const k in bts) bts[k].setAttribute('aria-pressed', String(k === r)); card.classList.toggle('placar', !!r); };
      for (const k in bts) bts[k].addEventListener('click', () => {
        if (resAtual() === k) { ih.value = ''; ia.value = ''; } else { const [a, c] = placarDe(k); ih.value = a; ia.value = c; }
        upd(); marca();
      });
      ih.addEventListener('input', () => { upd(); marca(); }); ia.addEventListener('input', () => { upd(); marca(); });
      marca();
    }
  }

  // ---- compartilhar o palpite por link (11/12/2026): #p=RODADA+SIGLAS:gm-gv,...
  const sig = (c) => (SELO[c] ? SELO[c][0] : c.slice(0, 3).toUpperCase()).replace(/[^A-Za-z0-9]/g, '');
  const chaveCurta = (j) => j.rodada + sig(j.mandante) + sig(j.visitante);
  function codifica() { return D.jogos.filter((j) => valido(sim[gid(j)])).map((j) => chaveCurta(j) + ':' + sim[gid(j)].join('-')).join(','); }
  function decodifica(txt) {
    const mapa = Object.fromEntries(D.jogos.map((j) => [chaveCurta(j), j])); const out = {}; let n = 0;
    for (const par of txt.split(',')) { const [k, v] = par.split(':'); const j = mapa[k]; const m = /^(\d+)-(\d+)$/.exec(v || ''); if (j && m) { out[gid(j)] = [+m[1], +m[2]]; n++; } }
    return [out, n];
  }
  $('sim-share').onclick = () => {
    const url = location.origin + location.pathname + '#p=' + encodeURIComponent(codifica());
    const ok = () => { $('sim-share').textContent = 'Link copiado!'; setTimeout(() => { $('sim-share').textContent = 'Copiar link do palpite'; }, 2500); };
    if (navigator.share && matchMedia('(max-width:600px)').matches) navigator.share({ title: 'Meu palpite da Champions', url }).catch(() => {});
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
        try { localStorage.setItem('ucl-aba', 'sim'); } catch (e) {}
        aba = 'sim';
      }
    }
  } catch (e) {}

  // ---- o que cada time precisa / jogos que mais mexem / evolução (11/12/2026)
  let precTodos = false;
  function precisa() {
    const P = D.precisa || {}; const sec = $('p-prec'); const box = $('prec'); box.replaceChildren();
    const sw = (x) => Math.max(Math.max(...x.t8) - Math.min(...x.t8), Math.max(...x.t24) - Math.min(...x.t24));
    let ts = Object.keys(P).filter((t) => (st.time ? t === st.time : sw(P[t]) >= 1)).sort((a, b) => sw(P[b]) - sw(P[a]));
    sec.hidden = !ts.length; if (!ts.length) return;
    const total = ts.length; if (!st.time && !precTodos) ts = ts.slice(0, 10);
    $('prec-tit').textContent = `O que cada time precisa · ${P[ts[0]].rodada}ª rodada`;
    const hd = el('div', { class: 'pr hd' }, box); el('span', {}, hd, 'Clube e adversário'); el('span', { class: 'v' }, hd, 'Vence'); el('span', { class: 'e' }, hd, 'Empata'); el('span', { class: 'd' }, hd, 'Perde');
    el('p', { class: 'sub', style: 'margin:0;font-size:.72rem' }, box, 'Número de cima: chance de top 8. De baixo: chance de top 24.');
    for (const t of ts) {
      const x = P[t]; const f = final[t]; const row = el('div', { class: 'pr' }, box);
      const a = el('span', {}, row); nome(a, t);
      const sm = el('small', {}, a, `${x.casa ? 'vs' : '@'} ${x.adv}`);
      if (x.t8[0] >= 99.95 && f.prob_top8 < 99.95) el('span', { class: 'tag' }, sm, 'Garante top 8 se vencer');
      else if (x.t24[0] >= 99.95 && f.prob_top8 + f.prob_playoff < 99.95) el('span', { class: 'tag' }, sm, 'Garante o playoff se vencer');
      if (x.t24[2] < 0.05 && f.prob_top8 + f.prob_playoff >= 0.05) el('span', { class: 'tag r' }, sm, 'Eliminado se perder');
      for (const [k, cls] of [[0, 'v'], [1, 'e'], [2, 'd']]) { const c = el('span', { class: cls }, row); el('b', {}, c, pct(x.t8[k])); el('small', {}, c, pct(x.t24[k])); }
      row.addEventListener('click', () => setTime(t));
    }
    if (!st.time && total > 10) { const b = el('button', { type: 'button', class: 'btn' }, box, precTodos ? 'Mostrar só os 10 mais em jogo' : `Mostrar todos (${total})`); b.style.justifySelf = 'start'; b.onclick = () => { precTodos = !precTodos; precisa(); }; }
  }
  function impactos() {
    const L = (D.impactos || []).filter((g) => !st.time || g.mandante === st.time || g.visitante === st.time || g.times.some((x) => x[0] === st.time));
    const sec = $('p-imp'); const box = $('imp'); box.replaceChildren(); sec.hidden = !L.length; if (!L.length) return;
    $('imp-tit').textContent = `Jogos que mais mexem · ${L[0].rodada}ª rodada`;
    for (const g of L.slice(0, st.time ? 6 : 5)) {
      const c = el('div', { class: 'imp' }, box); const ih = el('div', { class: 'ih' }, c);
      el('span', {}, ih, `${g.mandante} × ${g.visitante}`); el('span', { class: 'q' }, ih, String(g.data).slice(0, 5) + (g.inicio ? ' · ' + hora(g) : ''));
      const tb = el('table', {}, c); const hr = el('tr', {}, el('thead', {}, tb));
      el('th', {}, hr, 'Chance'); el('th', {}, hr, `${sig(g.mandante)} vence`); el('th', {}, hr, 'empate'); el('th', {}, hr, `${sig(g.visitante)} vence`);
      const bd = el('tbody', {}, tb);
      for (const [t, lbl, ...vs] of g.times) {
        const tr = el('tr', { style: st.time === t ? 'background:var(--sel)' : '' }, bd); const td = el('td', {}, tr); nome(td, t); el('small', { style: 'color:var(--muted);font-size:.66rem;margin-left:4px' }, td, lbl);
        const mx = Math.max(...vs); vs.forEach((v) => el('td', { class: v === mx && Math.min(...vs) < mx ? 'up' : '' }, tr, pct(v)));
      }
    }
  }
  const CORES = ['#1f6feb', '#d1242f', '#1a7f37', '#9a6700', '#8250df', '#bf3989', '#0a7a8a', '#6e7781'];
  let evK = 1;
  $('ev-8').onclick = () => { evK = 0; evolucao(); }; $('ev-24').onclick = () => { evK = 1; evolucao(); };
  function evolucao() {
    const H = (D.historico || []); const sec = $('p-evol'); sec.hidden = H.length < 2; if (H.length < 2) return;
    $('ev-8').setAttribute('aria-pressed', String(evK === 0)); $('ev-24').setAttribute('aria-pressed', String(evK === 1));
    const ult = H[H.length - 1].chances; const lbl = evK ? 'top 24' : 'top 8';
    $('evol-tit').textContent = `Evolução da chance de ${lbl}`;
    const ts = st.time ? [st.time] : Object.keys(ult).filter((t) => ult[t][evK] > 3 && ult[t][evK] < 97).sort((a, b) => ult[b][evK] - ult[a][evK]).slice(0, 8);
    $('evol-sub').textContent = (st.time ? '' : `Os clubes mais na briga pelo ${lbl} agora (entre 3% e 97%). Filtre um clube para ver só ele. `) + `${H.length} atualizações desde ${H[0].rotulo}.`;
    const W = Math.max(300, Math.min(900, $('evol').clientWidth || 640)), Hh = W < 500 ? 200 : 240, ml = 34, mr = 10, mt = 10, mb = 26; const box = $('evol'); box.replaceChildren();
    const svg = el('svg', { viewBox: `0 0 ${W} ${Hh}`, role: 'img', 'aria-label': 'Evolução das chances' }, box);
    const x = (i) => ml + (W - ml - mr) * (i / (H.length - 1)); const y = (v) => mt + (Hh - mt - mb) * (1 - v / 100);
    for (const v of [0, 25, 50, 75, 100]) { el('line', { x1: ml, x2: W - mr, y1: y(v), y2: y(v), stroke: 'currentColor', 'stroke-opacity': v === 50 ? .25 : .1 }, svg); el('text', { x: ml - 6, y: y(v) + 4, 'text-anchor': 'end', 'font-size': 11, fill: 'currentColor', 'fill-opacity': .6 }, svg, v + '%'); }
    const passo = Math.max(1, Math.ceil(H.length / (W < 500 ? 4 : 7)));
    H.forEach((h, i) => { if (i % passo === 0 || i === H.length - 1) el('text', { x: x(i), y: Hh - 8, 'text-anchor': i === H.length - 1 ? 'end' : i === 0 ? 'start' : 'middle', 'font-size': 11, fill: 'currentColor', 'fill-opacity': .6 }, svg, h.rotulo); });
    const leg = $('evol-leg'); leg.replaceChildren();
    ts.forEach((t, k) => {
      const cor = st.time ? 'var(--accent)' : CORES[k % CORES.length];
      const pts = H.map((h, i) => (h.chances[t] === undefined ? null : [x(i), y(h.chances[t][evK])])).filter(Boolean); if (!pts.length) return;
      el('path', { d: 'M' + pts.map((p) => p.join(',')).join('L'), fill: 'none', stroke: cor, 'stroke-width': 2.2, 'stroke-linejoin': 'round' }, svg);
      const u = pts[pts.length - 1]; el('circle', { cx: u[0], cy: u[1], r: 3.2, fill: cor }, svg);
      const sp = el('span', {}, leg); el('i', { style: `background:${cor}` }, sp); el('span', {}, sp, `${t} ${pct(ult[t] ? ult[t][evK] : 0)}`); sp.onclick = () => setTime(t);
    });
  }

  // ---- mata-mata
  const FK = D.forca, MU = M.mu, CS = M.casa;
  const pois = (l) => { const p = []; let v = Math.exp(-l); for (let k = 0; k <= 12; k++) { p.push(v); v = v * l / (k + 1); } return p; };
  const conv = (a, b) => { const r = new Array(a.length + b.length - 1).fill(0); a.forEach((x, i) => b.forEach((y, j) => { r[i + j] += x * y; })); return r; };
  const soft = (l) => l > 2.5 ? 2.5 + (l - 2.5) / 2 : l;
  const lam = (x, y, c, f = 1) => soft(MU * c * FK[x][0] * FK[y][1]) * f;
  function difDist(gx, gy) { let w = 0, e = 0, l = 0; gx.forEach((p, i) => gy.forEach((q, j) => { if (i > j) w += p * q; else if (i === j) e += p * q; else l += p * q; })); return [w, e, l]; }
  function pAvanca(hi, lo) {             // hi decide em casa
    const gh = conv(pois(lam(hi, lo, 1 / CS)), pois(lam(hi, lo, CS))), gl = conv(pois(lam(lo, hi, CS)), pois(lam(lo, hi, 1 / CS)));
    const [w, e] = difDist(gh, gl); const [we, ee] = difDist(pois(lam(hi, lo, CS, 1 / 3)), pois(lam(lo, hi, 1 / CS, 1 / 3)));
    return w + e * (we + ee * 0.5);
  }
  function pFinal(x, y) {
    const [w, e] = difDist(pois(lam(x, y, 1)), pois(lam(y, x, 1))); const [we, ee] = difDist(pois(lam(x, y, 1, 1 / 3)), pois(lam(y, x, 1, 1 / 3)));
    return w + e * (we + ee * 0.5);
  }
  const KKEY = 'ucl-ko:2026-27';
  let picks = {}; try { picks = JSON.parse(localStorage.getItem(KKEY) || '{}') || {}; } catch (e) {}
  const salvaK = () => { try { localStorage.setItem(KKEY, JSON.stringify(picks)); } catch (e) {} };
  let koModo = null;                       // 'proj' = completa vazios com o favorito; 'sorteio' = sorteia tudo
  $('ko-clear').onclick = () => { picks = {}; salvaK(); koRender(); };
  $('ko-fill-empty').onclick = () => { koModo = 'proj'; koRender(); };
  $('ko-sorteia').onclick = () => { picks = {}; koModo = 'sorteio'; koRender(); };
  // chaveamento do regulamento (v8, 14/12/2026)
  const MATA = D.mata || { confrontos: [], chaves_validas: [0, 1, 2, 3, 4, 5, 6, 7] };
  const REAIS = {}; for (const c of MATA.confrontos) REAIS[c.fase + '|' + [c.a, c.b].sort().join('|')] = c;
  const real = (fase, x, y) => (x && y ? REAIS[fase + '|' + [x, y].sort().join('|')] : null);
  const GRUPOS = [[[9, 10], [24, 23], [7, 8]], [[11, 12], [22, 21], [5, 6]], [[13, 14], [20, 19], [3, 4]], [[15, 16], [18, 17], [1, 2]]];
  const CFGS = []; for (const b34 of [0, 1]) for (const b56 of [0, 1]) for (const b78 of [0, 1]) {
    const [a34, o34] = b34 ? [4, 3] : [3, 4], [a56, o56] = b56 ? [6, 5] : [5, 6], [a78, o78] = b78 ? [8, 7] : [7, 8];
    CFGS.push([[1, a78], [a34, a56], [2, o78], [o34, o56]]);
  }
  const DKEY = 'ucl-sorteio:2026-27';
  const validas = (MATA.chaves_validas && MATA.chaves_validas.length) ? MATA.chaves_validas : [0, 1, 2, 3, 4, 5, 6, 7];
  const novoSorteio = () => ({ po: GRUPOS.map(() => Math.random() < 0.5), r16: GRUPOS.map(() => Math.random() < 0.5), cfg: validas[Math.floor(Math.random() * validas.length)] });
  let sorteio = null; try { sorteio = JSON.parse(localStorage.getItem(DKEY) || 'null'); } catch (e) {}
  if (!sorteio || !validas.includes(sorteio.cfg)) sorteio = { po: [false, false, false, false], r16: [false, false, false, false], cfg: validas[0] };
  $('ko-draw').onclick = () => { sorteio = novoSorteio(); try { localStorage.setItem(DKEY, JSON.stringify(sorteio)); } catch (e) {} koRender(); };
  const fmtLeg = (j) => j.gm == null ? `${j.data ? j.data.slice(0, 5) + ' ' + (j.inicio ? hora(j) + ' ' : '') : ''}${j.mandante} x ${j.visitante}` : `${j.mandante} ${j.gm} x ${j.gv} ${j.visitante}`;
  function koRender() {
    let base, aviso = '';
    if (!D.jogos.length) base = D.tabela.map((r) => r.clube);
    else {
      const n = D.jogos.filter((j) => valido(sim[gid(j)])).length;
      base = calcSim().map((r) => r.clube);
      aviso = n < D.jogos.length ? `Base: sua tabela do simulador, com ${n} de ${D.jogos.length} jogos preenchidos (os vazios ficam de fora). Preencha ou sorteie na aba Simulador.` : 'Base: sua tabela do simulador, com todos os jogos preenchidos.';
    }
    $('ko-aviso').textContent = aviso;
    const pos = Object.fromEntries(base.map((c, i) => [c, i + 1]));
    const slot = { ...pos };                 // posição de chave: quem elimina um cabeça herda a posição dele
    const box = $('bracket'); box.replaceChildren();
    const col = (titulo) => { const c = el('div', { class: 'bcol' }, box); el('h3', {}, c, titulo); return c; };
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
    function tie(colEl, id, a, b, fase, rotulo) {
      const card = el('div', { class: 'ser' + (st.time && (st.time === a || st.time === b) ? ' sel' : '') }, colEl);
      if (rotulo) el('div', { class: 'tag' }, card, rotulo);
      if (!a || !b) {
        const x = a || b;
        lado(card, x, x ? pos[x] : 0, false, false, true); el('div', { class: 'p' }, card, ''); lado(card, null, 0, true, false, true);
        return null;
      }
      const final = fase === 'final';
      const [hi, lo] = final ? [a, b] : (slot[a] <= slot[b] ? [a, b] : [b, a]);
      const R_ = real(fase, hi, lo);
      let ph = final ? pFinal(hi, lo) : pAvanca(hi, lo);
      if (R_ && R_.p_a != null) ph = (R_.a === hi ? R_.p_a : 100 - R_.p_a) / 100;
      let pk = picks[id];
      if (R_ && R_.vencedor) pk = picks[id] = R_.vencedor;
      const nLeg = final ? 1 : 2; const fixoK = !!(R_ && R_.vencedor);
      const scK = M.liga_encerrada && !fixoK ? (picks[id + '#'] || []) : [];   // placar por jogo: a soma decide (ida + volta)
      if (scK.length === nLeg && scK.every((g) => g && g[hi] != null && g[lo] != null)) {
        const agg = (t) => scK.reduce((q, g) => q + g[t], 0);
        if (agg(hi) !== agg(lo)) pk = picks[id] = agg(hi) > agg(lo) ? hi : lo;
      }
      if (pk !== hi && pk !== lo) {
        pk = koModo === 'proj' ? (ph >= 0.5 ? hi : lo) : koModo === 'sorteio' ? (Math.random() < ph ? hi : lo) : null;
        if (pk) picks[id] = pk; else delete picks[id];
      }
      const clique = (tm) => () => { if (picks[id] === tm) delete picks[id]; else picks[id] = tm; delete picks[id + '#']; salvaK(); koRender(); };
      const gols = (t) => (R_ && R_.jogos ? R_.jogos.filter((j) => j.gm != null).reduce((q, j) => q + (j.mandante === t ? j.gm : j.gv), 0) : null);
      const jogou = !!(R_ && R_.jogos && R_.jogos.some((j) => j.gm != null));
      lado(card, hi, pos[hi], false, pk === hi, fixoK, clique(hi));
      el('div', { class: 'p' }, card, fixoK ? (jogou ? `${gols(hi)} x ${gols(lo)}` : 'fim') : Math.round(ph * 100) + '%');
      lado(card, lo, pos[lo], true, pk === lo, fixoK, clique(lo));
      if (M.liga_encerrada && !fixoK) {        // placar de cada jogo (gols de cada time)
        for (let k = 0; k < nLeg; k++) {
          const nomeJ = nLeg > 1 ? (k ? 'volta' : 'ida') : 'jogo';
          const row = el('div', { class: 'scores' }, card); el('span', { class: 'scl' }, row, nomeJ);
          const g = scK[k] || {};
          [hi, lo].forEach((t, j) => {
            if (j) el('span', {}, row, '×');
            const i = el('input', { type: 'number', min: '0', max: '30', inputmode: 'numeric', 'aria-label': `Gols de ${t}, ${nomeJ}` }, row);
            if (g[t] != null) i.value = String(g[t]);
            i.addEventListener('change', () => {
              const arr = Array.from({ length: nLeg }, (_, q) => ({ ...((picks[id + '#'] || [])[q] || {}) }));
              if (i.value === '') delete arr[k][t]; else arr[k][t] = Math.max(0, Math.round(+i.value));
              if (arr.some((x) => Object.keys(x).length)) picks[id + '#'] = arr; else delete picks[id + '#'];
              koRender(); salvaK();
            });
          });
        }
      }
      if (R_ && R_.jogos && R_.jogos.length) el('div', { class: 'legs' }, card, (R_.vencedor ? '' : 'Real · ') + R_.jogos.map(fmtLeg).join(' · '));
      if (pk) slot[pk] = Math.min(slot[hi], slot[lo]);
      return pk || null;
    }
    const P = (k) => base[k - 1];
    const poReais = MATA.confrontos.filter((c) => c.fase === 'playoff');
    const r16Reais = MATA.confrontos.filter((c) => c.fase === 'oitavas');
    // playoff
    const c1 = col('Playoff'); const W = {};
    GRUPOS.forEach(([cab, nao], g) => {
      cab.forEach((s, i) => {
        let opp = sorteio.po[g] ? P(nao[1 - i]) : P(nao[i]);
        const rr = poReais.find((c) => c.a === P(s) || c.b === P(s));
        if (rr) opp = rr.a === P(s) ? rr.b : rr.a;
        W[g + '-' + i] = tie(c1, 'po' + s, P(s), opp, 'playoff', `${s}º x ${pos[opp] || '?'}º`);
      });
    });
    // oitavas
    const R16 = {};
    const advDe = (s) => {
      const g = GRUPOS.findIndex((x) => x[2].includes(s)); const i = GRUPOS[g][2].indexOf(s);
      const rr = r16Reais.find((c) => c.a === P(s) || c.b === P(s));
      if (rr) return rr.a === P(s) ? rr.b : rr.a;
      return sorteio.r16[g] ? W[g + '-' + (1 - i)] : W[g + '-' + i];
    };
    const cfg = CFGS[validas.length === 1 ? validas[0] : sorteio.cfg];
    const ordemR16 = cfg.flat();
    const c2 = col('Oitavas');
    for (const s of ordemR16) R16[s] = tie(c2, 'r16-' + s, P(s), advDe(s), 'oitavas', `Chave do ${s}º`);
    const c3 = col('Quartas');
    const qf = cfg.map(([x, y], k) => tie(c3, 'qf' + (k + 1), R16[x], R16[y], 'quartas'));
    const c4 = col('Semifinais');
    const sf = [tie(c4, 'sf1', qf[0], qf[1], 'semi'), tie(c4, 'sf2', qf[2], qf[3], 'semi')];
    const c5 = col('Final');
    const camp = tie(c5, 'final', sf[0], sf[1], 'final');
    if (koModo) { koModo = null; salvaK(); }
    const prox = (MATA.proximos || []).filter((j) => !st.time || j.mandante === st.time || j.visitante === st.time);
    $('p-ko-prox').hidden = !prox.length; const ul = $('ko-prox'); ul.replaceChildren();
    for (const j of prox) {
      const li = el('li', {}, ul); el('div', { class: 'cnt' }, li, `${j.rodada}${j.data ? ' · ' + j.data : ''}${j.inicio ? ' · ' + hora(j) + ' (Brasília)' : ''}`);
      const tm = el('div', { class: 'teams' }, li); nome(el('span', {}, tm), j.mandante); el('span', { class: 'sc' }, tm, 'x'); nome(el('span', {}, tm), j.visitante, true);
      const bar = el('div', { class: 'bar' }, li);
      for (const [k, cl] of [['p_mandante', 'bm'], ['p_empate', 'be'], ['p_visitante', 'bv']]) { const i_ = el('i', { class: cl, style: `width:${j[k]}%` }, bar, j[k] >= 9 ? Math.round(j[k]) + '%' : ''); }
      if (j.mercado) el('div', { class: 'cnt' }, li, `Mercado: ${Math.round(j.mercado.p_mandante)}% / ${Math.round(j.mercado.p_empate)}% / ${Math.round(j.mercado.p_visitante)}% (${j.mercado.fonte})`);
    }
    const cc = el('div', { class: 'campeao' }, c5); el('div', { class: 'lbl' }, cc, 'Campeão nesta chave');
    if (camp) nome(el('div', { class: 'big' }, cc), camp); else el('div', { class: 'small' }, cc, 'A definir');
    // cartões e tabela de chances
    const kc = $('ko-cards'); kc.replaceChildren();
    const fav = D.tabela.slice().sort((a, b) => b.ko_campeao - a.ko_campeao);
    const card = (cls, lbl) => { const c = el('div', { class: 'card ' + cls }, kc); el('div', { class: 'lbl' }, c, lbl); return c; };
    if (!st.time) {
      const c = card('gold', 'Favorito ao título'); nome(el('div', { class: 'big' }, c), fav[0].clube); el('div', { class: 'small' }, c, `${pct(fav[0].ko_campeao)} de chance`);
      lista(card('', 'Próximos favoritos'), fav.slice(1, 6).map((r) => r.clube));
    } else {
      const r = final[st.time];
      for (const [l, k] of [['Chance de chegar às oitavas', 'ko_oitavas'], ['Chance de quartas', 'ko_quartas'], ['Chance de semifinal', 'ko_semi'], ['Chance de final', 'ko_final'], ['Chance de título', 'ko_campeao']]) {
        const c = card(k === 'ko_campeao' ? 'gold' : '', l); el('div', { class: 'big' }, c, pct(r[k]));
      }
    }
    const tb = $('tb-ko'); tb.replaceChildren();
    for (const r of fav) {
      if (r.ko_oitavas < 0.05 && st.time !== r.clube) continue;
      const tr = el('tr', { class: st.time === r.clube ? 'sel' : '' }, tb); cel(tr, r.clube);
      ['prob_top8', 'ko_oitavas', 'ko_quartas', 'ko_semi', 'ko_final', 'ko_campeao'].forEach((k) => el('td', { class: k === 'ko_campeao' ? 'strong' : '' }, tr, pct(r[k])));
      tr.addEventListener('click', () => setTime(r.clube));
    }
  }

  // ---- jogos do time filtrado (10/12/2026): disputados e próximos, em lista compacta
  let JT_RES = [];
  try { fetch('dados.json', { cache: 'no-cache' }).then((r) => r.json()).then((d) => { JT_RES = (d.resultados || []).map((r) => ({ r: r.rodada, data: r.data.slice(0, 5), m: r.mandante, v: r.visitante, gm: r.gm, gv: r.gv })); if (st.time) render(); }).catch(() => {}); } catch (e) {}
  const MESES = { Jan: 1, Feb: 2, Mar: 3, Apr: 4, May: 5, Jun: 6, Jul: 7, Aug: 8, Sep: 9, Oct: 10, Nov: 11, Dec: 12 };
  function dataNfl(s) { const m = String(s).match(/([A-Z][a-z]{2}) (\d+)/); return m && MESES[m[1]] ? String(m[2]).padStart(2, '0') + '/' + String(MESES[m[1]]).padStart(2, '0') : String(s); }
  function jogosTime() {
    const p = $('p-jogos'); p.hidden = !st.time; if (!st.time) return;
    $('jt-tit').textContent = 'Jogos: ' + st.time;
    const box = $('jt'); box.replaceChildren();
    const meu = (j) => j.m === st.time || j.v === st.time;
    const feitos = JT_RES.filter(meu).sort((a, b) => a.r - b.r);
    const prox = D.jogos.map((j) => ({ r: j.rodada, data: String(j.data).slice(0, 5) + (j.inicio ? ' ' + hora(j) : ''), m: j.mandante, v: j.visitante, pm: j.p_mandante, pv: j.p_visitante })).filter(meu).sort((a, b) => a.r - b.r);
    const linha = (j, fut) => {
      const casa = j.m === st.time, adv = casa ? j.v : j.m;
      const row = el('div', { class: 'jt-row' }, box);
      el('span', { class: 'jt-r' }, row, 'R' + j.r); el('span', { class: 'jt-d' }, row, j.data);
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

  function render() {
    $('f-time').value = st.time; $('f-rod').value = st.rod;
    $('f-state').textContent = (st.time || 'Todos os times') + ' · ' + (st.rod ? st.rod + 'ª rodada' : 'todas as rodadas');
    if (aba === 'proj') { cards(); jogosTime(); precisa(); impactos(); evolucao(); tabelaPrincipal(); }
    else if (aba === 'sim') { simJogos(); simTabela(); }
    else koRender();
  }
  if (M.liga_encerrada) {                  // v8: fase de liga encerrada -> abre no mata-mata
    $('titulo').textContent = 'Champions League: mata-mata';
    $('eyebrow').textContent = `UEFA Champions League 2026-27 · mata-mata · ${ptn(M.N)} simulações`;
    let salva = null; try { salva = localStorage.getItem('ucl-aba-mm'); } catch (e) {}
    aba = ['proj', 'ko'].includes(salva) ? salva : 'ko';
  }
  setAba(aba);
  let rt, lastW = 0; new ResizeObserver((ents) => { const w = Math.round(ents[0].contentRect.width); if (w === lastW) return; lastW = w; clearTimeout(rt); rt = setTimeout(() => {}, 120); }).observe(document.querySelector('.wrap'));
})();
</script>
<script>window.APP_TABS = {"chave": "ucl-app-aba", "proximos": true, "tabs": [{"id": "tabela", "rotulo": "Tabela", "aba": "proj", "paineis": ["#p-tabela"]}, {"id": "jogos", "rotulo": "Jogos", "aba": "proj", "paineis": ["#p-proximos", "#p-jogos", "#p-imp", "#p-prec"]}, {"id": "chances", "rotulo": "Chances", "aba": "proj", "paineis": ["#cards", "#p-evol"]}, {"id": "simulador", "rotulo": "Simulador", "aba": "sim"}, {"id": "mata", "rotulo": "Mata-mata", "aba": "ko"}]};</script>
<script>(function () { /* playoffs/mata-mata em andamento: a aba Simulador some (a de playoffs já tem os placares) */
  var m = JSON.parse(document.getElementById('br-data').textContent).meta; if (!m.liga_encerrada) return;
  window.APP_TABS.tabs = window.APP_TABS.tabs.filter(function (t) { return t.id !== 'simulador'; }); })();</script>
<script src="../comum/app.js"></script>
<script>window.PALPITES = {"simulador": "champions", "chaves": ["ucl-sim:2026-27", "ucl-ko:2026-27", "ucl-sorteio:2026-27"], "ancora": "#sim-share"};</script>
<script src="../comum/palpites.js"></script>
<script src="../comum/liga.js"></script>  <!-- liga.js também busca a versão nova da página ao abrir -->
<script>(function () { /* playoffs/mata-mata: o login dos palpites vai para a aba (a chave), como na NBA */
  var d = JSON.parse(document.getElementById('br-data').textContent); if (!(d.meta && (d.meta.liga_encerrada))) return;
  var p = document.querySelector('.palp'); if (!p) return; var s = document.createElement('section'); s.className = 'panel';
  s.appendChild(p); document.getElementById('v-ko').prepend(s); })();</script>
'''

if __name__ == "__main__":
    main()
