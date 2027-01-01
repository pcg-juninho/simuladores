#!/usr/bin/env python3
"""Ficha e histórico dos pilotos da F2 para a aba Pilotos (f2/pilotos.json, 01/01/2027).

Wikipedia em inglês: prova a prova de 2026, posições finais na F2 e na F3 (2022 a 2026) e nome completo.
Wikidata: data e cidade de nascimento. O casamento é pelo nome completo. Não muda f2/dados.json.
"""
import json
import os
import re
import sys
import urllib.parse
from html import unescape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atualiza_f2 import DADOS, RAIZ, matriz, norma  # noqa: E402
from baixa_logos_estudos import baixa  # noqa: E402

API = "https://en.wikipedia.org/w/api.php?format=json&formatversion=2&"
q = lambda url, **k: json.loads(baixa(url + urllib.parse.urlencode(k)))


def pagina(t):
    try: return q(API, action="parse", page=t, prop="text", redirects=1)["parse"]["text"]
    except Exception as e:  # noqa: BLE001
        print(f"  {t}: {e}"); return ""


def main():
    d = json.load(open(DADOS, encoding="utf-8")); nomes = {}
    for p in d["pilotos"]: nomes[norma(f"{p['nome']} {p['sob']}")] = p["id"]
    for p in d["anterior"]["pilotos"]:
        nomes.setdefault(norma(p["nome"]), norma(p["nome"].split(" ", 1)[1]).replace(" ", "-"))
    out = {i: dict(hist=[]) for i in nomes.values()}; links = {}
    for ano in range(2022, 2027):
        for cat, t in (("F2", f"{ano} Formula 2 Championship"), ("F3", f"{ano} FIA Formula 3 Championship")):
            h = pagina(t); L = matriz(h); print(f"{t}: {len(L)} pilotos, {max([len(x[1]) for x in L] or [0])} provas")
            for pos, (nome, cel, pts) in enumerate(L, 1):
                i = nomes.get(norma(nome))
                if not i: continue
                v = sum(bool(re.match(r"1(\D|$)", c)) for c in cel); pod = sum(bool(re.match(r"[123](\D|$)", c)) for c in cel)
                out[i]["hist"].append(dict(cat=cat, ano=ano, pos=pos, pts=pts if pts % 1 else int(pts), v=v, pod=pod, larg=sum(bool(c) and not c.startswith(("DNS", "WD")) for c in cel)))
                if cat == "F2" and ano == 2026: out[i]["r26"] = cel
            for href, txt in re.findall(r'<a href="/wiki/([^"#:]+)"[^>]*>([^<]+)</a>', h):
                i = nomes.get(norma(unescape(txt)))
                if i: links[i] = urllib.parse.unquote(href).replace("_", " ")
    h = pagina("2027 Formula 2 Championship")
    for href, txt in re.findall(r'<a href="/wiki/([^"#:]+)"[^>]*>([^<]+)</a>', h):
        i = nomes.get(norma(unescape(txt)))
        if i: links[i] = urllib.parse.unquote(href).replace("_", " ")
    print("Sem página:", sorted(set(out) - set(links)))
    wd = {}
    tit = sorted(set(links.values()))
    for k in range(0, len(tit), 40):
        r = q(API, action="query", prop="pageprops", ppprop="wikibase_item", titles="|".join(tit[k:k + 40]), redirects=1)["query"]
        vai = {x["from"]: x["to"] for x in r.get("normalized", []) + r.get("redirects", [])}
        it = {p["title"]: (p.get("pageprops") or {}).get("wikibase_item") for p in r["pages"]}
        for t in tit[k:k + 40]:
            u = vai.get(t, t); u = vai.get(u, u); wd[t] = it.get(u)
    ids = sorted({x for x in wd.values() if x}); ent = {}
    W = "https://www.wikidata.org/w/api.php?format=json&"
    for k in range(0, len(ids), 40): ent.update(q(W, action="wbgetentities", ids="|".join(ids[k:k + 40]), props="claims")["entities"])
    val = lambda e, p: next((c["mainsnak"]["datavalue"]["value"] for c in (e.get("claims") or {}).get(p, []) if "datavalue" in c["mainsnak"]), None)
    cid = sorted({val(e, p)["id"] for e in ent.values() for p in ("P19", "P27") if val(e, p)}); rot = {}
    for k in range(0, len(cid), 40):
        for i, e in q(W, action="wbgetentities", ids="|".join(cid[k:k + 40]), props="labels", languages="pt-br|pt|en")["entities"].items():
            lb = e.get("labels") or {}; rot[i] = next((lb[x]["value"] for x in ("pt-br", "pt", "en") if x in lb), "")
    for i, t in links.items():
        e = ent.get(wd.get(t)) or {}; n, c, pa = val(e, "P569"), val(e, "P19"), val(e, "P27")
        if n and n.get("precision") == 11: out[i]["nasc"] = n["time"][1:11]
        if c: out[i]["cidade"] = rot.get(c["id"], "")
        try:
            x = q(API, action="parse", page=t, prop="wikitext", section=0, redirects=1)["parse"]["wikitext"]
            g = lambda campo: (re.search(r"\|\s*" + campo + r"[ \t]*=[ \t]*([^\n]+)", x) or [None, ""])[1]
            m = re.search(r"\{\{\s*birth[ _]date[^|}]*((?:\|[^|}]*)+)\}\}", x, re.I)
            if m and "nasc" not in out[i]:
                z = [v for v in m[1].split("|") if v.strip().isdigit()]
                if len(z) >= 3: out[i]["nasc"] = f"{int(z[0]):04d}-{int(z[1]):02d}-{int(z[2]):02d}"
            limpa = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>.*|\{\{[^}]*\}\}|'''?", "", re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", s))).strip(" ,|")
            bn = limpa(g("birth_name")) or next((limpa(s) for s in re.findall(r"^\s*'''(.+?)'''", x, re.M)), "")
            if bn and len(bn.split()) >= 2: out[i]["completo"] = bn
            if not out[i].get("cidade"): out[i]["cidade"] = limpa(g("birth_place")).split(",")[0]
        except Exception as z:  # noqa: BLE001
            print(f"  {t}: {z}")
        print(f"{i}: {out[i].get('completo')} | {out[i].get('nasc')} | {out[i].get('cidade')} | {rot.get(pa['id']) if pa else '-'} | " + ", ".join(f"{h['cat']} {h['ano']} {h['pos']}º {h['pts']}" for h in out[i]["hist"]))
    for x in out.values(): x["hist"].sort(key=lambda h: (-h["ano"], h["cat"]))
    json.dump(dict(sorted(out.items())), open(os.path.join(RAIZ, "f2", "pilotos.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
