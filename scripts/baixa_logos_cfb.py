#!/usr/bin/env python3
"""Baixa os logos das universidades (ESPN, pelo espn_id do dados.json) para cfb/escudos/ e grava escudos.json.
Só baixa o que falta. Enquanto um logo não é baixado, o escudos.json aponta direto para a ESPN.

    python3 scripts/baixa_logos_cfb.py
"""
import io
import json
import os
import re
import sys
import unicodedata
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from imagem import salva_png  # noqa: E402

PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cfb")
MAPA = os.path.join(PASTA, "escudos", "escudos.json")
URL = "https://a.espncdn.com/i/teamlogos/ncaa/500/{id}.png"


def main():
    from PIL import Image
    os.makedirs(os.path.dirname(MAPA), exist_ok=True)
    T = json.load(open(os.path.join(PASTA, "dados.json"), encoding="utf-8"))["times"]
    mapa, novos = {}, 0
    for t, x in sorted(T.items()):
        url = URL.format(id=x["espn_id"])
        arq = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()).strip("-") + ".png"
        cam = os.path.join(PASTA, "escudos", arq); mapa[t] = "escudos/" + arq
        if os.path.exists(cam):
            continue
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
                im = Image.open(io.BytesIO(r.read())).convert("RGBA")
            im.thumbnail((160, 160)); salva_png(im, cam); novos += 1
        except Exception as e:  # noqa: BLE001
            mapa[t] = url; print(f"  {t}: falhou {url} ({e})")
    json.dump(mapa, open(MAPA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Logos novos: {novos}")


if __name__ == "__main__":
    main()
