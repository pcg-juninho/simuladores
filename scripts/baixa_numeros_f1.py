#!/usr/bin/env python3
"""Número oficial de cada piloto (desenho próprio, em branco) e símbolo da Alpine, da imagem da formula1.com (27/12/2026).

Grava f1/numeros/<piloto>-<número>.webp e f1/numeros/indice.json ({"piloto-número": largura/altura}).
A página pinta o desenho com a cor da equipe; quem não estiver no índice continua com a letra da equipe.
Procura a arte da própria temporada e, se ainda não saiu, a de outra em que o piloto usou o mesmo número.
"""
import io
import json
import os
import re
import sys
import unicodedata
import urllib.request

from PIL import Image

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F1 = os.path.join(RAIZ, "f1")
DEST = os.path.join(F1, "numeros")
BASE = "https://media.formula1.com/image/upload/c_fit,h_{h}/q_auto/v1740000001/common/f1/{ano}/{eq}/"
EQUIPES = {"red-bull": ["redbullracing"], "racing-bulls": ["racingbulls"], "aston-martin": ["astonmartin"],
           "haas": ["haasf1team", "haas"], "audi": ["audi", "kicksauber"]}
CODIGOS = {"kimi-antonelli": "andant01"}
# temporadas que não estão no dados.json: (piloto, número) -> [(ano, equipe)]
ANTERIORES = {("lando-norris", "4"): [(2025, "mclaren")], ("yuki-tsunoda", "22"): [(2025, "red-bull")]}


def baixa(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return Image.open(io.BytesIO(r.read())).convert("RGBA")


def apara(im):
    return im.crop(im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())


def limpo(s):
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())


def main():
    os.makedirs(DEST, exist_ok=True)
    d = json.load(open(os.path.join(F1, "dados.json"), encoding="utf-8"))
    usos = {}
    for ano in sorted(d["temporadas"], reverse=True):
        for p in d["temporadas"][ano]["pilotos"]:
            usos.setdefault((p["id"], str(p["num"])), []).append((int(ano), p["eq"]))
    arq = os.path.join(DEST, "indice.json")
    ind = json.load(open(arq)) if os.path.exists(arq) else {}
    for (pid, num), onde in usos.items():
        i = d["pilotos"][pid]
        cod = CODIGOS.get(pid) or limpo(i["nome"])[:3] + limpo(i["sobrenome"])[:3] + "01"
        for ano, eq in onde + ANTERIORES.get((pid, num), []):
            im = None
            for e in EQUIPES.get(eq, [eq]):
                try:
                    im = apara(baixa(BASE.format(h=360, ano=ano, eq=e) + f"{cod}/{ano}{e}{cod}numberwhitefrless.webp"))
                    break
                except Exception as x:  # noqa: BLE001
                    print(f"  {pid} {num}: {ano}/{e}/{cod} ({x})")
            if im:
                im.save(os.path.join(DEST, f"{pid}-{num}.webp"), quality=90, method=6)
                ind[f"{pid}-{num}"] = round(im.width / im.height, 3)
                print(f"+ {pid} {num}: {ano} {im.size}")
                break
    json.dump(ind, open(arq, "w"), indent=0, sort_keys=True)
    ano = max(int(a) for a in d["temporadas"])
    for sufixo, nome in (("", "alpine.png"), ("white", "alpine-claro.png")):
        for a in (ano, ano - 1):
            try:
                im = apara(baixa(BASE.format(h=400, ano=a, eq="alpine") + f"{a}alpinelogo{sufixo}.webp"))
                im.thumbnail((240, 240))
                im.save(os.path.join(F1, "simbolos", nome))
                print(f"+ símbolo {nome}: {a} {im.size}")
                break
            except Exception as x:  # noqa: BLE001
                print(f"  símbolo {nome}: {a} ({x})")
    if not ind:
        sys.exit("nenhum número baixado")


if __name__ == "__main__":
    main()
