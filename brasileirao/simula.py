#!/usr/bin/env python3
"""
Simulação do Brasileirão Série A 2027  (v7, 14/12/2026; base: simulador de 2026, v6 de 23/11/2026)

USO:  python3 simula.py dados.json pasta_saida [sorteios=50000]

NOVIDADES DA v7 (temporada inteira, desde a 1ª rodada):
- "base" no dados.json: 10 jogos "de referência" por clube, tirados da campanha de 2026 (puxada 1/3 para a média da
  liga; promovidos com o perfil de um time que briga contra o rebaixamento). A força de cada time soma os jogos reais
  de 2027 com esses 10: com 10 jogos disputados, metade vem de 2027; com 30, 75%. A tabela mostra só os jogos reais.
  "ultimos10" já vem completado com a base enquanto o time tem menos de 10 jogos (scripts/atualiza_brasileirao.py).
- Mando: razão gols do mandante / visitante observada em 2027, puxada para 1,40 (60 jogos de referência).
- Clássicos (lista CLASSICOS): jogo mais equilibrado (rivalidade), sem histórico de confronto direto.
- Mercado: jogos com cotação 1X2 publicada usam gol esperado = mistura modelo + mercado; peso automático pelo Brier
  (começa em 50%, limite 25%-85%), como na Champions.
- 50.000 temporadas (antes 10.000). Faixas e desempate: regulamento de 2026 até a CBF publicar o de 2027.

FORMATO DO dados.json
{
  "data_base":   "DD/MM/AAAA",        # data da classificação usada
  "rodada_base": "34ª",               # última rodada completa
  "nota_base":   "texto opcional (ex.: jogos avulsos já incluídos)",
  "fonte":       "valorfinal.com.br",
  "classificacao": {clube: {"P","J","V","GP","GC"}},   # tabela atual (20 clubes)
  "ultimos10":     {clube: {"P","GP","GC"}},           # recorte dos últimos 10 jogos
  "casa":          {clube: {"P","J","GP","GC"}},       # só jogos como mandante (para a média de gols do mandante)
  "fora":          {clube: {"P","J","GP","GC"}},       # só jogos como visitante
  "turno1":        {clube: {"P","J","GP","GC"}},       # 1º turno (fixo; só referência)
  "jogos_restantes": [{"rodada": 35, "mandante": "...", "visitante": "..."}],
  "confrontos": [{"mandante","visitante",                # um por jogo restante (opcional; sem ele, fator neutro)
                  "geral": {"J","V","E","D"},            # histórico em todas as competições, visto pelo mandante
                  "casa":  {"J","V","E","D"} ou null,    # só jogos na casa do mandante
                  "recentes": ["H2-0", "A1-1", ...],     # últimos jogos, mais recente primeiro; H/A = quem era o
                                                         # mandante NAQUELE jogo (H = mandante deste confronto), placar mandante-visitante
                  "decisivos": [{"ano","competicao","fase","vencedor": "H"/"A"}],   # mata-matas e finais
                  "rivalidade": "classico_local" | "rivalidade_interestadual" | "nenhuma"}],
  "historico_previsoes": [{"rodada","mandante","visitante","p_mandante","p_empate","p_visitante",   # % (0-100)
                           "registrado_em": "DD/MM/AAAA", "placar": "2x1" ou null}],
      # O PRÓPRIO SCRIPT acrescenta aqui (e regrava o dados.json) as probabilidades dos jogos das duas primeiras
      # rodadas com jogos restantes, ANTES de serem disputados (a primeira previsão de cada jogo nunca é trocada).
      # Quem atualiza os dados preenche "placar" (mandante x visitante) quando o jogo acontece; o script calcula o
      # Brier médio dos jogos com placar e mostra na página.
  "encerrado": true            # só quando o campeonato acabou (a tarefa diária então se desliga)
}
Nomes de clube iguais em todos os blocos ("Vasco", "Bragantino", "Athletico-PR", "Atlético-MG", "São Paulo").
O script confere que J + jogos restantes = 38 para todos.

MODELO v6 (PADRÃO DOS SIMULADORES, pedido do Juninho em 23/11/2026). Não mudar sem combinar com ele.
- TABELA FINAL PROJETADA = MÉDIA das 10 000 temporadas sorteadas: pontos médios (1 casa decimal) e posição pela
  ordem dos pontos em números cheios (17/12/2026: V/E/D e gols arredondados com a soma da liga fechada, pontos = 3V + E;
  desempate: vitórias, saldo, média exata). Campeão/G6/Z4 projetados seguem essa ordem.
  O jogo a jogo (resultado mais frequente de cada jogo) fica só como "placar mais provável" de cada jogo e nos
  botões "projeção" do Simulador.
- Força de ataque = 55% gols pró por jogo na temporada + 45% gols pró por jogo nos últimos 10;
  força de defesa idem com gols sofridos. Depois encolhe 30% em direção à média da liga e vira índice (÷ média).
- Fator campanha/forma Q = (50% pontos por jogo na temporada + 50% pontos por jogo nos últimos 10) ÷ média de
  pontos por jogo da liga. Ataque × Q^0,20 e defesa × Q^-0,20 (time em boa fase e bem na tabela marca mais e
  sofre menos).
- Gols esperados: mandante = média de gols dos mandantes na liga × ataque_m × defesa_v;
  visitante = média dos visitantes × ataque_v × defesa_m. Acima de 2,5 gols esperados, só metade do
  excesso conta (evita goleadas irreais). Gols ~ Poisson.
- JOGO A JOGO: as rodadas são simuladas em ordem. Cada jogo é sorteado 10 000 vezes com a força dos times
  naquele momento; o resultado que mais saiu (vitória do mandante, empate ou vitória do visitante) é o
  resultado projetado, e o placar projetado é o placar mais frequente dentro desse resultado. O resultado entra
  na tabela e na forma recente (últimos 10 ≈ 90% dos últimos 10 anteriores + o jogo novo) antes da rodada
  seguinte. Isso gera a TABELA JOGO A JOGO.
- CHANCES (título, G4, G6, Z4, posição): 10 000 temporadas completas sorteadas com o mesmo modelo, também
  rodada a rodada e com a forma atualizada dentro de cada temporada.
- MOTIVAÇÃO (pedido do Juninho em 23/11/2026: o que cada time ainda disputa muda o nível de interesse):
  antes de cada rodada (no jogo a jogo e dentro de cada uma das 10 000 temporadas), olha os pontos de todos e os
  jogos que faltam e vê, matematicamente, o que cada time ainda pode ganhar ou perder:
    título (1º), G4, G6 e rebaixamento (sair ou entrar no Z4, 17º–20º).
  Briga por título, G4, G6 ou contra o Z4: ataque × 1,06 e defesa × 0,94.
  Nada em jogo (já garantido, já rebaixado ou sem chance de mudar de faixa): ataque × 0,95 e defesa × 1,05.
- CONFRONTO DIRETO E RIVALIDADE (pedido do Juninho em 23/11/2026), um fator fixo por jogo:
  aproveitamento do mandante (vitória 1, empate 0,5) em quatro recortes, cada um puxado para 50% conforme o
  tamanho da amostra: histórico geral (peso 30%, +10 jogos neutros), na casa do mandante (20%, +6), últimos jogos
  com peso decrescente (30%, +3) e mata-matas/finais (20%, +2; final vale 3, semifinal 2,5, quartas 2, outras
  fases 1,5, grupo 1; ×1,5 se de 2015 em diante, ×0,6 se antes de 1990). Sem dado de casa, usa o geral.
  Vantagem e = soma ponderada de (aproveitamento − 50%). Gols esperados do mandante × exp(e) e do visitante
  × exp(−e). Rivalidade aproxima as forças (jogo mais imprevisível): cada lado puxado para a média geométrica
  dos dois em 15% (rivalidade interestadual) ou 25% (clássico local). O efeito total (confronto + rivalidade) no
  gol esperado de cada time fica limitado a ±5%.
- Desempate: pontos, vitórias, saldo de gols, gols pró (regulamento CBF 2026; sorteio nas chances).
- Jogo sem placar confirmado por fonte confiável fica pendente (continua em jogos_restantes) e vai na nota_base.

SAÍDAS (pasta_saida)
- tabela_jogo_a_jogo.csv     : tabela final jogo a jogo + chances
- jogos_restantes.csv        : cada jogo com gols esperados, contagem dos 10 000 sorteios e placar projetado
- brasileirao_simulacao.html : página compartilhável interativa (filtros por time e rodada; dados embutidos)
- resumo.json                : campeão, G6, Z4 projetados (para mensagens)
"""
import json, sys, os, csv, math, html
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
FAIXAS = {"titulo": 1, "g4": 4, "g6": 6, "z4": 16}   # nº de vagas acima da linha
SEED = 2027
PESO_PADRAO = 0.5; HF_REF = 1.40; HF_K = 60
CLASSICOS = {frozenset(p): r for p, r in [
    (("Flamengo", "Fluminense"), "classico_local"), (("Flamengo", "Vasco"), "classico_local"), (("Fluminense", "Vasco"), "classico_local"),
    (("Palmeiras", "Corinthians"), "classico_local"), (("Palmeiras", "São Paulo"), "classico_local"), (("Palmeiras", "Santos"), "classico_local"),
    (("Corinthians", "São Paulo"), "classico_local"), (("Corinthians", "Santos"), "classico_local"), (("São Paulo", "Santos"), "classico_local"),
    (("Atlético-MG", "Cruzeiro"), "classico_local"), (("Bahia", "Vitória"), "classico_local"), (("Athletico-PR", "Coritiba"), "classico_local"),
    (("Grêmio", "Juventude"), "rivalidade_interestadual"), (("Flamengo", "Palmeiras"), "rivalidade_interestadual"),
    (("Flamengo", "Atlético-MG"), "rivalidade_interestadual"), (("Flamengo", "Corinthians"), "rivalidade_interestadual"),
    (("Palmeiras", "Cruzeiro"), "rivalidade_interestadual"), (("Grêmio", "Palmeiras"), "rivalidade_interestadual"),
]}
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


def snapshot(st, clubes):
    n = len(clubes); SG = st["GP"] - st["GC"]
    ordem = sorted(range(n), key=lambda t: (-st["P"][t], -st["V"][t], -SG[t], -st["GP"][t], clubes[t]))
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
    nivel = np.where(em_jogo["titulo"] | em_jogo["z4"], 2, np.where(em_jogo["g4"] | em_jogo["g6"], 1, 0))
    return em_jogo, nivel, ja_acima, podem_passar


def rotulo(em_jogo, ja_acima, podem_passar, t):
    if em_jogo["titulo"][t]: return "Título"
    if em_jogo["z4"][t]: return "Fugir do Z4"
    if em_jogo["g4"][t]: return "G4"
    if em_jogo["g6"][t]: return "G6"
    if podem_passar[t] < 1: return "Campeão"
    if ja_acima[t] >= 16: return "Rebaixado"
    return "Nada em jogo"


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
    erros = {c: int(L.J[idx[c]]) + rest[c] for c in clubes if int(L.J[idx[c]]) + rest[c] != 38}
    if erros: sys.exit(f"ERRO: J + jogos restantes != 38: {erros}")
    if not jr: sys.exit("ERRO: não há jogos restantes (campeonato encerrado)")
    rodadas = sorted({j["rodada"] for j in jr})
    keys = ("P", "J", "V", "GP", "GC", "fP", "fGP", "fGC")

    # ---------------- JOGO A JOGO ----------------
    st = {k: getattr(L, k).copy() for k in keys}
    jogos = []
    evol = {str(rodadas[0] - 1): snapshot(st, clubes)}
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
    em0, niv0, ac0, pp0 = disputa(L.P.copy(), rem_por_rodada[rodadas[0]])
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
    key = (S["P"] * 1e9 + S["V"] * 1e7 + (S["GP"] - S["GC"] + 500) * 1e4 + S["GP"] * 10
           + rng.integers(0, 10, size=(N, n)))
    order = np.argsort(-key, axis=1)
    ranks = np.empty_like(order); ranks[np.arange(N)[:, None], order] = np.arange(n)[None, :]
    prob = np.stack([np.bincount(ranks[:, t], minlength=n) for t in range(n)]) / N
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
    Vi, Ei, Di, GPi, GCi = campanha_cheia(m["V"], m["P"], m["GP"], m["GC"], L.V, E0, D0, L.GP, L.GC, 38)
    Pi = 3 * Vi + Ei
    ordem = sorted(range(n), key=lambda t: (-int(Pi[t]), -int(Vi[t]), -int(GPi[t] - GCi[t]), -float(m["P"][t]), pos_med[t], clubes[t]))
    tabela = []
    for i, t in enumerate(ordem):
        c = clubes[t]; Pm = int(Pi[t])
        tabela.append(dict(pos=i + 1, clube=c, P_atual=int(L.P[t]), P_final=Pm, ganhos=Pm - int(L.P[t]),
                           J=38, V=int(Vi[t]), E=int(Ei[t]), D=int(Di[t]), GP=int(GPi[t]),
                           GC=int(GCi[t]), SG=int(GPi[t] - GCi[t]),
                           P_jogo_a_jogo=int(st["P"][t]),
                           u10_P=int(round(L.fP[t])), briga=briga[c],
                           pts_medio=round(float(pts_med[t]), 1), pos_media=round(float(pos_med[t]), 1),
                           prob_titulo=round(float(prob[t, 0]) * 100, 1),
                           prob_g4=round(float(prob[t, :4].sum()) * 100, 1),
                           prob_g6=round(float(prob[t, :6].sum()) * 100, 1),
                           prob_z4=round(float(prob[t, 16:].sum()) * 100, 1),
                           probs_pos=[round(float(x) * 100, 1) for x in prob[t]]))
    cols = ["pos", "clube", "briga", "P_atual", "P_final", "ganhos", "J", "V", "GP", "GC", "SG", "P_jogo_a_jogo", "u10_P",
            "pts_medio", "pos_media", "prob_titulo", "prob_g4", "prob_g6", "prob_z4"]
    with open(os.path.join(out, "tabela_jogo_a_jogo.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(cols)
        for r in tabela: w.writerow([r[k] for k in cols])
    with open(os.path.join(out, "jogos_restantes.csv"), "w", newline="", encoding="utf-8") as f:
        c2 = [k for k in jogos[0].keys() if k != "confronto"] + ["vantagem_confronto", "rivalidade"]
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
                  campeao=tabela[0]["clube"], prob_campeao=tabela[0]["prob_titulo"],
                  g6=[r["clube"] for r in tabela[:6]], z4=[r["clube"] for r in tabela[16:]],
                  tabela=[(r["pos"], r["clube"], r["P_final"]) for r in tabela], brier=brier)
    json.dump(resumo, open(os.path.join(out, "resumo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "brasileirao_simulacao.html"), "w", encoding="utf-8").write(
        _versao_comum(render_html(d, tabela, jogos, N, L, evol, hist, brier)))
    print(json.dumps(resumo, ensure_ascii=False))



def render_html(d, tabela, jogos, N, L, evol, hist, brier):
    agora = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M")
    D = dict(meta=dict(data_base=d["data_base"], rodada_base=d["rodada_base"], nota=d.get("nota_base", ""),
                       fonte=d.get("fonte", ""), N=N, gerado=agora, mu=round(L.mu, 2), muH=round(L.muH, 2), muA=round(L.muA, 2)),
             tabela=tabela, jogos=jogos, evol=evol, hist=hist, brier=brier)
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
<title>Simulador do Brasileirão 2027</title>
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
.zt { --z:#e0ab00; --zt:#2b2000 } .z1 { --z:#157a43; --zt:#fff } .z2 { --z:#9bd6ae; --zt:#0c3a20 } .z3 { --z:#dcdde6; --zt:#3b3d4c } .z4 { --z:#d3263a; --zt:#fff }
:root[data-theme="dark"] .zt { --z:#ffcf3d; --zt:#2b2000 } :root[data-theme="dark"] .z1 { --z:#2fa565; --zt:#04140b } :root[data-theme="dark"] .z2 { --z:#1f5a3a; --zt:#d9f3e3 } :root[data-theme="dark"] .z3 { --z:#37335f; --zt:#d5d2ec } :root[data-theme="dark"] .z4 { --z:#ec5266; --zt:#170305 }
#dz { display:grid }
.dz-cab { display:flex; justify-content:space-between; font-size:.7rem; font-weight:600; color:var(--muted); padding-bottom:4px }
.dz-row { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:5px 10px; align-items:center; padding:9px 0; border-top:1px solid var(--line); cursor:pointer }
.dz-todos { justify-self:start; margin-top:8px }
.dz-t { font-weight:600; font-size:.92rem; min-width:0 } .dz-t .badge { width:24px; height:24px }
.dz-n { font-weight:700; font-size:1.05rem; font-variant-numeric:tabular-nums }
.dz-b { grid-column:1 / -1; display:flex; gap:2px; height:22px; border-radius:6px; overflow:hidden }
.dz-b i { background:var(--z); color:var(--zt); font-style:normal; font-size:.72rem; font-weight:700; display:flex; align-items:center; justify-content:center; min-width:0; overflow:hidden }
@media (min-width:760px) { .dz-row { grid-template-columns:170px minmax(0,1fr) 62px } .dz-b { grid-column:2; grid-row:1 } .dz-n { grid-column:3; text-align:right } }
@media (prefers-reduced-motion: no-preference) { .chart rect, .chart path { transition:opacity .2s } }
</style>
<script>(function () { /* claro ou escuro conforme o sistema, e troca na hora se o sistema mudar (25/12/2026) */
  var r = document.documentElement, m = window.matchMedia('(prefers-color-scheme: dark)');
  function tema() { r.dataset.theme = m.matches ? 'dark' : 'light'; }
  r.dataset.liga = "brasileirao"; tema(); if (m.addEventListener) m.addEventListener('change', tema); else m.addListener(tema); })();</script>
<link rel="stylesheet" href="../comum/app.css">
<link rel="stylesheet" href="../comum/liga.css">
<link rel="icon" type="image/png" href="../logos/icones/brasileirao.png">
<script>/* sem @ com PIN, o palpite não fica guardado: a página recarregada começa em branco (01/01/2027) */
try { if (!localStorage.getItem('palpites-usuario') || !/^[0-9]{4}$/.test(localStorage.getItem('palpites-pin') || '')) for (const k of ["br-sim:2027"]) localStorage.removeItem(k); } catch (e) {}</script>
<script type="application/json" id="br-data">__DATA__</script>
<div class="wrap">
  <header>
    <a class="app-home" href="../"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>Tabelas e simuladores</a>
    <div class="eyebrow">Brasileirão Série A 2027 · simulação jogo a jogo</div>
    <h1>Brasileirão 2027</h1>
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
  </div>

  <div class="view" id="v-proj" role="tabpanel" aria-labelledby="tab-proj">
    <div class="cards" id="cards"></div>

    <section class="panel" id="p-tabela">
      <h2>Tabela</h2>
      <p class="sub" id="s-tabela"></p>
      <div class="legend"><span style="--c:var(--gold)">Líder</span><span style="--c:var(--g6)">G6</span><span style="--c:var(--z4)">Z4 (rebaixamento)</span></div>
      <div class="tbl-wrap"><table>
        <thead><tr><th>#</th><th class="l">Clube</th><th>Pts</th><th>J</th><th>V-E-D</th><th>SG</th><th>Últ. 10</th><th class="l">Briga por</th><th>Final proj.</th><th>Título</th><th>G6</th><th>Z4</th></tr></thead>
        <tbody id="tb"></tbody>
      </table></div>
      <p class="sub">"Final proj." são os pontos ao fim da 38ª em número cheio, a partir da média de __NSIM__ temporadas sorteadas, arredondados de forma que a liga feche (vitórias somadas = derrotas somadas); a posição segue esses pontos. Título, G6 e Z4 são as chances nessas mesmas temporadas. Clique num time para filtrar.</p>
    </section>

    <section class="panel" id="p-heat">
      <h2>Onde cada time deve terminar</h2>
      <div class="dz-leg"><span class="zt">1º: campeão</span><span class="z1">2º ao 4º: G4</span><span class="z2">5º e 6º: G6</span><span class="z3">7º ao 16º: meio da tabela</span><span class="z4">17º ao 20º: rebaixado</span></div>
      <div id="dz"></div>
      <p class="sub">A barra inteira são 100% das __NSIM__ temporadas sorteadas. Cada cor mostra em quantas delas o time termina naquela faixa. O número à direita é a chance de terminar no G6 (amarelo e os dois verdes somados), e a lista vai da maior para a menor. Toque num time para ver só ele; toque de novo para voltar a todos.</p>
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

  <details class="method" id="metodo">
    <summary>Como a simulação funciona</summary>
    <p id="m1"></p>
    <p>Tabela final projetada: é a média das __NSIM__ temporadas. "Final proj." mostra os pontos de cada time em número cheio: vitórias, empates, derrotas e gols médios são arredondados de forma que a conta da liga feche (cada vitória projetada é a derrota de um adversário, empates aos pares, gols marcados = gols sofridos) e os pontos saem de 3 × vitórias + empates. A posição segue esses pontos (empate: vitórias, saldo e depois a média exata). Campeão, G6 e Z4 projetados seguem essa ordem. O placar de cada jogo é só o mais provável daquele jogo e serve de sugestão no Simulador.</p>
    <p>Força de cada time: ataque e defesa pesam 45% os últimos 10 jogos e 55% a temporada, puxados 30% para a média da liga. Por cima, um fator de campanha usa os pontos por jogo (50% dos últimos 10, 50% da temporada): quem pontua mais marca mais e sofre menos. Acima de 2,5 gols esperados, só metade do excesso conta.</p>
    <p>Motivação: antes de cada rodada, o modelo vê pela tabela o que cada time ainda pode ganhar ou perder. Quem briga por título, G4, G6 ou contra o Z4 joga com ataque 6% maior e defesa 6% mais firme. Quem não disputa mais nada (já garantido, já rebaixado ou sem chance de mudar de faixa) joga com ataque 5% menor e defesa 5% mais vulnerável. Isso é recalculado rodada a rodada dentro de cada uma das __NSIM__ temporadas.</p>
    <p>Confronto direto e rivalidade: cada jogo tem um peso próprio tirado do histórico entre os dois times, visto pelo mandante: retrospecto geral (30%), na casa do mandante (20%), últimos jogos entre eles, com mais peso para os recentes (30%), e mata-matas e finais (20%). Amostras pequenas são puxadas para o equilíbrio, e em rivalidades reconhecidas as forças ficam mais próximas. O efeito total no gol esperado de cada time fica limitado a 5% para mais ou para menos.</p>
    <p>Início de temporada: além dos jogos de 2027, a força de cada time usa 10 jogos de referência tirados da campanha de 2026 (puxada um terço para a média; os promovidos começam com o perfil de quem briga contra o rebaixamento). Com 10 jogos disputados, metade da força vem de 2027; com 30, três quartos. Clássicos (Fla-Flu, Choque-Rei, Majestoso, Clássico Mineiro, Ba-Vi, Atletiba e outros) são tratados como jogos mais equilibrados.</p>
    <p id="m-mercado"></p>
    <p>Desempate (regulamento CBF 2026, usado até a CBF publicar o regulamento de 2027): pontos, vitórias, saldo de gols e gols pró. Jogo sem placar confirmado por fonte confiável continua entre os jogos restantes e é citado na nota da base.</p>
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
  const zona = (p) => p === 1 ? 'z-tit' : p <= 6 ? 'z-g6' : p >= 17 ? 'z-z4' : '';
  const zcor = (p) => p === 1 ? 'var(--gold)' : p <= 6 ? 'var(--g6)' : p >= 17 ? 'var(--z4)' : 'var(--muted)';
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
    'Flamengo': ['FLA', hoops('#C8102E', '#111'), '#fff', '#111'],
    'Palmeiras': ['PAL', '#006437', '#fff', '#00351d'],
    'Cruzeiro': ['CRU', '#1B3B8C', '#fff', '#0d1f4d'],
    'Fluminense': ['FLU', tri('#7A0E2B', '#00613C'), '#fff', '#111'],
    'Athletico-PR': ['CAP', hoops('#C8102E', '#111'), '#fff', '#111'],
    'Bahia': ['BAH', faixa('#fff', '#0033A0', '#E30613'), '#0033A0', '#fff', 1],
    'Atlético-MG': ['CAM', listras('#111', '#fff'), '#fff', '#111'],
    'Bragantino': ['RBB', '#fff', '#C8102E', '#fff'],
    'Santos': ['SAN', '#fff', '#111', '#fff'],
    'Vasco': ['VAS', 'linear-gradient(135deg,#111 0 36%,#fff 36% 58%,#111 58%)', '#fff', '#111'],
    'Coritiba': ['CFC', hoops('#fff', '#00543C'), '#fff', '#00543C'],
    'São Paulo': ['SAO', faixa('#fff', '#E30613', '#111'), '#111', '#fff', 1],
    'Botafogo': ['BOT', listras('#111', '#fff'), '#fff', '#111'],
    'Vitória': ['VIT', hoops('#E30613', '#111'), '#fff', '#111'],
    'Mirassol': ['MIR', '#F6D300', '#00843D', '#F6D300'],
    'Corinthians': ['COR', '#fff', '#111', '#fff'],
    'Internacional': ['INT', '#D50000', '#fff', '#7a0000'],
    'Grêmio': ['GRE', tri('#0D80BF', '#111'), '#fff', '#111'],
    'Remo': ['REM', '#0B1F4B', '#fff', '#050f26'],
    'Chapecoense': ['CHA', '#00883D', '#fff', '#00431e'],
    'Novorizontino': ['NOV', listras('#F6D300', '#111'), '#111', '#F6D300'],
    'Juventude': ['JUV', listras('#007A33', '#fff'), '#fff', '#00431e'],
    'Fortaleza': ['FOR', faixa('#0033A0', '#E30613', '#fff'), '#fff', '#0033A0'],
    'Vila Nova': ['VIL', '#C8102E', '#fff', '#7a0000']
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
  $('base-txt').textContent = `Base: classificação de ${M.data_base}, após a ${M.rodada_base} rodada${M.nota ? ' (' + M.nota + ')' : ''}. Os ${D.jogos.length} jogos restantes foram sorteados em ${ptn(M.N)} temporadas completas, rodada a rodada; a tabela final é a média delas. Fonte: ${M.fonte}. Atualizado em ${M.gerado} (Brasília).`;
  $('m1').textContent = `São sorteadas ${ptn(M.N)} temporadas completas, rodada a rodada, com gols de distribuição de Poisson; dentro de cada temporada a tabela e a forma dos times são atualizadas antes da rodada seguinte. Média da liga: ${M.mu.toLocaleString('pt-BR')} gols por time por jogo (${M.muH.toLocaleString('pt-BR')} do mandante, ${M.muA.toLocaleString('pt-BR')} do visitante).`;

  const f1 = (x) => Number(x).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  { const B = D.brier || {}; const CM = B.mercado || {}; const w = B.peso_mercado ?? 0.5;
    $('m-mercado').textContent = (B.n_linhas ? `Mercado: nos ${B.n_linhas} jogos com cotação publicada, o gol esperado é ${Math.round(100 - 100 * w)}% do modelo e ${Math.round(100 * w)}% do que as cotações (1, X, 2) indicam. Fonte: ${B.linhas_fonte}. ` : 'Mercado: nenhuma cotação registrada nesta atualização; todos os jogos usam só o modelo. ')
      + 'O peso do mercado se ajusta sozinho: a cada jogo disputado, o modelo compara quem acertou mais e move o peso aos poucos, entre 25% e 85% (começa em 50%).'
      + (CM.n ? ` Até agora (${CM.n} jogos com cotação): só o modelo teria Brier ${CM.brier_modelo.toLocaleString('pt-BR')}, só o mercado ${CM.brier_mercado.toLocaleString('pt-BR')}.` : ''); }
  $('m-brier').textContent = D.brier && D.brier.n ? `Acerto do modelo até agora: ${D.brier.n} jogos, Brier ${D.brier.brier.toLocaleString('pt-BR', { minimumFractionDigits: 3 })} (quanto menor, melhor; chutar 1/3 para tudo dá 0,667).` : 'Acerto do modelo até agora: ainda sem jogos conferidos (as previsões da próxima rodada são guardadas antes dos jogos; chutar 1/3 para tudo dá Brier 0,667).';

  // ---- briga por
  const CHIP = { 'Título': 'tit', 'Fugir do Z4': 'z4', 'G4': 'g6', 'G6': 'g6', 'Campeão': 'camp', 'Rebaixado': 'reb', 'Nada em jogo': '' };
  const chip = (parent, txt) => el('span', { class: 'chip ' + (CHIP[txt] ?? '') }, parent, txt);
  const baseTab = D.evol[baseR];
  const posFinal = Object.fromEntries(D.tabela.map((r) => [r.clube, r.pos]));

  // ---- cartões
  function cards() {
    const box = $('cards'); box.replaceChildren();
    const card = (cls, lbl, big, small) => { const c = el('div', { class: 'card ' + cls }, box); el('div', { class: 'lbl' }, c, lbl); if (big !== null) el('div', { class: 'big' }, c, big); if (small) el('div', { class: 'small' }, c, small); return c; };
    if (!st.time) {
      const lid = D.tabela[0];
      const c0 = card('gold', 'Campeão projetado', null, `${lid.P_final} pontos na projeção · ${pct(lid.prob_titulo)} de chance de título`);
      const bg = el('div', { class: 'big' }); nome(bg, lid.clube); c0.insertBefore(bg, c0.lastChild);
      lista(card('blue', 'G6 projetado', null, null), D.tabela.slice(0, 6).map((r) => r.clube));
      lista(card('red', 'Z4 projetado', null, null), D.tabela.slice(16).map((r) => r.clube));
    } else {
      const f = final[st.time], b = baseTab.find((x) => x.clube === st.time);
      const c1 = card(f.pos === 1 ? 'gold' : '', 'Hoje → fim (projeção)', `${b.pos}º → ${f.pos}º`, `${b.P} → ${f.P_final} pontos`);
      const c2 = card('', 'Briga por', null, null); const d2 = el('div', { class: 'clist' }, c2); nome(d2, st.time); chip(d2, f.briga);
      card('', 'Chance de título', pct(f.prob_titulo), `G4: ${pct(f.prob_g4)}`);
      card('blue', 'Chance de G6', pct(f.prob_g6), `Posição mais provável: ${f.probs_pos.indexOf(Math.max(...f.probs_pos)) + 1}º`);
      card('red', 'Chance de Z4', pct(f.prob_z4), `Últimos 10 jogos: ${f.u10_P} pontos`);
    }
  }

  // ---- tabela (atual + projeção)
  function tabelaPrincipal() {
    $('s-tabela').textContent = `Classificação real de ${M.data_base}, com a projeção até o fim do campeonato ao lado.`;
    const tb = $('tb'); tb.replaceChildren();
    for (const r of baseTab) {
      const f = final[r.clube];
      const tr = el('tr', { class: zona(r.pos) + (st.time === r.clube ? ' sel' : '') }, tb);
      el('td', { class: 'pos' }, tr, r.pos); cel(tr, r.clube);
      el('td', { class: 'strong' }, tr, r.P); el('td', {}, tr, r.J); el('td', {}, tr, `${r.V}-${r.E}-${r.D}`);
      el('td', {}, tr, r.SG > 0 ? '+' + r.SG : r.SG); el('td', { class: 'muted' }, tr, f.u10_P);
      chip(el('td', { class: 'l' }, tr), f.briga);
      const mov = r.pos - f.pos;
      const tdp = el('td', {}, tr); el('span', { class: 'strong' }, tdp, f.P_final + ' · ' + f.pos + 'º ');
      el('span', { class: mov > 0 ? 'up' : mov < 0 ? 'down' : 'muted' }, tdp, mov > 0 ? '▲' + mov : mov < 0 ? '▼' + (-mov) : '');
      el('td', {}, tr, pct(f.prob_titulo)); el('td', {}, tr, pct(f.prob_g6)); el('td', {}, tr, pct(f.prob_z4));
      tr.addEventListener('click', () => setTime(r.clube));
    }
  }

  // ---- onde cada time deve terminar: uma barra por time, em 5 faixas (01/01/2027, no lugar do mapa de posições)
  function heat() {
    const box = $('dz'); box.replaceChildren();
    const lst = D.tabela.filter((r) => !st.time || r.clube === st.time).sort((a, b) => b.prob_g6 - a.prob_g6 || b.prob_g4 - a.prob_g4 || a.prob_z4 - b.prob_z4);
    const cab = el('div', { class: 'dz-cab' }, box); el('span', {}, cab, 'Time'); el('span', {}, cab, 'Chance de G6');
    for (const f of lst) {
      const meio = Math.max(0, 100 - f.prob_g6 - f.prob_z4), fx = [['zt', f.prob_titulo, 'título'], ['z1', f.prob_g4 - f.prob_titulo, '2º ao 4º'], ['z2', f.prob_g6 - f.prob_g4, '5º e 6º'], ['z3', meio, '7º ao 16º'], ['z4', f.prob_z4, 'rebaixado']];
      const row = el('div', { class: 'dz-row' }, box);
      nome(el('div', { class: 'dz-t' }, row), f.clube); el('div', { class: 'dz-n' }, row, f.prob_g6 >= 1 && f.prob_g6 <= 99 ? Math.round(f.prob_g6) + '%' : f.prob_g6 === 100 ? '100%' : pct(f.prob_g6));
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
  try { aba = localStorage.getItem('br-aba') === 'sim' ? 'sim' : 'proj'; } catch (e) {}
  function setAba(a) {
    aba = a; try { localStorage.setItem('br-aba', a); } catch (e) {}
    for (const k of ['proj', 'sim']) { $('v-' + k).hidden = k !== a; $('tab-' + k).setAttribute('aria-selected', String(k === a)); }
    render();
  }
  for (const k of ['proj', 'sim']) $('tab-' + k).addEventListener('click', () => setAba(k));

  // ---- simulador
  const SKEY = 'br-sim:2027';   // fixa (14/12/2026)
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

  function calcSim() {
    const m = {}; for (const r of baseTab) m[r.clube] = { ...r };
    for (const j of D.jogos) {
      const v = sim[gid(j)]; if (!valido(v)) continue;
      const h = m[j.mandante], a = m[j.visitante], [gh, ga] = v;
      h.J++; a.J++; h.GP += gh; h.GC += ga; a.GP += ga; a.GC += gh;
      if (gh > ga) { h.P += 3; h.V++; a.D++; } else if (gh < ga) { a.P += 3; a.V++; h.D++; } else { h.P++; a.P++; h.E++; a.E++; }
    }
    const arr = Object.values(m).map((r) => ({ ...r, SG: r.GP - r.GC }));
    arr.sort((x, y) => y.P - x.P || y.V - x.V || y.SG - x.SG || y.GP - x.GP || x.clube.localeCompare(y.clube, 'pt-BR'));
    arr.forEach((r, i) => { r.pos = i + 1; });
    return arr;
  }
  function simTabela() {
    const t = calcSim(); const bpos = Object.fromEntries(baseTab.map((r) => [r.clube, r.pos]));
    const n = D.jogos.filter((j) => valido(sim[gid(j)])).length;
    $('sim-count').textContent = `${n} de ${D.jogos.length} jogos preenchidos`;
    const cb = $('sim-cards'); cb.replaceChildren();
    const mk = (cls, lbl) => { const c = el('div', { class: 'card ' + cls }, cb); el('div', { class: 'lbl' }, c, lbl); return c; };
    const cl = mk('gold', n === D.jogos.length ? 'Campeão' : 'Líder'); const bl = el('div', { class: 'big' }, cl); nome(bl, t[0].clube); el('div', { class: 'small' }, cl, t[0].P + ' pontos');
    lista(mk('blue', 'G6'), t.slice(0, 6).map((r) => r.clube));
    lista(mk('red', 'Z4'), t.slice(16).map((r) => r.clube));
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

  function render() {
    $('f-time').value = st.time; $('f-rod').value = st.rod;
    $('f-state').textContent = (st.time || 'Todos os times') + ' · ' + (st.rod ? st.rod + 'ª rodada' : 'todas as rodadas');
    if (aba === 'proj') { cards(); tabelaPrincipal(); heat(); jogos(); }
    else { simJogos(); simTabela(); }
  }
  setAba(aba);
  let rt, lastW = 0; new ResizeObserver((ents) => { const w = Math.round(ents[0].contentRect.width); if (w === lastW) return; lastW = w; clearTimeout(rt); rt = setTimeout(() => {}, 120); }).observe(document.querySelector('.wrap'));
})();
</script>
<script>window.APP_TABS = {"chave": "bra-app-aba", "proximos": true, "tabs": [{"id": "tabela", "rotulo": "Tabela", "aba": "proj", "paineis": ["#p-tabela"]}, {"id": "jogos", "rotulo": "Jogos", "aba": "proj", "paineis": ["#p-proximos"]}, {"id": "chances", "rotulo": "Chances", "aba": "proj", "paineis": ["#cards", "#p-heat"]}, {"id": "simulador", "rotulo": "Simulador", "aba": "sim"}]};</script>
<script src="../comum/app.js"></script>
<script>window.PALPITES = {"simulador": "brasileirao", "chaves": ["br-sim:2027"], "ancora": "#sim-clear"};</script>
<script src="../comum/palpites.js"></script>
<script src="../comum/liga.js"></script>  <!-- liga.js também busca a versão nova da página ao abrir -->
'''


if __name__ == "__main__":
    main()
