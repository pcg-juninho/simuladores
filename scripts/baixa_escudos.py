#!/usr/bin/env python3
"""Baixa os escudos dos clubes da Champions para champions/escudos/.

Fonte 1: football-data.org (lista de times da Champions, campo "crest").
Fonte 2: ESPN (lista pública de times da Champions, campo "logos").
Baixa os clubes que ainda não têm escudo e troca os que estão menores que 160 px (14/12/2026): entre as
fontes, fica a imagem de maior resolução. Todos são gravados num quadrado de 160 x 160 px (centralizados,
fundo transparente) e em PNG leve (scripts/imagem.py).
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
from imagem import salva_png as grava_png  # noqa: E402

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


def eh_svg(conteudo, url):
    return url.lower().split("?")[0].endswith(".svg") or conteudo.lstrip()[:5] in (b"<?xml", b"<svg ")


def lado_atual(arq):
    """Maior lado do escudo gravado (SVG conta como grande)."""
    if arq.endswith(".svg"):
        return 10 ** 4
    try:
        from PIL import Image
        return max(Image.open(os.path.join(PASTA, arq)).size)
    except Exception:  # noqa: BLE001
        return 0


def quadrado(im):
    from PIL import Image
    im = im.convert("RGBA")
    caixa = im.getbbox()
    if caixa:
        im = im.crop(caixa)                      # tira margem transparente antes de centralizar
    im.thumbnail((LADO, LADO))
    tela = Image.new("RGBA", (LADO, LADO), (0, 0, 0, 0))
    tela.paste(im, ((LADO - im.width) // 2, (LADO - im.height) // 2), im)
    return tela


def salva(c, conteudo, url):
    base = os.path.join(ESC, slug(c))
    if eh_svg(conteudo, url):
        open(base + ".svg", "wb").write(conteudo)
        return slug(c) + ".svg"
    from PIL import Image
    grava_png(quadrado(Image.open(io.BytesIO(conteudo))), base + ".png")
    return slug(c) + ".png"


def main():
    os.makedirs(ESC, exist_ok=True)
    d = json.load(open(DADOS, encoding="utf-8"))
    clubes = set(d["classificacao"])
    mapa = json.load(open(MAPA, encoding="utf-8")) if os.path.exists(MAPA) else {}
    mapa = {c: f for c, f in mapa.items() if os.path.exists(os.path.join(PASTA, f))}
    faltam = sorted(c for c in clubes if c not in mapa or lado_atual(mapa[c]) < LADO)
    if not faltam:
        print("Todos os clubes já têm escudo de 160 px.")
        return
    urls = candidatos(clubes, carrega_apelidos(), os.environ.get("FOOTBALL_DATA_TOKEN", "").strip())
    from PIL import Image
    for c in faltam:
        melhor = None                            # (lado, conteúdo, url): a maior imagem entre as fontes
        for u in urls.get(c, []):
            try:
                conteudo = baixa(u)
                lado = 10 ** 4 if eh_svg(conteudo, u) else max(Image.open(io.BytesIO(conteudo)).size)
                if melhor is None or lado > melhor[0]:
                    melhor = (lado, conteudo, u)
            except Exception as e:  # noqa: BLE001
                print(f"  {c}: falhou {u} ({e})")
        if melhor is None:
            print(f"- {c}: sem escudo (continua com {'o atual' if c in mapa else 'o selo'})")
        elif c in mapa and melhor[0] <= lado_atual(mapa[c]):
            print(f"= {c}: nenhuma fonte tem escudo maior que o atual")
        else:
            mapa[c] = "escudos/" + salva(c, melhor[1], melhor[2])
            print(f"+ {c}: {melhor[2]} ({melhor[0]} px)")
    json.dump(dict(sorted(mapa.items())), open(MAPA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
