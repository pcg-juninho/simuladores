#!/usr/bin/env python3
"""Logos das equipes da Fórmula 2 para f2/logos/ (TheSportsDB, 01/01/2027). Só baixa o que falta.

Pergunta à API o escudo atual de cada equipe; se ela não responder, usa o endereço anotado em 01/01/2027.
"""
import io
import json
import os
import sys
import time

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from baixa_logos_estudos import RAIZ, baixa  # noqa: E402
from imagem import salva_png  # noqa: E402

DEST = os.path.join(RAIZ, "f2", "logos"); B = "https://r2.thesportsdb.com/images/media/team/badge/"
EQ = {"art": (136208, "dwh5qs1537040128"), "campos": (137169, "6vo4pd1742664766"), "dams": (136206, "zsycg31537040299"), "hitech": (139678, "bb7rqu1588942231"),
      "invicta": (137164, "plmg6e1742931354"), "ln4": (158740, "fnnc951798148975"), "mp": (136209, "whufbo1713350111"), "prema": (136205, "0pcb1h1537040207"),
      "rodin": (147399, "u2jx0z1713349132"), "trident": (137170, "yxwib51565810562"), "var": (144954, "b2eqiv1642626411")}


def main():
    os.makedirs(DEST, exist_ok=True); falta = []
    for eq, (tid, arq) in EQ.items():
        destino = os.path.join(DEST, eq + ".png")
        if os.path.exists(destino): continue
        urls = [B + arq + ".png"]
        try:
            t = (json.loads(baixa(f"https://www.thesportsdb.com/api/v1/json/123/lookupteam.php?id={tid}")).get("teams") or [{}])[0]
            if str(t.get("idTeam")) == str(tid) and t.get("strBadge"): urls.insert(0, t["strBadge"])
        except Exception as e:  # noqa: BLE001
            print(f"  {eq}: API não respondeu ({e})")
        for u in urls:
            try:
                im = Image.open(io.BytesIO(baixa(u))).convert("RGBA"); im = im.crop(im.getchannel("A").getbbox()); im.thumbnail((400, 400))
                salva_png(im, destino); print(f"+ {eq}: {im.size} {u}"); break
            except Exception as e:  # noqa: BLE001
                print(f"  {eq}: falhou {u} ({e})")
        else: falta.append(eq)
        time.sleep(2)
    if falta: sys.exit("Sem logo: " + ", ".join(falta))


if __name__ == "__main__":
    main()
