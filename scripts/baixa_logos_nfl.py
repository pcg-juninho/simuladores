#!/usr/bin/env python3
"""Baixa os logos dos times da NFL para nfl/escudos/ (fonte: lista pública de times da ESPN).

Só baixa os times que ainda não têm logo; reduz para 160 px. Grava nfl/escudos/escudos.json
com {time: "escudos/arquivo"}; a página lê esse arquivo e, para quem não tiver logo,
continua usando o selo de sigla.

    python3 scripts/baixa_logos_nfl.py
"""
import io
import json
import os
import re
import urllib.request
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from imagem import salva_png as grava_png  # noqa: E402  (PNG leve, 14/12/2026)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "nfl")
DADOS = os.path.join(PASTA, "dados.json")
ESC = os.path.join(PASTA, "escudos")
MAPA = os.path.join(ESC, "escudos.json")
TIMES = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams"
LADO = 160
# times que mudaram de logo e a ESPN ainda não trocou: {time: (cor do logo, cor do contorno)}.
# Rams (25/12/2026): desde 16/04/2026 o "LA" é todo amarelo (Sol); a ESPN segue mandando o azul. O contorno azul
# (Royal) é nosso, para o amarelo aparecer também no fundo branco.
PINTA = {"Los Angeles Rams": ("#FFD100", "#003594")}


def pinta(im, cor, contorno):
    """Troca a cor de um logo de uma cor só, mantendo o desenho, e põe um contorno fino em volta."""
    from PIL import Image, ImageChops, ImageFilter
    a = im.getchannel("A")
    borda = max(3, round(im.width * .022)) | 1
    fora = ImageChops.lighter(a.filter(ImageFilter.GaussianBlur(borda * .75)).point(lambda v: min(255, max(0, (v - 14) * 9))), a)
    out = Image.new("RGBA", im.size, contorno)
    out.putalpha(fora)
    out.paste(Image.new("RGBA", im.size, cor), (0, 0), a)
    out.putalpha(fora)
    return out


def baixa(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
        return r.read()


def main():
    from PIL import Image
    os.makedirs(ESC, exist_ok=True)
    times = set(json.load(open(DADOS, encoding="utf-8"))["times"])
    mapa = json.load(open(MAPA, encoding="utf-8")) if os.path.exists(MAPA) else {}
    mapa = {t: f for t, f in mapa.items() if os.path.exists(os.path.join(PASTA, f))}
    faltam = times - set(mapa)
    if not faltam:
        print("Todos os times já têm logo.")
        return
    lista = json.loads(baixa(TIMES))["sports"][0]["leagues"][0]["teams"]
    urls = {}
    for item in lista:
        t = item["team"]
        logos = [l for l in t.get("logos", []) if l.get("href")]
        claro = [l["href"] for l in logos if "default" in l.get("rel", [])] or [l["href"] for l in logos]
        if t.get("displayName") in times and claro:
            urls[t["displayName"]] = claro[0]
    for t in sorted(faltam):
        u = urls.get(t)
        if not u:
            print(f"- {t}: sem logo na ESPN (continua com o selo)")
            continue
        try:
            im = Image.open(io.BytesIO(baixa(u))).convert("RGBA")
            if t in PINTA:
                im = pinta(im, *PINTA[t])
            im.thumbnail((LADO, LADO))
            arq = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-") + ".png"
            grava_png(im, os.path.join(ESC, arq))
            mapa[t] = "escudos/" + arq
            print(f"+ {t}: {u}")
        except Exception as e:  # noqa: BLE001
            print(f"  {t}: falhou {u} ({e})")
    json.dump(dict(sorted(mapa.items())), open(MAPA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
