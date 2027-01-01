#!/usr/bin/env python3
"""Atualiza os resultados da Fórmula 2 (f2/dados.json) a partir de duas fontes (01/01/2027).

Fontes: 1) classificação em PDF publicada pela FIA logo depois da prova (ordem, volta mais rápida que vale ponto e, no PDF da
classificação, a pole); 2) a tabela de pilotos da Wikipedia em inglês (posição, pole e volta mais rápida de cada prova).
Regras:
- as duas concordam -> resultado definitivo;
- só uma publicou -> provisório ("prov" no resultado); depois de 6 horas vale como "uma fonte só";
- discordam -> fica o da FIA como provisório. O PDF é a classificação provisória, e punições dadas depois só aparecem na
  Wikipedia (em 2026 foi assim em 3 de 8 provas testadas): passadas 12 horas, vale a Wikipedia, desde que a tabela dela feche
  (posições somadas = total de pontos de todos). Se não fechar em 24 horas, abre alerta. Até 10 dias depois da etapa tudo é
  conferido de novo, então uma punição tardia entra sozinha.
- com todas as provas definitivas, a soma dos pontos de cada piloto é comparada com a da Wikipedia; diferença abre alerta.
Piloto novo no meio do ano entra como reserva, na equipe que aparece no PDF da FIA.

    python3 scripts/atualiza_f2.py                 atualiza f2/dados.json
    python3 scripts/atualiza_f2.py --precisa       diz se há etapa para conferir (GitHub Actions)
    python3 scripts/atualiza_f2.py --teste-2026    confere o leitor com etapas reais de 2026 e não grava nada
Teste sem internet: --amostras PASTA (wiki.json e <nome do PDF>.txt).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
from conferencia import alerta  # noqa: E402

DADOS = os.path.join(RAIZ, "f2", "dados.json"); BRT = timezone(timedelta(hours=-3))
FIA = "https://www.fia.com/sites/default/files/"
WIKI = "https://en.wikipedia.org/w/api.php?action=parse&page={ano}_Formula_2_Championship&prop=text&format=json&formatversion=2"
COD = {"bh": ["brn", "bhr"], "sa": ["ksa", "sau"], "au": ["aus"], "ca": ["can"], "mc": ["mon", "mco"], "gb": ["gbr"], "at": ["aut"], "it": ["ita"], "es": ["esp", "mad"],
       "az": ["aze"], "tr": ["tur"], "mx": ["mex"], "qa": ["qat"], "ae": ["uae", "are"], "be": ["bel"]}
PTS = {"s": [10, 8, 6, 5, 4, 3, 2, 1], "c": [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]}
RED = [19, 14, 12, 10, 8, 6, 4, 3, 2, 1]          # corrida principal encurtada (50% a 75% da distância), como Abu Dhabi 2026
NP = {"s": "Sprint", "c": "Corrida principal"}


def norma(s):
    s = (s or "").replace("ø", "o").replace("Ø", "O").replace("æ", "ae").replace("ł", "l").replace("Ł", "L")
    s = re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()).strip()
    return re.sub(r" jr$", "", s)


def baixa(url, amostra=None):
    """bytes, ou None se a página ainda não existe."""
    if amostra:
        return open(amostra, "rb").read() if os.path.exists(amostra) else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "simuladores-pcg-juninho/1.0 (https://github.com/pcg-juninho/simuladores)"}), timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


# ---------- FIA
def acha(linha, P):
    """Piloto cujo sobrenome aparece na linha (o sobrenome mais comprido, se houver mais de um)."""
    n = f" {norma(linha)} "; c = [i for i, s in P.items() if f" {s} " in n]
    return max(c, key=lambda i: len(P[i])) if c else None


def le_corrida(txt, P):
    """(ordem dos classificados, volta mais rápida que vale ponto, [nomes desconhecidos])."""
    ordem, fora, vmr, esp, nc = [], [], None, False, False
    for ln in txt.split("\n"):
        up = ln.upper()
        if "NOT CLASSIFIED" in up or "DISQUALIFIED" in up: nc = True
        if "ELIGIBLE FOR POINTS" in up:
            esp = True; ln = ln[up.index("ELIGIBLE FOR POINTS") + 19:]
        if esp and vmr is None:
            vmr = acha(ln, P); continue
        m = re.match(r"\s*(\d{1,2})\s+(\d{1,2})\s+([A-Z][^\d]*?)\s{2,}", ln)
        if m and not nc and not esp and int(m[1]) == len(ordem) + 1:
            i = acha(ln, P)
            if i is None:
                fora.append((m[3].strip(" *"), ln.strip())); i = "?" + m[3].strip(" *")
            ordem.append(i)
    return ordem, vmr, fora


def pdf(nome, am):
    if not am: time.sleep(2)                              # a FIA limita quem pede demais
    b = baixa(FIA + nome + ".pdf", am and os.path.join(am, nome + ".txt"))
    if b is None or am: return b and b.decode()
    return texto(b)


def pdf_url(url):
    b = baixa(url)
    return b and texto(b)


def texto(b):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(b); f.flush()
        return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True, check=True).stdout


def fia(ano, rodadas, pais, P, am=None):
    """{"s": {...}, "c": {...}} do que a FIA já publicou. rodadas: números possíveis da etapa no calendário da F1."""
    out = {}
    def busca(sufixos):
        for r in rodadas:
            for c in COD.get(pais, [pais]):
                for sx in sufixos:
                    for v in ("v02", "v01"):
                        nome = f"{ano}_{r:02d}_{c}_f2_{sx}_{v}"; t = pdf(nome, am)
                        if t: print("  FIA:", nome); return t
        return None
    q = None
    for k, s in (("s", "r1_timing_sprintrace"), ("c", "r2_timing_featurerace")):
        t = busca([s + "finalclassification", s + "provisionalclassification"])
        if not t: continue
        o, v, fora = le_corrida(t, P)
        if len(o) < 8:
            print(f"  AVISO: só li {len(o)} posições no PDF da {NP[k]}."); continue
        out[k] = dict(o=o, v=v, fora=fora)
    if "c" in out:
        q = busca(["q0_timing_qualifyingsessionfinalclassification", "q0_timing_qualifyingsessionprovisionalclassification"])
        if q:
            o = le_corrida(q, P)[0]
            if o: out["c"]["p"] = o[0]
    return out


# ---------- Wikipedia
class Tabelas(HTMLParser):
    def __init__(self):
        super().__init__(); self.t = []; self.pilha = []; self.cel = None; self.pula = 0
    def handle_starttag(self, tag, a):
        a = dict(a)
        if self.pula: self.pula += tag in ("style", "script"); return
        if tag in ("style", "script"): self.pula = 1
        elif tag == "table": self.pilha.append([]); self.t.append(self.pilha[-1])
        elif tag == "tr" and self.pilha: self.pilha[-1].append([])
        elif tag in ("td", "th") and self.pilha and self.pilha[-1]: self.cel = [""]; self.pilha[-1][-1].append(self.cel)
        elif tag == "sup" and self.cel: self.cel[0] += "^"
        elif tag == "br" and self.cel: self.cel[0] += " "
    def handle_endtag(self, tag):
        if tag in ("style", "script"): self.pula = max(0, self.pula - 1)
        elif tag == "table" and self.pilha: self.pilha.pop(); self.cel = None
        elif tag in ("td", "th"): self.cel = None
    def handle_data(self, d):
        if not self.pula and self.cel: self.cel[0] += d


def matriz(html):
    """[(nome, [células], pontos)] da tabela de pilotos."""
    p = Tabelas(); p.feed(html); melhor = []
    for t in p.t:
        L = []
        for r in t:
            c = [x[0].replace("\xa0", " ").strip() for x in r]
            k = next((i for i, x in enumerate(c[:3]) if re.search(r"[^\W\d_]{3,}", x)), None)
            if k is None or len(c) - k < 10 or not re.match(r"^[\d.,½]+$", c[-1]): continue
            if not all(re.match(r"^(\d{1,2}|Ret|DNS|DSQ|NC|WD|DNQ|DNP|EX|C|TD|)[†‡*]*\s*(\^.*)?$", x) for x in c[k + 1:-1]): continue
            L.append((c[k], c[k + 1:-1], float(c[-1].replace(",", "").replace("½", ".5"))))
        nomes = sum(" " in x[0] for x in L)                     # a tabela de equipes tem linhas repetidas por carro: fica a com mais nomes de pessoas
        if nomes > len(melhor): melhor = L
    return melhor


def wiki(ano, P, am=None):
    """(provas {coluna: {o, p, v}}, pontos {piloto: total}, número de colunas)."""
    b = baixa(WIKI.format(ano=ano), am and os.path.join(am, "wiki.json"))
    L = matriz(json.loads(b)["parse"]["text"]) if b else []
    if not L: return {}, {}, 0
    n = max(len(c) for _, c, _ in L); prov, pts = {}, {}
    for nome, cel, tot in L:
        i = acha(nome, P) or "?" + nome; pts[i] = tot
        for k, x in enumerate(cel):
            m = re.match(r"^(\d+)", x); sup = x.split("^", 1)[1] if "^" in x else ""
            r = prov.setdefault(k, dict(pos={}, p=None, v=None))
            if m: r["pos"][int(m[1])] = i
            if "P" in sup: r["p"] = i
            if "F" in sup: r["v"] = i
    for r in prov.values():
        o = []
        while len(o) + 1 in r["pos"]: o.append(r["pos"][len(o) + 1])
        r["o"] = o
    return {k: r for k, r in prov.items() if len(r["o"]) >= 8}, pts, n


# ---------- conferência
def iguais(a, b, k):
    n = len(PTS[k])
    if a["o"][:n] != b["o"][:n]: return "ordem"
    if k == "c" and a.get("p") and b.get("p") and a["p"] != b["p"]: return "pole"
    if a.get("v") and b.get("v") and a["v"] != b["v"]:
        if any(x["v"] in x["o"][:10] for x in (a, b)): return "volta mais rápida"
    return ""


def coerente(prov, pts, curtas=()):
    """{piloto: (soma das posições, total da tabela)} onde a própria Wikipedia não fecha; vazio = tabela em dia."""
    tot = {i: 0 for i in pts}
    for c, r in prov.items():
        k = "c" if c % 2 else "s"
        for i, v in zip(r["o"], RED if c in curtas else PTS[k]): tot[i] = tot.get(i, 0) + v
        if k == "c" and r["p"]: tot[r["p"]] += 2
        if r["v"] in r["o"][:10]: tot[r["v"]] += 1
    return {i: (v, pts[i]) for i, v in tot.items() if i in pts and v != pts[i]}


def acha_curtas(prov, pts, ja=()):
    """Corridas principais com pontuação reduzida: as que fazem a soma fechar. None se nem assim fecha."""
    ja = tuple(ja)
    if not coerente(prov, pts, ja): return ja
    return next((ja + (c,) for c in sorted(prov, reverse=True) if c % 2 and c not in ja and not coerente(prov, pts, ja + (c,))), None)


def junta(f, w, k, reg, agora, wok=False):
    """Devolve (resultado para gravar ou None, registro de espera ou None, frase)."""
    if not f and not w: return None, None, ""
    base = f or w; r = dict(o=base["o"], v=(f or {}).get("v") or (w or {}).get("v"))
    if k == "c": r["p"] = (f or {}).get("p") or (w or {}).get("p")
    dif = iguais(f, w, k) if f and w else ""
    if f and w and not dif: return r, None, "conferido na FIA e na Wikipedia"
    tipo = ("dif: " + dif) if dif else "FIA" if f else "Wikipedia"
    if not reg or reg["tipo"] != tipo: reg = dict(tipo=tipo, desde=agora.isoformat(timespec="minutes"))
    horas = (agora - datetime.fromisoformat(reg["desde"])).total_seconds() / 3600
    if dif:
        if wok and horas >= 12:                          # o PDF é o provisório da FIA: punição dada depois só aparece na Wikipedia
            return {x: w.get(x) for x in ("o", "v", "p")}, reg, f"Wikipedia, com a punição dada depois da prova ({dif})"
        r["prov"] = f"as fontes não batem ({dif})"; reg["alerta"] = horas >= 24
    elif horas >= 6: r["uma"] = tipo
    else: r["prov"] = "aguardando a 2ª fonte"
    return r, reg, tipo


def soma(d):
    pts = {p["id"]: 0 for p in d["pilotos"]}
    for e in d["etapas"]:
        for k, r in (e.get("res") or {}).items():
            for i, v in zip(r["o"], RED if r.get("red") else PTS[k]): pts[i] = pts.get(i, 0) + v
            if k == "c" and r.get("p"): pts[r["p"]] += 2
            if r.get("v") in r["o"][:10]: pts[r["v"]] += 1
    return pts


def na_janela(e, hoje):
    return date.fromisoformat(e["s"]) <= hoje <= date.fromisoformat(e["c"]) + timedelta(days=10)


def rodada_f1(ano, dia):
    """Número da etapa no calendário da F1 (os PDFs da FIA usam esse número)."""
    try:
        for c in json.load(open(os.path.join(RAIZ, "f1", "dados.json"), encoding="utf-8"))["temporadas"][str(ano)]["corridas"]:
            if abs((date.fromisoformat(c["corrida"][:10]) - dia).days) <= 1: return c["r"]
    except (OSError, KeyError): pass
    return None


def reserva(d, nome, linha, e):
    """Piloto que não estava na lista: entra como reserva da equipe que aparece na linha do PDF."""
    eq = next((x["id"] for x in d["equipes"] if norma(x["curto"]).split()[0] in norma(linha).split()), None)
    pt = nome.split(); i = next((k for k, x in enumerate(pt) if k and x.isupper()), len(pt) - 1); sob = " ".join(pt[i:]).title()
    num = re.match(r"\s*\d+\s+(\d+)", linha)
    if not eq or not sob: return None
    p = dict(id=norma(sob).replace(" ", "-"), num=num[1] if num else "", nome=" ".join(pt[:i]), sob=sob, sig=norma(sob).replace(" ", "")[:3].upper(), pais="", eq=eq, reserva=True)
    d["pilotos"].append(p); alerta(f"F2: piloto novo na etapa {e['r']} ({e['nome']}): {p['nome']} {sob}, {eq}. Entrou como reserva; confira país e sigla no f2/dados.json.")
    return p["id"]


def teste_2026():
    ant = json.load(open(DADOS, encoding="utf-8"))["anterior"]
    P = {norma(p["nome"].split(" ", 1)[1]).replace(" ", "-"): norma(p["nome"].split(" ", 1)[1]) for p in ant["pilotos"]}
    prov, pts, n = wiki(2026, P); print(f"Wikipedia 2026: {n} colunas, {len(prov)} provas lidas, {len(pts)} pilotos")
    of = {norma(p["nome"].split(" ", 1)[1]).replace(" ", "-"): p["pts"] for p in ant["pilotos"]}
    print("Pontos diferentes da classificação final guardada:", {i: (pts.get(i), v) for i, v in of.items() if pts.get(i) != v} or "nenhum")
    q = {(c if c <= 23 else 25 if c == 24 else c + 1): r for c, r in prov.items()}          # Baku teve duas corridas principais: a 2ª ganha coluna própria
    print("Soma das posições x total da Wikipedia (provas encurtadas dão diferença):", coerente(q, pts) or "fecha para todos"); print("Corridas encurtadas achadas (coluna; 29 = Abu Dhabi):", acha_curtas(q, pts))
    for nome, r, pais, etapa in (("Mônaco", 6, "mc", 4), ("Áustria", 8, "at", 6), ("Grã-Bretanha", 9, "gb", 7), ("Bélgica", 10, "be", 8)):
        print(nome)
        try: f = fia(2026, [r], pais, P)
        except Exception as e:  # noqa: BLE001
            print(f"  FIA FALHOU: {e}"); continue
        for k in "sc":
            w = prov.get(2 * (etapa - 1) + (k == "c"))
            if not f.get(k) or not w: print(f"  {NP[k]}: FIA {'ok' if f.get(k) else 'sem dados'}, Wikipedia {'ok' if w else 'sem dados'}"); continue
            print(f"  {NP[k]}: {iguais(f[k], w, k) or 'IGUAIS'} | FIA {f[k]['o'][:3]} p={f[k].get('p')} v={f[k]['v']} ({len(f[k]['o'])}) fora={[x[0] for x in f[k]['fora']]} | Wiki {w['o'][:3]} p={w['p']} v={w['v']} ({len(w['o'])})")
            if iguais(f[k], w, k) == "ordem":
                print("     FIA :", " ".join(f[k]["o"][:14])); print("     Wiki:", " ".join(w["o"][:14]))


def main():
    ap = argparse.ArgumentParser()
    for x in ("--precisa", "--teste-2026"): ap.add_argument(x, action="store_true")
    ap.add_argument("--amostras"); a = ap.parse_args()
    if a.teste_2026: teste_2026(); return
    agora = datetime.fromisoformat(os.environ["AGORA_TESTE"]) if os.environ.get("AGORA_TESTE") else datetime.now(BRT)
    d = json.load(open(DADOS, encoding="utf-8")); ET = [e for e in d["etapas"] if na_janela(e, agora.date())]
    if a.precisa:
        ev = os.environ.get("GITHUB_EVENT_NAME", ""); ok = bool(ET) or ev == "workflow_dispatch"
        print("roda" if ok else "não roda (nenhuma etapa da F2 nos últimos 10 dias)")
        if os.environ.get("GITHUB_OUTPUT"): open(os.environ["GITHUB_OUTPUT"], "a").write(f"rodar={'true' if ok else 'false'}\n")
        return
    if not ET: print("Nenhuma etapa para conferir."); return
    antes = json.dumps([d["etapas"], d["pilotos"], d.get("espera")], sort_keys=True); esp = d.setdefault("espera", {})
    sobren = lambda: {p["id"]: norma(p["sob"]) for p in d["pilotos"]}
    for e in ET:
        r1 = rodada_f1(d["ano"], date.fromisoformat(e["c"])); rs = [r1, r1 + 1, r1 - 1] if r1 else list(range(1, 26))
        print(f"Etapa {e['r']}: {e['nome']}")
        try:
            f = fia(d["ano"], rs, e["pais"], sobren(), a.amostras)
            fora = [x for v in f.values() for x in v["fora"]]
            if fora:
                for nome, linha in {x[0]: x for x in fora}.values(): reserva(d, nome, linha, e)
                f = fia(d["ano"], rs, e["pais"], sobren(), a.amostras)
        except Exception as x:  # noqa: BLE001
            print(f"  AVISO: FIA indisponível ({x})."); f = {}
        try:
            prov, pts, n = wiki(d["ano"], sobren(), a.amostras)
            if n and n != 2 * len(d["etapas"]): print(f"  AVISO: Wikipedia com {n} colunas, esperava {2 * len(d['etapas'])}; não usei."); prov, pts = {}, {}
        except Exception as x:  # noqa: BLE001
            print(f"  AVISO: Wikipedia indisponível ({x})."); prov, pts = {}, {}
        curtas = acha_curtas(prov, pts, [2 * (x["r"] - 1) + 1 for x in d["etapas"] if ((x.get("res") or {}).get("c") or {}).get("red")]) if prov else None
        for k in "sc":
            w = prov.get(2 * (e["r"] - 1) + (k == "c")); ch = f"{e['r']}:{k}"; fk = f.get(k)
            if fk and any(str(i).startswith("?") for i in fk["o"]): print("  piloto sem equipe reconhecida no PDF da FIA"); fk = None
            if w and any(str(i).startswith("?") for i in w["o"][:len(PTS[k])]): w = None
            res, reg, frase = junta(fk, w, k, esp.get(ch), agora, curtas is not None)
            if not res: continue
            if reg: esp[ch] = reg
            else: esp.pop(ch, None)
            e.setdefault("res", {})[k] = {x: y for x, y in res.items() if y}
            if k == "c" and curtas and 2 * (e["r"] - 1) + 1 in curtas: e["res"][k]["red"] = True
            print(f"  {NP[k]}: {res['o'][0]} venceu; {frase}")
            if reg and reg.get("alerta"): alerta(f"F2: FIA e Wikipedia não batem há mais de um dia na {NP[k]} da etapa {e['r']} ({e['nome']}): {reg['tipo'][5:]}. Está valendo o da FIA, como provisório.")
    feitas = [r for e in d["etapas"] for r in (e.get("res") or {}).values()]
    if pts and feitas and not any(r.get("prov") or r.get("uma") for r in feitas):
        dif = {i: (v, pts[i]) for i, v in soma(d).items() if i in pts and pts[i] != v}
        if dif: alerta("F2: pontos diferentes dos da Wikipedia: " + "; ".join(f"{i} {x[0]} aqui, {x[1]:g} lá" for i, x in dif.items()))
    if json.dumps([d["etapas"], d["pilotos"], d.get("espera")], sort_keys=True) == antes: print("Nada novo."); return
    d["gerado"] = f"{agora:%d/%m/%Y %Hh%M}"
    json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
