#!/usr/bin/env python3
"""Classificação (treino) e posições volta a volta da F2, dos PDFs de cronometragem da FIA (01/01/2027).

Para cada prova já disputada que ainda não tem arquivo:
- "history chart": a ordem dos carros em cada volta -> f2/voltas/<ano>-<etapa>-<s|c|c2>.json  {voltas, pos: {piloto: [posição]}, pit: {piloto: [[volta, segundos]]}}
- "pit stop summary": as paradas;
- classificação: posição, tempo, diferença e voltas -> f2/quali.json  {ano: {etapa: [[nome da sessão, [[piloto, tempo, diferença, voltas]]]]}}
As posições são as da pista ao fim de cada volta (sem o grid, que a FIA não publica junto). Um pedido a cada 5 segundos: a
FIA limita quem pede demais. Se ela pedir calma, grava o que já tem e continua na próxima execução.

    python3 scripts/atualiza_f2_voltas.py [--2026]      sem opção: só as etapas de 2027 dos últimos 10 dias
"""
import json
import os
import re
import sys
import time
import urllib.error
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atualiza_f2 as F  # noqa: E402

DEST = os.path.join(F.RAIZ, "f2", "voltas"); QUALI = os.path.join(F.RAIZ, "f2", "quali.json"); PAUSA = 5
# etapa da F2 em 2026 -> (número da etapa no calendário da F1, códigos de país)
R26 = {1: (1, "aus"), 2: (4, "usa"), 3: (5, "can"), 4: (6, "mon"), 5: (7, "esp"), 6: (8, "aut"), 7: (9, "gbr"), 8: (10, "bel"), 9: (11, "hun"), 10: (13, "ita"),
       11: (14, "esp"), 12: (15, "aze"), 13: (22, "qat"), 14: (23, "uae")}
TROCA26 = {"bilinski": (12, 8), "montoya": (12, 11)}      # número de quem trocou de equipe, até a etapa


class Calma(Exception): pass


def pdf(nome):
    """Texto do PDF, None se não existe. Espera e tenta de novo quando a FIA pede calma."""
    for t in range(3):
        time.sleep(PAUSA)
        try: return F.pdf(nome, None) if not nome.startswith("http") else F.pdf_url(nome)
        except urllib.error.HTTPError as e:
            if e.code not in (403, 429, 503): raise
            ra = str(e.headers.get("Retry-After") or ""); n = max(int(ra) if ra.isdigit() else 0, 90 * (t + 1))
            print(f"  {e.code} em {nome}; esperando {n}s"); time.sleep(min(600, n))
    raise Calma(nome)


def seg(t):
    s = 0.0
    for p in t.split(":"): s = s * 60 + float(p)
    return s


def le_voltas(txt):
    """{volta do líder: [(número, diferença ou None, tempo da volta)]} na ordem em que passaram na linha. Cada bloco "LAP n" é uma coluna."""
    V, cols = {}, []
    for ln in txt.replace("\f", "\n").split("\n"):
        tit = [(m.start(), int(m[1])) for m in re.finditer(r"LAP\s+(\d+)\s+GAP", ln)]
        if tit:
            cols = tit
            for _, n in tit: V.setdefault(n, [])
            continue
        if not cols or "©" in ln or "Page" in ln: cols = [] if "©" in ln else cols; continue
        for k, (x, n) in enumerate(cols):
            fim = cols[k + 1][0] - 1 if k + 1 < len(cols) else len(ln)
            m = re.match(r"\s*(\d{1,2})\s+(?:(\S+)\s+)?((?:\d+:)?\d+:\d\d\.\d{3})\s*$", ln[max(0, x - 1):fim])
            if m: V[n].append((int(m[1]), float(m[2]) if re.fullmatch(r"\d+\.\d{3}", m[2] or "") else None, seg(m[3])))
    return {n: v for n, v in V.items() if v}


def ordem(V):
    """Posição de corrida ao fim de cada volta do líder: quem deu mais voltas, depois quem levou menos tempo. O gráfico da FIA
    mostra o retardatário no lugar em que passou na linha, no meio dos líderes. Devolve (pos, colunas de cada volta do carro, erros)."""
    N = max(V); ult = {c: n for n in V for c, *_ in V[n]}; vt, tt, col, pos, err = {}, {}, {}, {}, 0
    for n in range(1, N + 1):
        for c, _, t in V[n]: vt[c] = vt.get(c, 0) + 1; tt[c] = tt.get(c, 0) + t; col.setdefault(c, []).append(n)
        lid = V[n][0][0]
        # a soma dos tempos tem de dar a diferença impressa, que vale mais; se todos erram igual, o tempo do líder é que está torto
        dif = sorted(tt[c] - tt[lid] - g for c, g, _ in V[n] if g is not None); m = dif[len(dif) // 2] if dif else 0
        if abs(m) > .02: err += 1; tt[lid] += m
        for c, g, _ in V[n]:
            if g is not None and abs(tt[c] - tt[lid] - g) > .02: err += 1; tt[c] = tt[lid] + g
        for p, c in enumerate(sorted((c for c in vt if ult[c] >= n), key=lambda c: (-vt[c], tt[c])), 1): pos.setdefault(c, []).append(p)
    return pos, col, err


def le_paradas(txt, P):
    out = {}
    for ln in txt.split("\n"):
        m = re.match(r"\s*(\d{1,2})\s+\S.*?\s(\d{1,3})\s+\d\d:\d\d:\d\d\s+(\d+)\s+([\d:.]+)\s+[\d:.]+\s*$", ln); i = acha = m and F.acha(ln, P)
        if acha:
            out.setdefault(i, []).append([int(m[2]), round(seg(m[4]), 1)])
    return out


def le_quali(txt, P):
    L = []
    for ln in txt.split("\n"):
        m = re.match(r"\s*(?:(\d{1,2})\s+)?(\d{1,2})\s+[A-Z][\w.'-]*\.?\s", ln)
        if not m: continue
        i = F.acha(ln, P); t = re.search(r"\b(\d:\d\d\.\d{3})\b\s+(\d+)", ln)
        if not i or any(x[0] == i for x in L): continue
        g = re.search(r"\d:\d\d\.\d{3}\s+\d+\s+\d{3}\.\d{3}\s+(\d+\.\d{3})\s+\d+\.\d{3}", ln)
        L.append([i, t[1] if t else "", ("+" + g[1]) if g and len(L) else "", int(t[2]) if t else 0])
    return L


def monta(ano, r, k, base, nums, P):
    """Lê e grava uma prova. nums: {número: piloto}."""
    arq = os.path.join(DEST, f"{ano}-{r}-{k}.json")
    if os.path.exists(arq): return True
    t = pdf(base + "historychart_v01")
    if not t: print(f"  {k}: sem gráfico de voltas em {base}"); return False
    V = le_voltas(t); N = max(V) if V else 0
    if sorted(V) != list(range(1, N + 1)) or N < 5: print(f"  {k}: voltas incompletas {sorted(V)[:5]}..{N}"); return False
    fora = sorted({c for v in V.values() for c, *_ in v if c not in nums})
    if fora: print(f"  {k}: números sem piloto {fora}"); return False
    pos, col, err = ordem(V)
    if any(len(p) != col[c][-1] for c, p in pos.items()): print(f"  {k}: carro que só entrou depois da volta 1")      # o gráfico começa na 1ª passagem dele
    pos = {c: [None] * (col[c][-1] - len(p)) + p for c, p in pos.items()}
    if err > 3: print(f"  {k}: {err} diferenças não batem com a soma dos tempos"); return False
    pt = pdf(base + "pitstopsummary_v01"); pit = le_paradas(pt, P) if pt else {}
    num = {i: c for c, i in nums.items()}
    pit = {i: [[col[num[i]][v - 1], t] for v, t in L if v <= len(col[num[i]])] for i, L in pit.items() if num.get(i) in col}      # volta do carro -> volta do líder
    os.makedirs(DEST, exist_ok=True)
    json.dump(dict(voltas=N, pos={nums[c]: p for c, p in pos.items()}, pit=pit), open(arq, "w"), separators=(",", ":"))
    print(f"  {k}: {N} voltas, {len(pos)} pilotos, {err} diferenças; última volta: {' '.join(nums[c] for c in sorted((c for c in pos if len(pos[c]) == N), key=lambda c: pos[c][-1])[:6])}")
    return True


def quali(ano, r, n, c, P, Q, extra=()):
    if str(r) in Q.setdefault(str(ano), {}): return
    out = []
    for nome, cand in [("Classificação", [f"{ano}_{n:02d}_{c}_f2_q0_timing_qualifyingsessionprovisionalclassification_v01"])] + list(extra):
        for u in cand:
            t = pdf(u); L = le_quali(t, P) if t else []
            if len(L) >= 8: out.append([nome, L]); print(f"  {nome}: {len(L)} pilotos, 1º {L[0][:2]}"); break
        if out and not extra: break
    if out: Q[str(ano)][str(r)] = out
    else: print("  sem classificação")


def grupos(B):
    """Mônaco: a classificação é em dois grupos, com arquivos próprios."""
    return [(f"Grupo {g.upper()}", [f"{B}q{g}_timing_group{g}-qualifyingsessionprovisionalclassification_v01{x}" for x in ("", "_0")]) for g in "ab"]


def main():
    d = json.load(open(F.DADOS, encoding="utf-8")); Q = json.load(open(QUALI, encoding="utf-8")) if os.path.exists(QUALI) else {}
    try:
        if "--2026" in sys.argv:
            A = d["anterior"]["pilotos"]; FI = json.load(open(os.path.join(F.RAIZ, "f2", "pilotos.json"), encoding="utf-8")); P = {p["id"]: F.norma(p["sob"]) for p in A}
            DOC = "https://www.fia.com/system/files/decision-document/2026_"
            for r, (n, c) in R26.items():
                print(f"Etapa {r} ({n:02d}_{c})"); B = f"2026_{n:02d}_{c}_f2_"
                def nums(col):
                    return {(TROCA26[p["id"]][1] if p["id"] in TROCA26 and r <= TROCA26[p["id"]][0] else int(p["num"])): p["id"] for p in A if FI[p["id"]]["r26"][col]}
                x = 2 * (r - 1) + (r > 12)
                monta(2026, r, "s", B + "r1_timing_sprintrace", nums(x), P)
                if r == 12:
                    monta(2026, r, "c", B + "r2_timing_featurerace1", nums(23), P); monta(2026, r, "c2", B + "r3_timing_featurerace2", nums(24), P)
                    quali(2026, r, n, c, P, Q, [(f"Classificação {g}", [f"{DOC}baku_event_-_f2_qualifying_{g}_-_provisional_classification.pdf"]) for g in (1, 2)])
                elif r == 4:
                    monta(2026, r, "c", B + "r2_timing_featurerace", nums(x + 1), P)
                    quali(2026, r, n, c, P, Q, grupos(B))
                else:
                    monta(2026, r, "c", B + "r2_timing_featurerace", nums(x + 1), P); quali(2026, r, n, c, P, Q)
        hoje = datetime.now(F.BRT).date()
        for e in d["etapas"]:
            if not F.na_janela(e, hoje) or not e.get("res"): continue
            n = F.rodada_f1(d["ano"], date.fromisoformat(e["c"])); P = {p["id"]: F.norma(p["sob"]) for p in d["pilotos"]}; cs = F.COD.get(e["pais"], [e["pais"]])
            if not n: continue
            print(f"Etapa {e['r']}: {e['nome']}")
            for c in cs:
                B = f"{d['ano']}_{n:02d}_{c}_f2_"; achou = False
                for k, s in (("s", "r1_timing_sprintrace"), ("c", "r2_timing_featurerace")):
                    if k not in e["res"] or os.path.exists(os.path.join(DEST, f"{d['ano']}-{e['r']}-{k}.json")): continue
                    t = pdf(B + s + "provisionalclassification_v01")          # número de cada piloto nesta prova
                    if not t: continue
                    nums = {}
                    for ln in t.split("\n"):
                        m = re.match(r"\s*(?:\d{1,2}\s+)?(\d{1,2})\s+[A-Z]", ln); i = m and F.acha(ln, P)
                        if i and i not in nums.values(): nums[int(m[1])] = i
                    achou = True; monta(d["ano"], e["r"], k, B + s, nums, P)
                if achou or str(e["r"]) not in Q.get(str(d["ano"]), {}): quali(d["ano"], e["r"], n, c, P, Q, grupos(B) if e["pais"] == "mc" else ())
                if str(e["r"]) in Q.get(str(d["ano"]), {}): break
    except Calma as x: print("A FIA pediu calma; continuo na próxima vez:", x)
    Q = {a: v for a, v in Q.items() if v}
    if Q: json.dump(Q, open(QUALI, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
