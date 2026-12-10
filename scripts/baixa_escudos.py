#!/usr/bin/env python3
"""Baixa os escudos dos clubes da Champions para champions/escudos/.

Fonte 1: football-data.org (lista de times da Champions, campo "crest").
Fonte 2: ESPN (lista pública de times da Champions, campo "logos").
Só baixa os clubes que ainda não têm escudo. PNGs grandes são reduzidos para 160 px.
Grava champions/escudos/escudos.json com {clube: "escudos/arquivo"}; a página lê esse
arquivo e, para quem não tiver escudo, continua usando o selo de sigla.

    FOOTBALL_DATA_TOKEN=sua_chave python3 scripts/baixa_escudos.py
"""
import io
import json
import os
import re
import sys
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atualiza_champions import DADOS, PASTA, carrega_apelidos, identifica  # noqa: E402

ESC = os.path.join(PASTA, "escudos")
MAPA = os.path.join(ESC, "escudos.json")
FD_TIMES = "https://api.football-data.org/v4/competitions/CL/teams"
ESPN_TIMES = "https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/teams"
LADO = 160


def slug(c):
    s = unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def baixa(url, token=None):
    h = {"User-Agent": "Mozilla/5.0"}
    if token:
        h["X-Auth-Token"] = token
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
        return r.read()


def candidatos(clubes, apelidos, token):
    """{clube: [url, ...]} na ordem de preferência das fontes."""
    urls = {c: [] for c in clubes}
    if token:
        try:
            for t in json.loads(baixa(FD_TIMES, token)).get("teams", []):
                c = identifica(t, clubes, apelidos)
                if c and t.get("crest"):
                    urls[c].append(t["crest"])
        except Exception as e:  # noqa: BLE001
            print("football-data.org indisponível:", e)
    try:
        dados = json.loads(baixa(ESPN_TIMES))
        for item in dados["sports"][0]["leagues"][0]["teams"]:
            t = item["team"]
            c = identifica({"name": t.get("displayName"), "shortName": t.get("shortDisplayName")}, clubes, apelidos)
            logos = [l["href"] for l in t.get("logos", []) if l.get("href")]
            if c and logos:
                urls[c].append(logos[0])
    except Exception as e:  # noqa: BLE001
        print("ESPN indisponível:", e)
    return urls


def salva(c, conteudo, url):
    base = os.path.join(ESC, slug(c))
    if url.lower().split("?")[0].endswith(".svg") or conteudo.lstrip()[:5] in (b"<?xml", b"<svg "):
        open(base + ".svg", "wb").write(conteudo)
        return slug(c) + ".svg"
    from PIL import Image
    im = Image.open(io.BytesIO(conteudo)).convert("RGBA")
    im.thumbnail((LADO, LADO))
    im.save(base + ".png", optimize=True)
    return slug(c) + ".png"


def main():
    os.makedirs(ESC, exist_ok=True)
    d = json.load(open(DADOS, encoding="utf-8"))
    clubes = set(d["classificacao"])
    mapa = json.load(open(MAPA, encoding="utf-8")) if os.path.exists(MAPA) else {}
    mapa = {c: f for c, f in mapa.items() if os.path.exists(os.path.join(PASTA, f))}
    faltam = sorted(c for c in clubes if c not in mapa)
    if not faltam:
        print("Todos os clubes já têm escudo.")
        return
    urls = candidatos(clubes, carrega_apelidos(), os.environ.get("FOOTBALL_DATA_TOKEN", "").strip())
    for c in faltam:
        for u in urls.get(c, []):
            try:
                mapa[c] = "escudos/" + salva(c, baixa(u), u)
                print(f"+ {c}: {u}")
                break
            except Exception as e:  # noqa: BLE001
                print(f"  {c}: falhou {u} ({e})")
        else:
            print(f"- {c}: sem escudo (continua com o selo)")
    json.dump(dict(sorted(mapa.items())), open(MAPA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
