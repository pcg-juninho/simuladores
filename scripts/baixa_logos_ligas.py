#!/usr/bin/env python3
"""Baixa os logos da NFL e da Champions (ESPN) para logos/ na raiz do site (página inicial)."""
import io
import os
import urllib.request

from PIL import Image

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from imagem import salva_png as grava_png  # noqa: E402  (PNG leve, 14/12/2026)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(RAIZ, "logos")
LOGOS = {
    "nfl.png": ["https://a.espncdn.com/i/teamlogos/leagues/500/nfl.png"],
    "champions.png": ["https://a.espncdn.com/i/leaguelogos/soccer/500/2.png"],
}


def main():
    os.makedirs(DEST, exist_ok=True)
    for arq, urls in LOGOS.items():
        if os.path.exists(os.path.join(DEST, arq)):
            continue
        for u in urls:
            try:
                req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    im = Image.open(io.BytesIO(r.read())).convert("RGBA")
                im.thumbnail((160, 160))
                grava_png(im, os.path.join(DEST, arq))
                print(f"+ {arq}: {u}")
                break
            except Exception as e:  # noqa: BLE001
                print(f"  {arq}: falhou {u} ({e})")


if __name__ == "__main__":
    main()
