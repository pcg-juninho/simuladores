#!/usr/bin/env python3
"""Logos grandes (até 640 px) das equipes e da F1 para a página f1/ (25/12/2026).

Mesma fonte dos logos dos estudos (quadro de cada equipe na Wikipedia), em tamanho maior.
Só baixa o que falta em f1/logos/; se a fonte falhar, usa a cópia de 200 px de estudos/logos.
"""
import io
import os
import shutil
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from baixa_logos_estudos import COMPETICOES_WIKI, DEST as ESTUDOS, F1, RAIZ, baixa, logo_wiki, slug  # noqa: E402
from imagem import salva_png  # noqa: E402

DEST = os.path.join(RAIZ, "f1", "logos")
LADO = 640


def main():
    os.makedirs(DEST, exist_ok=True)
    itens = [(slug(e), t, f"f1/{slug(e)}.png") for e, t in F1.items()]
    itens.append(("formula-1", COMPETICOES_WIKI["Fórmula 1"], "competicoes/formula-1.png"))
    for nome, titulos, reserva in itens:
        destino = os.path.join(DEST, nome + ".png")
        if os.path.exists(destino):
            continue
        for u in logo_wiki(titulos):
            try:
                im = Image.open(io.BytesIO(baixa(u.replace("width=400", "width=960")))).convert("RGBA")
                im.thumbnail((LADO, LADO))
                salva_png(im, destino)
                print(f"+ {nome}: {im.size} {u}")
                break
            except Exception as e:  # noqa: BLE001
                print(f"  {nome}: falhou {u} ({e})")
        else:
            shutil.copy2(os.path.join(ESTUDOS, reserva), destino)
            print(f"~ {nome}: cópia de 200 px")


if __name__ == "__main__":
    main()
