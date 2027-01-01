#!/usr/bin/env python3
"""
Simulação do College Football Playoff 2026-27 (12 times) e página do college football — no padrão do simulador da NFL (01/01/2027)

USO:  python3 simula.py dados.json pasta_saida [sorteios=50000]

dados.json:
  times: {time: {conf, sigla, W, L, conf_rec, espn_id, forca: {sp, srs, fpi} (só quem ainda joga ou está no playoff)}}
  seeds: [12 times, do seed 1 ao 12]           ranking: [{time, rec}] (ranking final do comitê, 06/12/2026)
  chave: 11 jogos com id fixo (r1a-d, qfa-d, sfa-b, fin); mandante/visitante nulos enquanto não definidos
  bowls: jogos fora do playoff                 spread = linha do mandante (negativo = mandante favorito)

MODELO
- Força em pontos acima da média: média simples de SP+, SRS e FPI.
- Margem = força do mandante − força do visitante + 2,5 de mando (só na 1ª rodada; quartas em diante é campo neutro).
- Jogos com linha de aposta: margem = 50% modelo + 50% linha. Resultado ~ Normal(margem, desvio 16).
- Chave FIXA, sem reordenar: 8x9 pega o seed 1, 5x12 o seed 4, 6x11 o seed 3 e 7x10 o seed 2; Orange = lado do 1 e do 4,
  Sugar = lado do 2 e do 3.
- Jogos disputados entram com o resultado real. 50.000 chaves completas.
"""
import hashlib, json, os, sys
from datetime import datetime, timedelta, timezone
import numpy as np

HFA = 2.5; SD = 16.0; PESO = 0.5; SEED = 2026; VERSAO = "v1 (01/01/2027)"
# jogo -> de onde vêm os dois lados: número = seed, texto = vencedor daquele jogo
ARVORE = {"r1a": (8, 9), "r1b": (5, 12), "r1c": (6, 11), "r1d": (7, 10),
          "qfa": (1, "r1a"), "qfb": (4, "r1b"), "qfc": (3, "r1c"), "qfd": (2, "r1d"),
          "sfa": ("qfa", "qfb"), "sfb": ("qfd", "qfc"), "fin": ("sfa", "sfb")}
FASES = {"q": ("qfa", "qfb", "qfc", "qfd"), "s": ("sfa", "sfb"), "f": ("fin",)}


def Phi(z):
    from math import erf, sqrt
    return 0.5 * (1 + erf(z / sqrt(2)))


def forca(x):
    f = x.get("forca")
    return round((f["sp"] + f["srs"] + f["fpi"]) / 3, 2) if f else None


def preenche(d):
    """Completa os lados da chave com quem já se classificou (vencedores dos jogos disputados)."""
    J = {j["id"]: j for j in d["chave"]}
    ven = {i: (j["mandante"] if j["pm"] > j["pv"] else j["visitante"]) for i, j in J.items() if j.get("pm") is not None}
    for i, lados in ARVORE.items():
        ts = [d["seeds"][x - 1] if isinstance(x, int) else ven.get(x) for x in lados]
        j = J[i]
        if j.get("mandante") and j.get("visitante"):
            if all(ts) and {j["mandante"], j["visitante"]} != set(ts):
                sys.exit(f"ERRO: {i} tem {j['mandante']} x {j['visitante']}, mas a chave pede {ts}")
        else:
            j["mandante"], j["visitante"] = ts
    return J


def margens(d, j, R):
    """(margem usada, margem só do modelo) do mandante num jogo com os dois times definidos."""
    casa = HFA if j["id"].startswith("r1") else 0.0
    mod = R[j["mandante"]] - R[j["visitante"]] + casa
    sp = j.get("spread")
    return (mod if sp is None else (1 - PESO) * mod + PESO * -sp), mod


def sorteia(d, J, R, N, conta):
    """Joga N chaves; `conta` = ids dos jogos cujo resultado real vale. Devolve {id: vencedor (índice) em cada chave}."""
    rng = np.random.default_rng(SEED); S = d["seeds"]; r = np.array([R[t] for t in S]); ix = {t: k for k, t in enumerate(S)}
    V = {}
    for i, lados in ARVORE.items():
        a, b = (np.full(N, x - 1) if isinstance(x, int) else V[x] for x in lados)
        j = J[i]; z = rng.standard_normal(N)
        if i in conta and j.get("pm") is not None:
            V[i] = np.full(N, ix[j["mandante"] if j["pm"] > j["pv"] else j["visitante"]]); continue
        mu = r[a] - r[b] + (HFA if i.startswith("r1") else 0)
        if j.get("spread") is not None and j.get("mandante") and j.get("visitante"):      # linha vale só para aquele confronto
            h, v = ix[j["mandante"]], ix[j["visitante"]]
            mu = np.where((a == h) & (b == v), (1 - PESO) * mu - PESO * j["spread"], mu)
            mu = np.where((a == v) & (b == h), (1 - PESO) * mu + PESO * j["spread"], mu)
        V[i] = np.where(mu + SD * z > 0, a, b)
    return V


def chances(V, n=12):
    out = {"c": np.bincount(V["fin"], minlength=n)}
    out["f"] = sum(np.bincount(V[i], minlength=n) for i in FASES["s"])
    out["s"] = sum(np.bincount(V[i], minlength=n) for i in FASES["q"])
    N = len(V["fin"])
    return {k: v / N * 100 for k, v in out.items()}


def main():
    dp, out = sys.argv[1], sys.argv[2]
    N = int(sys.argv[3]) if len(sys.argv) > 3 else 50000
    os.makedirs(out, exist_ok=True)
    d = json.load(open(dp, encoding="utf-8")); T = d["times"]; S = d["seeds"]
    assert len(S) == 12 and all(t in T for t in S), "seeds"
    R = {t: forca(x) for t, x in T.items()}
    J = preenche(d)
    feitos = [i for i in ARVORE if J[i].get("pm") is not None]
    V = sorteia(d, J, R, N, feitos); P = chances(V)
    vivos_q = set(S[:4]) | {t for i in ("r1a", "r1b", "r1c", "r1d") if J[i].get("pm") is not None
                            for t in [J[i]["mandante"] if J[i]["pm"] > J[i]["pv"] else J[i]["visitante"]]}
    elim = {J[i]["visitante"] if J[i]["pm"] > J[i]["pv"] else J[i]["mandante"] for i in feitos}
    quart = {t: (100.0 if t in vivos_q else 0.0) for t in S}
    if len(vivos_q) < 8:
        for i in ("r1a", "r1b", "r1c", "r1d"):
            c = np.bincount(V[i], minlength=12) / N * 100
            for x in ARVORE[i]: quart[S[x - 1]] = float(c[x - 1])
    playoff = [dict(time=t, seed=k + 1, forca=R[t], fora=t in elim, po_q=round(quart[t], 1), po_s=round(float(P["s"][k]), 1),
                    po_f=round(float(P["f"][k]), 1), po_c=round(float(P["c"][k]), 1)) for k, t in enumerate(S)]

    def jogo(j):
        x = {k: j.get(k) for k in ("id", "nome", "inicio", "local", "mandante", "visitante", "pm", "pv", "spread", "fonte_linha", "obs", "provisorio")}
        if j.get("mandante") and j.get("visitante") and R[j["mandante"]] is not None and R[j["visitante"]] is not None:
            mu, mod = margens(d, j, R)
            x.update(margem=round(mu, 1), margem_modelo=round(mod, 1), p_mandante=round(Phi(mu / SD) * 100, 1), p_modelo=round(Phi(mod / SD) * 100, 1))
            if round(x["p_mandante"] * 10) % 10 == 5: x["p_mandante"] = round(x["p_mandante"] + .1, 1)     # evita 71% x 30% na tela
            x["p_visitante"] = round(100 - x["p_mandante"], 1)
        return x
    chave = [jogo(J[i]) for i in ARVORE]; bowls = [jogo(j) for j in d["bowls"]]
    # jogos que mais mexem: chance de título de cada time conforme quem vence
    impactos = []
    for i in ARVORE:
        j = J[i]
        if j.get("pm") is not None or not (j.get("mandante") and j.get("visitante")) or i == "fin": continue
        h, a = S.index(j["mandante"]), S.index(j["visitante"]); mh, ma = V[i] == h, V[i] == a
        ch = np.bincount(V["fin"][mh], minlength=12) / max(1, mh.sum()) * 100; ca = np.bincount(V["fin"][ma], minlength=12) / max(1, ma.sum()) * 100
        ts = sorted((k for k in range(12) if max(ch[k], ca[k]) >= .05), key=lambda k: -abs(ch[k] - ca[k]))[:5]
        impactos.append(dict(mandante=j["mandante"], visitante=j["visitante"], nome=j["nome"], inicio=j["inicio"],
                             mexe=round(float(np.abs(ch - ca).sum()), 1), times=[[S[k], round(float(ch[k]), 1), round(float(ca[k]), 1)] for k in ts]))
    impactos.sort(key=lambda g: -g["mexe"])
    # evolução: a mesma chave, com os resultados entrando dia a dia
    dias = sorted({J[i]["inicio"][:10] for i in feitos}); hist = []
    for k in range(len(dias) + 1):
        conta = [i for i in feitos if J[i]["inicio"][:10] in dias[:k]]
        c = chances(sorteia(d, J, R, N, conta))["c"]
        hist.append(dict(rotulo="Início" if k == 0 else f"{dias[k-1][8:]}/{dias[k-1][5:7]}", chances={t: round(float(c[q]), 1) for q, t in enumerate(S)}))
    agora = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M")
    prox = sorted([j for j in chave + bowls if j["pm"] is None and j["mandante"] and j["visitante"]], key=lambda j: j["inicio"])
    D = dict(meta=dict(gerado=agora, data_base=d["data_base"], nota=d.get("nota_base", ""), fonte=d.get("fonte", ""), N=N, sd=SD, hfa=HFA, peso=PESO,
                       versao=VERSAO, campeao=S[int(V["fin"][0])] if "fin" in feitos else None, n_linhas=sum(1 for j in prox if j["spread"] is not None)),
             tabela=[dict(time=t, conf=x["conf"], sigla=x["sigla"], W=x["W"], L=x["L"], T=0, conf_rec=x["conf_rec"]) for t, x in T.items()],
             seeds=S, ranking=d["ranking"], playoff=playoff, chave=chave, arvore=ARVORE, bowls=bowls, jogos=prox, impactos=impactos, historico=hist)
    html = TEMPLATE.replace("__NSIM__", f"{N:,}".replace(",", ".")).replace("__DATA__", json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(_versao_comum(html))
    for p in sorted(playoff, key=lambda p: -p["po_c"]): print(p["seed"], p["time"], p["forca"], p["po_s"], p["po_f"], p["po_c"])
    print("soma dos títulos:", round(sum(p["po_c"] for p in playoff), 1))


def _versao_comum(html):
    """Cache: acrescenta ?v=<hash> aos arquivos de comum/, para o navegador não usar a versão antiga."""
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "comum")
    for nome in ("liga.css", "liga.js", "app.css", "app.js", "palpites.js"):
        try:
            v = hashlib.md5(open(os.path.join(base, nome), "rb").read()).hexdigest()[:8]
            html = html.replace(f'../comum/{nome}"', f'../comum/{nome}?v={v}"')
        except OSError:
            pass
    return html


TEMPLATE = r'''<!DOCTYPE html>
<html lang="pt-BR">
<meta charset="utf-8">
<title>Simulador do College Football</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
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
<script>(function () { /* claro ou escuro conforme o sistema, e troca na hora se o sistema mudar */
  var r = document.documentElement, m = window.matchMedia('(prefers-color-scheme: dark)');
  function tema() { r.dataset.theme = m.matches ? 'dark' : 'light'; }
  r.dataset.liga = "cfb"; tema(); if (m.addEventListener) m.addEventListener('change', tema); else m.addListener(tema); })();</script>
<link rel="stylesheet" href="../comum/app.css">
<link rel="stylesheet" href="../comum/liga.css">
<link rel="icon" type="image/png" href="../logos/icones/cfb.png">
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
/* ---- college football (01/01/2027) */
.cl .nm { white-space:normal; overflow-wrap:break-word }
.ser > .tag { display:flex !important; justify-content:space-between; gap:8px }
.ser > .tag span:last-child { text-align:right; text-transform:none; letter-spacing:0; font-weight:600 }
.conf { border-top:1px solid var(--app-line) } .conf:first-of-type { border-top:0 }
.conf > summary { cursor:pointer; list-style:none; display:flex; align-items:center; gap:8px; min-height:46px; font-weight:700 }
.conf > summary::-webkit-details-marker { display:none }
.conf > summary small { color:var(--app-mut); font-weight:500; margin-left:auto }
.conf > summary::after { content:"▾"; color:var(--app-mut) } .conf[open] > summary::after { content:"▴" }
.cfb-tbl { table-layout:fixed } .cfb-tbl th:not(:first-child), .cfb-tbl td:not(:first-child) { width:4.6em } .cfb-tbl td.club { white-space:normal }
.cfb-tbl .rk { color:var(--app-mut); font-size:.72rem; font-weight:600; flex:none }
.rank { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr)); gap:0 28px }
.rank .rl { display:grid; grid-template-columns:1.8em minmax(0,1fr) auto; gap:8px; align-items:center; min-height:44px; border-bottom:1px solid var(--app-line); cursor:pointer; font-weight:600; font-size:.9rem }
.rank .rl > b { text-align:right; color:var(--app-mut); font-variant-numeric:tabular-nums } .rank .rl .badge, .cfb-tbl .badge { width:26px; height:26px }
.rank .rl small { color:var(--app-mut); font-weight:600; text-align:right; font-variant-numeric:tabular-nums } .rank .rl small i { font-style:normal; color:var(--accent); font-weight:700 }
.rl.sel { background:var(--sel) }
.bw { display:grid; grid-template-columns:minmax(0,1fr) 92px minmax(0,1fr); gap:8px; align-items:center; padding:9px 0; border-top:1px solid var(--app-line); font-size:.86rem; font-weight:600 }
.bw .r { text-align:right } .bw .r .cl { justify-content:flex-end } .bw .badge { width:24px; height:24px } .bw .p { color:var(--app-mut) } .bw .c { text-align:center; font-weight:700; font-variant-numeric:tabular-nums }
.bw .c small { display:block; font-size:.66rem; font-weight:600; color:var(--app-mut); line-height:1.2 }
.cards .big .badge { width:40px; height:40px }
@media (max-width:520px) { #tb-po td, #v-po .tbl-wrap th { padding-inline:5px !important } #tb-po td.club .badge { width:22px; height:22px } #v-po .tbl-wrap th { letter-spacing:0; white-space:normal }
  .bw { grid-template-columns:minmax(0,1fr) 78px minmax(0,1fr); font-size:.8rem } .card .big { font-size:1.2rem !important } }
#v-po .ser .badge { width:26px; height:26px; overflow:hidden }
.ser .lado { min-height:44px } .ser .lado > span:not(.sd) { display:inline-flex; align-items:center }
.bracket.ko .feitos { margin-top:10px; border-top:1px solid var(--app-line) } .scores input { min-height:36px; width:60px }
tr.fora td { color:var(--app-mut) } tr.fora .badge { opacity:.5 }
</style>
<script>/* sem @ com PIN, o palpite não fica guardado: a página recarregada começa em branco */
try { if (!localStorage.getItem('palpites-usuario') || !/^[0-9]{4}$/.test(localStorage.getItem('palpites-pin') || '')) localStorage.removeItem('cfb-po:2026'); } catch (e) {}</script>
<script type="application/json" id="br-data">__DATA__</script>
<div class="wrap">
  <header>
    <a class="app-home" href="../"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>Tabelas e simuladores</a>
    <h1 id="titulo">College Football: Playoff</h1>
    <details class="base"><summary id="base-sum">Atualizado</summary><p class="sub" id="base-txt"></p></details>
  </header>
  <div class="tabs" role="tablist" aria-label="Seções">
    <button type="button" class="tab" role="tab" id="tab-proj" aria-controls="v-proj" aria-selected="false">Projeção</button>
    <button type="button" class="tab" role="tab" id="tab-po" aria-controls="v-po" aria-selected="true">Playoff</button>
  </div>
  <div class="filters" role="search">
    <label for="f-time">Time<select id="f-time"><option value="">Todos os times</option></select></label>
    <button type="button" id="f-reset">Limpar</button>
  </div>

  <div class="view" id="v-proj" role="tabpanel" hidden>
    <section class="panel" id="p-bowls"><h2>Resultados da pós-temporada</h2><div id="bowls"></div></section>
    <section class="panel" id="p-imp" hidden>
      <h2>Jogos que mais mexem</h2>
      <p class="sub">Chance de título de cada time conforme quem vence o jogo, nas __NSIM__ chaves sorteadas.</p>
      <div class="imp-list" id="imp"></div>
    </section>
    <div class="cards" id="cards"></div>
    <section class="panel evol" id="p-evol" hidden>
      <h2>Evolução da chance de título</h2>
      <p class="sub">Como a chance mudou com os resultados do playoff, dia a dia. Todos os pontos usam a força atual dos times e as linhas já publicadas; só os resultados mudam.</p>
      <div id="evol"></div><div class="leg" id="evol-leg"></div>
    </section>
    <section class="panel" id="p-rank"><h2>Ranking final do comitê (06/12/2026)</h2><div class="rank" id="rank"></div></section>
    <section class="panel" id="p-confs"><h2>Classificação por conferência</h2><div id="confs"></div></section>
  </div>

  <div class="view" id="v-po" role="tabpanel">
    <div class="cards" id="po-cards"></div>
    <section class="panel">
      <h2>Simulador do playoff</h2>
      <p class="sub">Toque em quem vence cada jogo (toque de novo para desfazer) ou digite o placar. Só entram os jogos que faltam: os já disputados ficam travados com o resultado real. A chave é fixa: não muda a ordem depois de cada rodada.</p>
      <div class="sim-tools">
        <button type="button" class="btn pri" id="po-fill-empty">Completar vazios com a projeção</button>
        <button type="button" class="btn" id="po-sorteia" title="Cada toque sorteia de novo todos os jogos em aberto, pelas chances de cada um">Sortear resultados</button>
        <button type="button" class="btn" id="po-clear">Limpar tudo</button>
      </div>
      <div id="sim-share"></div>
    </section>
    <div class="po-duas">
      <section class="panel"><h2>Caminho do Orange Bowl</h2><div class="bracket ko um" id="br-a"></div></section>
      <section class="panel"><h2>Caminho do Sugar Bowl</h2><div class="bracket ko um" id="br-b"></div></section>
    </div>
    <section class="panel"><h2>Final nacional</h2><div class="bracket ko um" id="br-f"></div></section>
    <section class="panel" id="p-fases">
      <h2>Chance de chegar a cada fase</h2>
      <p class="sub">Em __NSIM__ chaves sorteadas a partir dos resultados reais. Não muda com os seus palpites.</p>
      <div class="tbl-wrap"><table><thead><tr><th class="l">Time</th><th>Semifinal</th><th>Final</th><th>Título</th></tr></thead><tbody id="tb-po"></tbody></table></div>
    </section>
  </div>

  <details class="method" id="metodo">
    <summary>Como a simulação funciona</summary>
    <p>Modelo v1 (01/01/2027). O playoff é sorteado __NSIM__ vezes a partir dos resultados reais. Cada porcentagem é a fração das vezes em que aquilo aconteceu.</p>
    <p>Força de cada time, em pontos acima da média: média simples de três índices públicos, o SP+, o SRS e o FPI, com dados até a semana 16 da temporada 2026. A diferença de força dá a margem esperada, com desvio de 16 pontos. O mando vale 2,5 pontos só na 1ª rodada, jogada no campus do melhor seed; das quartas em diante é campo neutro.</p>
    <p id="m-mercado"></p>
    <p>Chave: 12 times, com os seeds 1 a 4 de folga na 1ª rodada. Quem vence 8 x 9 pega o seed 1, 5 x 12 o seed 4, 6 x 11 o seed 3 e 7 x 10 o seed 2. A chave é fixa até a final.</p>
    <p>Semifinais e final ainda sem confronto definido não têm linha de aposta, então usam só o modelo. Por isso a chance de título pode ser diferente da que as casas de aposta mostram.</p>
    <p>Para guardar os palpites e ver em qualquer aparelho, entre com um @ e um PIN de 4 números. Sem entrar, eles somem ao recarregar a página.</p>
    <p>É uma estimativa estatística, não uma previsão: lesões, escalações e clima não entram no modelo.</p>
  </details>
</div>
<script>
(function () {
  const D = JSON.parse(document.getElementById('br-data').textContent), M = D.meta, $ = (id) => document.getElementById(id);
  const NS = 'http://www.w3.org/2000/svg', st = { time: '' };
  const ptn = (x) => Number(x).toLocaleString('pt-BR');
  const pct = (p) => p === 0 ? '—' : p < 0.1 ? '<0,1%' : p > 99.9 && p < 100 ? '>99,9%' : p.toLocaleString('pt-BR', { minimumFractionDigits: p === 100 ? 0 : 1, maximumFractionDigits: 1 }) + '%';
  const T = Object.fromEntries(D.tabela.map((r) => [r.time, r])), P = Object.fromEntries(D.playoff.map((r) => [r.time, r]));
  const J = Object.fromEntries(D.chave.map((j) => [j.id, j])), POS = Object.fromEntries(D.ranking.map((r, i) => [r.time, i + 1]));
  const sd = (t) => D.seeds.indexOf(t) + 1, rec = (t) => `${T[t].W}-${T[t].L}`;
  const quando = (s, hora = true) => { const m = /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/.exec(s || ''); if (!m) return 'A definir';
    const dia = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'][new Date(+m[1], +m[2] - 1, +m[3]).getDay()];
    return `${dia} ${m[3]}/${m[2]}` + (hora ? ` · ${+m[4]}h${m[5] === '00' ? '' : m[5]}` : ''); };
  function el(tag, attrs, parent, text) {
    const e = ['svg', 'line', 'path', 'text', 'circle'].includes(tag) ? document.createElementNS(NS, tag) : document.createElement(tag);
    for (const k in (attrs || {})) e.setAttribute(k, attrs[k]);
    if (text !== undefined) e.textContent = text; if (parent) parent.appendChild(e); return e;
  }
  let ESC = {};
  fetch('escudos/escudos.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : {})).then((m) => { ESC = m || {}; render(); }).catch(() => {});
  function selo(c) {
    const sg = T[c].sigla, sp = el('span', { class: 'badge', 'aria-hidden': 'true', title: c, style: '--pat:#3a3a3f;--tx:#fff;--in:#3a3a3f;--pat0:#3a3a3f;--tx0:#fff;--sh:#3a3a3f' }, null, sg); if (sg.length > 3) sp.style.setProperty('font-size', '6.5px');
    if (ESC[c]) { sp.classList.add('esc'); sp.textContent = ''; const im = el('img', { src: ESC[c], alt: '', loading: 'lazy', decoding: 'async' }, sp);
      im.onerror = () => { sp.classList.remove('esc'); sp.textContent = sg; }; }
    sp.addEventListener('click', (e) => { if (sp.closest('button, select, a, summary')) return; e.stopPropagation(); setTime(c); });
    return sp;
  }
  function nome(parent, c, dir) { const w = el('span', { class: 'cl' }, parent); if (!dir) w.appendChild(selo(c)); el('span', { class: 'nm' }, w, c); if (dir) w.appendChild(selo(c)); return parent; }

  // ---- filtro
  const grupo = (rot, ts) => { const g = el('optgroup', { label: rot }, $('f-time')); for (const t of ts) el('option', { value: t }, g, t); };
  grupo('No playoff', D.seeds); grupo('Outros times', D.tabela.map((r) => r.time).filter((t) => !P[t]).sort((a, b) => a.localeCompare(b)));
  const slug = (c) => c.normalize('NFD').toLowerCase().replace(/[^a-z0-9]+/g, '-');
  const lerHash = () => { const h = location.hash.slice(1); st.time = Object.keys(T).find((x) => slug(x) === h) || ''; }; lerHash();
  $('f-time').value = st.time;
  $('f-time').onchange = () => { st.time = $('f-time').value; try { history.replaceState(null, '', st.time ? '#' + slug(st.time) : location.pathname + location.search); } catch (e) {} render(); };
  $('f-reset').onclick = () => { $('f-time').value = ''; $('f-time').onchange(); };
  const setTime = (c) => { const liga = st.time !== c; $('f-time').value = liga ? c : ''; $('f-time').onchange(); if (liga) window.scrollTo({ top: 0, behavior: 'smooth' }); };
  const meu = (j) => !st.time || j.mandante === st.time || j.visitante === st.time;

  $('base-sum').textContent = `Atualizado em ${M.gerado.replace(/ (\d\d):(\d\d)$/, ' às $1h$2')}`;
  $('base-txt').textContent = `Base: ${M.nota}, temporada 2026. Fontes: ${M.fonte}.`;
  $('m-mercado').textContent = M.n_linhas ? `Mercado: nos ${M.n_linhas} jogos com linha de aposta publicada, a margem esperada é 50% do modelo e 50% da linha.` : 'Mercado: nenhum jogo em aberto tem linha de aposta registrada nesta atualização; todos usam só o modelo.';

  // ---- abas
  let aba = 'po'; try { if (localStorage.getItem('cfb-aba') === 'proj') aba = 'proj'; } catch (e) {}
  function setAba(a) { aba = a; try { localStorage.setItem('cfb-aba', a); } catch (e) {}
    for (const k of ['proj', 'po']) { $('v-' + k).hidden = k !== a; $('tab-' + k).setAttribute('aria-selected', String(k === a)); } render(); }
  for (const k of ['proj', 'po']) $('tab-' + k).addEventListener('click', () => setAba(k));

  // ---- cartões
  function cartoes(box) {
    box.replaceChildren();
    const card = (cls, lbl, tm, big, small) => { const c = el('div', { class: 'card ' + cls }, box); el('div', { class: 'lbl' }, c, lbl); const b = el('div', { class: 'big' }, c, big); if (tm) { b.textContent = ''; nome(b, tm); } if (small) el('div', { class: 'small' }, c, small); };
    if (!st.time) {
      const o = D.playoff.slice().sort((a, b) => b.po_c - a.po_c).filter((r) => r.po_c > 0);
      if (M.campeao) return card('gold', 'Campeão nacional de 2026', M.campeao, '', rec(M.campeao));
      card('gold', 'Favorito ao título', o[0].time, '', `${pct(o[0].po_c)} de chance · ${rec(o[0].time)}`);
      if (o[1]) card('', 'Segundo favorito', o[1].time, '', `${pct(o[1].po_c)} de chance · ${rec(o[1].time)}`);
      return;
    }
    const r = T[st.time], p = P[st.time];
    card('', 'Campanha em 2026', null, rec(st.time), `${r.conf}${r.conf === 'Independentes' ? '' : ' · ' + r.conf_rec + ' na conferência'}`);
    if (!p) return card('', 'Playoff', null, 'Fora', POS[st.time] ? `${POS[st.time]}º no ranking final do comitê` : 'Não se classificou');
    if (p.fora) return card('', 'Playoff', null, 'Eliminado', `Seed ${p.seed}`);
    card('', 'Chance de semifinal', null, pct(p.po_s), `Seed ${p.seed}`); card('', 'Chance de final', null, pct(p.po_f)); card('gold', 'Chance de título', null, pct(p.po_c));
  }

  // ---- resultados, ranking e conferências
  function linhaJogo(box, j) {
    const g = j.pm > j.pv, row = el('div', { class: 'bw' }, box);
    nome(el('div', { class: g ? '' : 'p' }, row), j.mandante); const c = el('div', { class: 'c' }, row, `${j.pm} x ${j.pv}`); el('small', {}, c, j.nome); if (j.obs) el('small', {}, c, j.obs); if (j.provisorio) el('small', {}, c, 'provisório');
    nome(el('div', { class: 'r' + (g ? ' p' : '') }, row), j.visitante, true);
  }
  let todosB = false;
  function resultados() {
    const box = $('bowls'); box.replaceChildren();
    const L = [...D.chave, ...D.bowls].filter((j) => j.pm != null && meu(j)).sort((a, b) => b.inicio.localeCompare(a.inicio));
    $('p-bowls').hidden = !L.length; let dia = '';
    for (const j of (todosB || st.time ? L : L.slice(0, 8))) { const q = quando(j.inicio, false); if (q !== dia) { dia = q; el('div', { class: 'jg-dia' }, box, q); } linhaJogo(box, j); }
    if (!st.time && L.length > 8) el('button', { type: 'button', class: 'btn' }, box, todosB ? 'Mostrar só os últimos' : `Mostrar todos (${L.length})`).onclick = () => { todosB = !todosB; resultados(); };
  }
  function ranking() {
    const box = $('rank'); box.replaceChildren(); const L = D.ranking.filter((r) => !st.time || r.time === st.time); $('p-rank').hidden = !L.length;
    for (const r of L) { const l = el('div', { class: 'rl' + (st.time === r.time ? ' sel' : '') }, box); el('b', {}, l, POS[r.time]); nome(el('span', {}, l), r.time);
      const s = el('small', {}, l, r.rec); if (P[r.time]) { s.textContent = r.rec + ' · '; el('i', {}, s, `seed ${P[r.time].seed}`); } l.onclick = () => setTime(r.time); }
  }
  const abertas = new Set();
  function confs() {
    const box = $('confs'); box.replaceChildren();
    for (const cf of [...new Set(D.tabela.map((r) => r.conf))]) {
      const rows = D.tabela.filter((r) => r.conf === cf); if (st.time && T[st.time].conf !== cf) continue;
      const d = el('details', { class: 'conf' }, box); d.open = !!st.time || abertas.has(cf); const s = el('summary', {}, d, cf); el('small', {}, s, `${rows.length} times`);
      d.addEventListener('toggle', () => { if (!st.time) abertas[d.open ? 'add' : 'delete'](cf); });
      const tb = el('table', { class: 'cfb-tbl' }, d), hr = el('tr', {}, el('thead', {}, tb)), ind = cf === 'Independentes';
      ['Time', 'V-D', ...(ind ? [] : ['Conf.'])].forEach((h, i) => el('th', { class: i ? '' : 'l' }, hr, h)); const bd = el('tbody', {}, tb);
      for (const r of rows.filter((x) => !st.time || x.time === st.time)) { const tr = el('tr', {}, bd), td = nome(el('td', { class: 'club' }, tr), r.time);
        if (POS[r.time]) el('span', { class: 'rk', title: 'Posição no ranking final do comitê' }, td.firstChild, POS[r.time] + 'º');
        el('td', { class: 'strong' }, tr, rec(r.time)); if (!ind) el('td', { class: 'muted' }, tr, r.conf_rec); tr.onclick = () => setTime(r.time); }
    }
  }
  function impactos() {
    const L = D.impactos.filter((g) => !st.time || g.times.some((x) => x[0] === st.time)), box = $('imp'); box.replaceChildren(); $('p-imp').hidden = !L.length;
    for (const g of L) { const c = el('div', { class: 'imp' }, box), ih = el('div', { class: 'ih' }, c); el('span', {}, ih, g.nome); el('span', { class: 'q' }, ih, quando(g.inicio));
      const tb = el('table', {}, c), hr = el('tr', {}, el('thead', {}, tb)); el('th', {}, hr, 'Chance de título'); el('th', {}, hr, `se ${g.mandante} vence`); el('th', {}, hr, `se ${g.visitante} vence`);
      const bd = el('tbody', {}, tb);
      for (const [t, h, a] of g.times) { if (st.time && t !== st.time) continue; const tr = el('tr', {}, bd); nome(el('td', {}, tr), t); el('td', { class: h > a ? 'up' : '' }, tr, pct(h)); el('td', { class: a > h ? 'up' : '' }, tr, pct(a)); } }
  }
  const CORES = ['#1f6feb', '#d1242f', '#1a7f37', '#b07800', '#8250df', '#d0489b', '#0a8a9a', '#6e7781'];
  function evolucao() {
    const H = D.historico; $('p-evol').hidden = H.length < 2 || (st.time && !P[st.time]); if ($('p-evol').hidden) return;
    const u = H[H.length - 1].chances, ts = st.time ? [st.time] : D.seeds.slice().sort((a, b) => u[b] - u[a]).filter((t) => u[t] > 0).slice(0, 8);
    const mx = Math.max(20, Math.ceil(Math.max(...H.flatMap((h) => ts.map((t) => h.chances[t]))) / 20) * 20);
    const box = $('evol'); box.replaceChildren(); const W = Math.max(300, Math.min(900, box.clientWidth || 340)), Hh = W < 500 ? 210 : 250, ml = 36, mr = 12, mt = 10, mb = 26;
    const svg = el('svg', { viewBox: `0 0 ${W} ${Hh}`, role: 'img', 'aria-label': 'Evolução da chance de título' }, box);
    const x = (i) => ml + (W - ml - mr) * i / (H.length - 1), y = (v) => mt + (Hh - mt - mb) * (1 - v / mx);
    for (let v = 0; v <= mx; v += 20) { el('line', { x1: ml, x2: W - mr, y1: y(v), y2: y(v), stroke: 'currentColor', 'stroke-opacity': .12 }, svg); el('text', { x: ml - 6, y: y(v) + 4, 'text-anchor': 'end', 'font-size': 11, fill: 'currentColor', 'fill-opacity': .7 }, svg, v + '%'); }
    H.forEach((h, i) => el('text', { x: x(i), y: Hh - 8, 'text-anchor': i === 0 ? 'start' : i === H.length - 1 ? 'end' : 'middle', 'font-size': 11, fill: 'currentColor', 'fill-opacity': .7 }, svg, h.rotulo));
    const leg = $('evol-leg'); leg.replaceChildren();
    ts.forEach((t, k) => { const cor = st.time ? 'var(--accent)' : CORES[k % 8], pts = H.map((h, i) => [x(i), y(h.chances[t])]);
      el('path', { d: 'M' + pts.map((p) => p.join(',')).join('L'), fill: 'none', stroke: cor, 'stroke-width': 2.4, 'stroke-linejoin': 'round' }, svg); el('circle', { cx: pts[pts.length - 1][0], cy: pts[pts.length - 1][1], r: 3.2, fill: cor }, svg);
      const sp = el('span', {}, leg); el('i', { style: `background:${cor}` }, sp); el('span', {}, sp, `${t} ${pct(u[t])}`); sp.onclick = () => setTime(t); });
  }

  // ---- simulador da chave
  const erf = (x) => { const t = 1 / (1 + 0.3275911 * Math.abs(x)), y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x); return x >= 0 ? y : -y; };
  const Phi = (z) => 0.5 * (1 + erf(z / Math.SQRT2)), KEY = 'cfb-po:2026';
  let pk = {}; try { pk = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) {}
  const salva = () => { try { if (Object.keys(pk).length) localStorage.setItem(KEY, JSON.stringify(pk)); else localStorage.removeItem(KEY); } catch (e) {} };
  const feito = (id) => J[id].pm != null, fixo = feito;                 // resultado real fica travado: só se simula o que falta (pedido de 01/01/2027)
  const real = (id) => (J[id].pm > J[id].pv ? J[id].mandante : J[id].visitante);
  function chance(id, a, b) {                     // chance de `a` vencer `b` no jogo id
    const j = J[id], igual = j.mandante === a && j.visitante === b, inv = j.mandante === b && j.visitante === a;
    if (!feito(id) && (igual || inv) && j.p_mandante != null) return (igual ? j.p_mandante : j.p_visitante) / 100;
    return Phi((P[a].forca - P[b].forca + (id.startsWith('r1') ? M.hfa : 0)) / M.sd);
  }
  const ORDEM = Object.keys(D.arvore);
  // percorre a chave na ordem das rodadas; palpite de quem não chegou ao jogo é descartado. modo: null, 'proj' ou 'sorteio'
  function resolve(modo) {
    const R = {};
    for (const id of ORDEM) {
      const [a, b] = D.arvore[id].map((x) => (typeof x === 'number' ? D.seeds[x - 1] : R[x].v)); let v = null;
      if (a && b) {
        if (fixo(id)) v = real(id);
        else {
          const s = pk[id + '#'] || {}; for (const t of Object.keys(s)) if (t !== a && t !== b) { delete pk[id + '#']; break; }
          v = pk[id] === a || pk[id] === b ? pk[id] : null;
          if (!v && modo) { const p = chance(id, a, b); v = modo === 'proj' ? (p >= .5 ? a : b) : (Math.random() < p ? a : b); pk[id] = v; }
          if (!v) delete pk[id];
        }
      } else if (!fixo(id)) { delete pk[id]; delete pk[id + '#']; }
      R[id] = { a, b, v };
    }
    return R;
  }
  delete pk._livre; const zera = () => { pk = {}; };
  $('po-clear').onclick = () => { zera(); salva(); chave(); };
  $('po-fill-empty').onclick = () => { resolve('proj'); salva(); chave(); };
  $('po-sorteia').onclick = () => { zera(); resolve('sorteio'); salva(); chave(); };
  const feitosAbertos = new Set();
  function chave() {
    const R = resolve(null);
    function lado(card, id, t, dir) {
      const v = R[id].v, trava = fixo(id) || !R[id].a || !R[id].b, b = el('button', { type: 'button', class: 'lado' + (dir ? ' r' : '') + (t && v === t ? ' ven' : '') }, card);
      if (!trava) b.setAttribute('aria-pressed', String(v === t)); else b.disabled = true;
      if (!t) { el('span', { class: 'vaz' }, b, 'A definir'); return; }
      const s = el('span', { class: 'sd' }, null, sd(t) + 'º'), n = nome(el('span'), t, dir); b.append(...(dir ? [n, s] : [s, n]));
      b.onclick = () => { if (pk[id] === t) delete pk[id]; else pk[id] = t; delete pk[id + '#']; resolve(null); salva(); chave(); };
    }
    function jogo(col, id) {
      const j = J[id], { a, b } = R[id], c = el('div', { class: 'ser' + (st.time && (a === st.time || b === st.time) ? ' sel' : '') }, col);
      const tg = el('div', { class: 'tag' }, c); el('span', {}, tg, j.nome === '1ª rodada' ? 'No campus do ' + sd(a) + 'º' : j.nome); el('span', {}, tg, quando(j.inicio));
      lado(c, id, a, false);
      // placar real na ordem em que os times aparecem
      el('div', { class: 'p' }, c, a && b ? (fixo(id) ? (j.mandante === a ? `${j.pm} x ${j.pv}` : `${j.pv} x ${j.pm}`) : Math.round(chance(id, a, b) * 100) + '%') : '');
      lado(c, id, b, true);
      if (a && b && !fixo(id)) {
        const r = el('div', { class: 'scores' }, c), s = pk[id + '#'] || {};
        [a, b].forEach((t, k) => { if (k) el('span', {}, r, '×'); const i = el('input', { type: 'number', min: '0', max: '200', inputmode: 'numeric', 'aria-label': `Pontos de ${t} (${j.nome === '1ª rodada' ? '1ª rodada' : j.nome})` }, r); if (s[t] != null) i.value = s[t];
          i.onchange = () => { const antes = pk[id], n = { ...(pk[id + '#'] || {}) }; if (i.value === '') delete n[t]; else n[t] = Math.min(200, Math.max(0, Math.round(+i.value)));
            if (Object.keys(n).length) pk[id + '#'] = n; else delete pk[id + '#'];
            if (n[a] != null && n[b] != null) { if (n[a] !== n[b]) pk[id] = n[a] > n[b] ? a : b; else delete pk[id]; }   // empate não existe: fica sem vencedor
            resolve(null); salva();
            if (pk[id] === antes && (n[a] == null || n[b] == null)) return;      // falta o outro placar: não redesenha, para o campo tocado não perder o foco
            setTimeout(() => { const f = document.activeElement, l = f && f.closest('#v-po') ? f.getAttribute('aria-label') : null; chave(); if (l) { const q = [...document.querySelectorAll('#v-po input')].find((x) => x.getAttribute('aria-label') === l); if (q) q.focus(); } }, 0); }; });
      } else if (j.obs && fixo(id)) el('div', { class: 'legs' }, c, j.obs);
    }
    for (const [box, qs, sf] of [['br-a', [['1ª rodada', ['r1a', 'r1b']], ['Quartas de final', ['qfa', 'qfb']]], 'sfa'], ['br-b', [['1ª rodada', ['r1d', 'r1c']], ['Quartas de final', ['qfd', 'qfc']]], 'sfb']]) {
      const e = $(box); e.replaceChildren();
      const rods = [...qs, ['Semifinal', [sf]]], monta = (alvo, filtro) => { for (const [tit, ids] of rods) { const L = ids.filter(filtro); if (!L.length) continue; const col = el('div', { class: 'bcol' }, alvo); el('h3', {}, col, tit); L.forEach((i) => jogo(col, i)); } };
      monta(e, (i) => !feito(i));
      const n = rods.flatMap((x) => x[1]).filter(feito).length;
      if (n) { const d = el('details', { class: 'conf feitos' }, e); d.open = feitosAbertos.has(box) || n === rods.flatMap((x) => x[1]).length; const su = el('summary', {}, d, 'Já disputados'); el('small', {}, su, `${n} ${n === 1 ? 'jogo' : 'jogos'}`);
        d.addEventListener('toggle', () => feitosAbertos[d.open ? 'add' : 'delete'](box)); monta(d, feito); }
    }
    const f = $('br-f'); f.replaceChildren(); jogo(el('div', { class: 'bcol' }, f), 'fin');
    const cc = el('div', { class: 'campeao' }, f); el('div', { class: 'lbl' }, cc, feito('fin') ? 'Campeão nacional' : 'Campeão nesta chave');
    if (R.fin.v) nome(el('div', { class: 'big' }, cc), R.fin.v); else el('div', { class: 'small' }, cc, 'A definir');
    const tb = $('tb-po'); tb.replaceChildren();
    for (const r of D.playoff.slice().sort((a, b) => b.po_c - a.po_c || b.po_f - a.po_f || a.fora - b.fora || a.seed - b.seed)) { if (st.time && P[st.time] && r.time !== st.time) continue;
      const tr = el('tr', { class: r.fora ? 'fora' : '' }, tb); nome(el('td', { class: 'club' }, tr), r.time);
      if (r.fora && !r.po_s) el('td', { colspan: 3 }, tr, 'eliminado'); else ['po_s', 'po_f', 'po_c'].forEach((k) => el('td', { class: k === 'po_c' ? 'strong' : '' }, tr, pct(r[k]))); tr.onclick = () => setTime(r.time); }
  }
  function render() { if (aba === 'proj') { cartoes($('cards')); resultados(); impactos(); evolucao(); ranking(); confs(); } else { cartoes($('po-cards')); chave(); } }
  window.cfbRender = render; setAba(aba);
})();
</script>
<script>window.APP_TABS = {"chave": "cfb-app-aba", "proximos": true, "tabs": [{"id": "tabela", "rotulo": "Tabela", "aba": "proj", "paineis": ["#p-rank", "#p-confs"]}, {"id": "jogos", "rotulo": "Jogos", "aba": "proj", "paineis": ["#p-proximos", "#p-bowls", "#p-imp"]}, {"id": "chances", "rotulo": "Chances", "aba": "proj", "paineis": ["#cards", "#p-evol"]}, {"id": "simulador", "rotulo": "Simulador", "aba": "po"}]};</script>
<script src="../comum/app.js"></script>
<script>/* o gráfico mede a largura quando a aba Chances aparece */
document.querySelectorAll('.app-tabs button').forEach(function (b) { b.addEventListener('click', function () { window.cfbRender(); }); });</script>
<script>window.PALPITES = {"simulador": "cfb", "chaves": ["cfb-po:2026"], "ancora": "#sim-share"};</script>
<script src="../comum/palpites.js"></script>
<script src="../comum/liga.js"></script>
</html>
'''

if __name__ == "__main__":
    main()
