#!/usr/bin/env python3
"""Logos das equipes da Fórmula 2 para f2/logos/ (TheSportsDB, 01/01/2027). Só baixa o que falta
e monta em f2/simbolos/ as versões para fundo escuro (logo inteiro e símbolo pequeno).

Pergunta à API o escudo atual de cada equipe; se ela não responder, usa o endereço anotado em 01/01/2027.
"""
import io
import json
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from baixa_logos_estudos import RAIZ, baixa  # noqa: E402
from imagem import salva_png  # noqa: E402

DEST = os.path.join(RAIZ, "f2", "logos"); B = "https://r2.thesportsdb.com/images/media/team/badge/"
EQ = {"art": (136208, "dwh5qs1537040128"), "campos": (137169, "6vo4pd1742664766"), "dams": (136206, "zsycg31537040299"), "hitech": (139678, "bb7rqu1588942231"),
      "invicta": (137164, "plmg6e1742931354"), "ln4": (158740, "fnnc951798148975"), "mp": (136209, "whufbo1713350111"), "prema": (136205, "0pcb1h1537040207"),
      "rodin": (147399, "u2jx0z1713349132"), "trident": (137170, "yxwib51565810562"), "var": (144954, "b2eqiv1642626411")}

# símbolo para listas e cartões de fundo escuro: parte de cima do logo que identifica a equipe (fração da altura)
CORTE = {"hitech": .74, "invicta": .40, "ln4": .72, "rodin": .64, "var": .46, "mp": .88}
ESCUROS = {"art", "dams", "hitech"}                    # letras pretas viram brancas; as cores ficam
AZUL = {"trident"}                                     # azul-escuro some no fundo da página: fica mais claro


def claro(im, eq):
    a = np.asarray(im).astype(float).copy(); rgb = a[..., :3]; mx, mn = rgb.max(2), rgb.min(2)
    if eq in ESCUROS:
        cinza = (mx - mn) < 60; rgb[cinza] = 245
    if eq in AZUL:
        az = (rgb[..., 2] > rgb[..., 0] + 25); rgb[az] = rgb[az] * .45 + np.array([125, 155, 255]) * .55
    if eq == "prema": rgb[:] = [238, 48, 58]                # vermelho-escuro: um tom mais vivo
    a[..., :3] = rgb
    return Image.fromarray(a.clip(0, 255).astype("uint8"), "RGBA")


def simbolos():
    pasta = os.path.join(RAIZ, "f2", "simbolos"); os.makedirs(pasta, exist_ok=True)
    f2 = os.path.join(DEST, "f2-selo.png")
    if os.path.exists(f2):                              # logo da categoria: o F azul-marinho vira branco; e o ícone da aba do navegador
        im = Image.open(f2).convert("RGBA"); a = np.asarray(im).copy(); esc = a[..., 1] < 105; a[esc, :3] = 255
        salva_png(Image.fromarray(a, "RGBA"), os.path.join(pasta, "f2.png"))
        ic = Image.new("RGBA", (512, 512)); ImageDraw.Draw(ic).rounded_rectangle((0, 0, 511, 511), 110, fill="white")
        x = im.resize((440, 440 * im.height // im.width), Image.LANCZOS); ic.paste(x, (36, (512 - x.height) // 2), x)
        salva_png(ic.resize((128, 128), Image.LANCZOS), os.path.join(RAIZ, "logos", "icones", "f2.png"))
    for eq in EQ:
        o = os.path.join(DEST, eq + ".png")
        if not os.path.exists(o): continue
        im = claro(Image.open(o).convert("RGBA"), eq); g = im.copy(); g.thumbnail((320, 160)); salva_png(g, os.path.join(pasta, eq + "-logo.png"))
        if eq in CORTE: im = im.crop((0, 0, im.width, int(im.height * CORTE[eq])))
        im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()); im.thumbnail((160, 100)); salva_png(im, os.path.join(pasta, eq + ".png"))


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
    for nome, arq in (("f2", "logo/44qim91768918129"), ("f2-selo", "badge/6pfj0e1768918080")):   # logo da categoria
        destino = os.path.join(DEST, nome + ".png")
        if os.path.exists(destino): continue
        try:
            im = Image.open(io.BytesIO(baixa(B.replace("team/badge/", "league/") + arq + ".png"))).convert("RGBA")
            im = im.crop(im.getchannel("A").getbbox()); im.thumbnail((640, 640)); salva_png(im, destino); print(f"+ {nome}: {im.size}")
        except Exception as e:  # noqa: BLE001
            print(f"  {nome}: falhou ({e})"); falta.append(nome)
    simbolos()
    if falta: sys.exit("Sem logo: " + ", ".join(falta))


if __name__ == "__main__":
    main()
