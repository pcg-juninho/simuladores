#!/usr/bin/env python3
"""Biblioteca de logos para os ESTUDOS PRÉ-JOGO em PNG (tarefas agendadas do Claude).

As tarefas agendadas rodam num ambiente sem acesso aos sites de logos, mas conseguem
clonar este repositório. Por isso este script (rodado pelo GitHub Actions) baixa os
logos para estudos/logos/ e grava estudos/logos/indice.json:

{
  "clubes":      {"Corinthians": "clubes/corinthians.png", ...},
  "selecoes":    {"Brazil": "selecoes/brazil.png", ...},   # escudo da federação (ou a bandeira, se não houver)
  "bandeiras":   {"Brazil": "bandeiras/brazil.png", ...},
  "nba":         {"Boston Celtics": "nba/boston-celtics.png", ...},
  "f1":          {"McLaren": "f1/mclaren.png", ...},
  "competicoes": {"Brasileirão": "competicoes/bra-1.png", ...},
  "apelidos":    {"COR": "Corinthians", "Barça": "Barcelona", ...}
}

Fontes: API pública da ESPN (times, bandeiras e logos das ligas) e Wikipedia/Wikimedia
Commons (equipes de F1 e escudos das federações, pelo quadro de cada página).
Só baixa o que ainda falta. PNGs reduzidos para 200 px. Escudos da NFL e da Champions
continuam em nfl/escudos e champions/escudos (os estudos usam essas pastas também).
"""
import io
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

from PIL import Image

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from imagem import salva_png as grava_png  # noqa: E402  (PNG leve, 14/12/2026)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(RAIZ, "estudos", "logos")
INDICE = os.path.join(DEST, "indice.json")
LADO = 200
UA = {"User-Agent": "pcg-juninho-simuladores/1.0 (github.com/pcg-juninho/simuladores)"}
ESPN = "https://site.api.espn.com/apis/site/v2/sports"

# (esporte/liga na ESPN, nome da competição no estudo, categoria dos times)
LIGAS = [
    ("soccer/bra.1", "Brasileirão", "clubes"),
    ("soccer/bra.copa_do_brazil", "Copa do Brasil", "clubes"),
    ("soccer/bra.camp.paulista", "Paulistão", "clubes"),
    ("soccer/conmebol.libertadores", "Libertadores", "clubes"),
    ("soccer/conmebol.sudamericana", "Sul-Americana", "clubes"),
    ("soccer/esp.1", "LaLiga", "clubes"),
    ("soccer/eng.1", "Premier League", "clubes"),
    ("soccer/ita.1", "Serie A", "clubes"),
    ("soccer/ger.1", "Bundesliga", "clubes"),
    ("soccer/fra.1", "Ligue 1", "clubes"),
    ("soccer/esp.copa_del_rey", "Copa do Rei", "clubes"),
    ("soccer/esp.super_cup", "Supercopa da Espanha", "clubes"),
    ("soccer/uefa.champions", "Champions League", "clubes"),
    ("soccer/fifa.cwc", "Mundial de Clubes", "clubes"),
    ("soccer/fifa.world", "Copa do Mundo", "bandeiras"),
    ("soccer/fifa.worldq.conmebol", "Eliminatórias", "bandeiras"),
    ("soccer/fifa.friendly", "Amistoso internacional", "bandeiras"),
    ("soccer/conmebol.america", "Copa América", "bandeiras"),
    ("basketball/nba", "NBA", "nba"),
    ("football/nfl", "NFL", None),          # times da NFL já ficam em nfl/escudos
    ("racing/f1", "Fórmula 1", None),
]

# Equipes de F1: títulos de páginas da Wikipedia (em ordem de tentativa)
F1 = {
    "McLaren": ["McLaren Racing", "McLaren"],
    "Ferrari": ["Scuderia Ferrari"],
    "Red Bull": ["Red Bull Racing"],
    "Mercedes": ["Mercedes-AMG Petronas F1 Team", "Mercedes AMG Petronas F1 Team", "Mercedes-Benz in Formula One"],
    "Aston Martin": ["Aston Martin F1 Team", "Aston Martin Aramco F1 Team", "Aston Martin in Formula One"],
    "Alpine": ["Alpine F1 Team"],
    "Williams": ["Williams Racing"],
    "Racing Bulls": ["Racing Bulls", "Visa Cash App Racing Bulls F1 Team", "RB Formula One Team"],
    "Haas": ["Haas F1 Team"],
    "Audi": ["Audi F1 Team", "Audi in Formula One", "Sauber Motorsport"],
    "Cadillac": ["Cadillac Formula 1 Team", "Cadillac F1 Team", "Cadillac in Formula One"],
}
COMPETICOES_WIKI = {"Fórmula 1": ["Formula One"]}


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def baixa(url):
    """Baixa com calma nos sites da Wikimedia (limite de pedidos) e tenta de novo em 429/503."""
    wiki = "wikipedia.org" in url or "wikimedia.org" in url
    for tentativa in range(5):
        if wiki:
            time.sleep(1.2)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and tentativa < 4:
                espera = int(e.headers.get("Retry-After") or 0) or 15 * (tentativa + 1)
                print(f"  {e.code} em {url[:60]}...; aguardando {espera}s")
                time.sleep(min(espera, 120))
                continue
            raise


def json_de(url):
    return json.loads(baixa(url))


def salva_png(conteudo, rel):
    im = Image.open(io.BytesIO(conteudo)).convert("RGBA")
    im.thumbnail((LADO, LADO))
    caminho = os.path.join(DEST, rel)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    grava_png(im, caminho)
    return rel


def tenta(urls, rel):
    for u in urls:
        try:
            return salva_png(baixa(u), rel)
        except Exception as e:  # noqa: BLE001
            print(f"  falhou {u} ({e})")
    return None


def existe(rel):
    return rel and os.path.exists(os.path.join(DEST, rel))


def logo_wiki(titulos, campos=("logo",)):
    """URLs de logo a partir do campo "logo" (ou "image") do quadro da página na Wikipedia."""
    urls = []
    for t in titulos:
        try:
            q = urllib.parse.urlencode({"action": "parse", "page": t, "prop": "wikitext", "section": 0,
                                        "redirects": 1, "format": "json", "formatversion": 2})
            texto = json_de("https://en.wikipedia.org/w/api.php?" + q)["parse"]["wikitext"]
            for campo in campos:
                m = re.search(r"\|\s*" + campo + r"\s*=\s*(?:\[\[)?(?:File:|Image:)?([^\n|\]]+\.(?:svg|png|jpg|jpeg))",
                              texto, re.I)
                if m:
                    arq = m.group(1).strip().replace(" ", "_")
                    urls.append("https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(arq) + "?width=400")
                    urls.append("https://en.wikipedia.org/wiki/Special:FilePath/" + urllib.parse.quote(arq) + "?width=400")
                    break
        except Exception as e:  # noqa: BLE001
            print(f"  wikipedia {t}: {e}")
        if urls:
            return urls
    return urls


def main():
    os.makedirs(DEST, exist_ok=True)
    ind = json.load(open(INDICE, encoding="utf-8")) if os.path.exists(INDICE) else {}
    for k in ("clubes", "selecoes", "bandeiras", "nba", "f1", "competicoes", "apelidos"):
        ind.setdefault(k, {})
    # versão antiga guardava as bandeiras em "selecoes": elas passam para "bandeiras"
    if ind["selecoes"] and all(f.startswith("selecoes/") for f in ind["selecoes"].values()) and not ind["bandeiras"]:
        for n, f in ind["selecoes"].items():
            novo = "bandeiras/" + f.split("/", 1)[1]
            os.makedirs(os.path.join(DEST, "bandeiras"), exist_ok=True)
            if existe(f):
                os.replace(os.path.join(DEST, f), os.path.join(DEST, novo))
            ind["bandeiras"][n] = novo
        ind["selecoes"] = {}
    for cat in ("clubes", "selecoes", "bandeiras", "nba", "f1", "competicoes"):
        ind[cat] = {n: f for n, f in ind[cat].items() if existe(f)}

    for caminho, comp, cat in LIGAS:
        # logo da competição (vem no "scoreboard" da liga)
        if comp not in ind["competicoes"]:
            urls = []
            try:
                for lg in json_de(f"{ESPN}/{caminho}/scoreboard").get("leagues", []):
                    urls += [l["href"] for l in lg.get("logos", []) if l.get("href")]
            except Exception as e:  # noqa: BLE001
                print(f"{comp}: scoreboard indisponível ({e})")
            urls += logo_wiki(COMPETICOES_WIKI.get(comp, []))
            rel = tenta(urls, f"competicoes/{slug(comp)}.png")
            if rel:
                ind["competicoes"][comp] = rel
                print(f"+ competição {comp}")
        if not cat:
            continue
        try:
            times = json_de(f"{ESPN}/{caminho}/teams?limit=500")["sports"][0]["leagues"][0]["teams"]
        except Exception as e:  # noqa: BLE001
            print(f"{comp}: lista de times indisponível ({e})")
            continue
        for item in times:
            t = item.get("team", {})
            nome = t.get("displayName") or t.get("name")
            if not nome:
                continue
            for ap in {t.get("shortDisplayName"), t.get("abbreviation"), t.get("name"), t.get("location")}:
                if ap and ap != nome and ap not in ind["apelidos"]:
                    ind["apelidos"][ap] = nome
            if nome in ind[cat]:
                continue
            logos = [l["href"] for l in t.get("logos", []) if l.get("href")]
            rel = tenta(logos, f"{cat}/{slug(nome)}.png") if logos else None
            if rel:
                ind[cat][nome] = rel
                print(f"+ {cat}: {nome}")

    for equipe, titulos in F1.items():
        if equipe in ind["f1"]:
            continue
        rel = tenta(logo_wiki(titulos), f"f1/{slug(equipe)}.png")
        if rel:
            ind["f1"][equipe] = rel
            print(f"+ f1: {equipe}")

    for nome in sorted(ind["bandeiras"]):
        if ind["selecoes"].get(nome, "").startswith("selecoes/"):
            continue  # já tem escudo (quem está só com a bandeira é tentado de novo)
        titulos = [f"{nome} men's national football team", f"{nome} national football team",
                   f"{nome} men's national soccer team", f"{nome} national soccer team"]
        rel = tenta(logo_wiki(titulos, ("badge", "logo")), f"selecoes/{slug(nome)}.png")
        if rel:
            ind["selecoes"][nome] = rel
            print(f"+ escudo da seleção: {nome}")
        else:
            ind["selecoes"][nome] = ind["bandeiras"][nome]
            print(f"- {nome}: sem escudo, fica a bandeira")

    # apelidos em português usados nos estudos
    for ap, nome in {"Barça": "Barcelona", "Timão": "Corinthians", "Seleção Brasileira": "Brazil",
                     "Brasil": "Brazil"}.items():
        ind["apelidos"].setdefault(ap, nome)

    for k in ind:
        ind[k] = dict(sorted(ind[k].items()))
    json.dump(ind, open(INDICE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print({k: len(v) for k, v in ind.items()})


if __name__ == "__main__":
    main()
