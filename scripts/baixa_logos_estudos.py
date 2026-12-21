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
  "apelidos":    {"COR": "Corinthians", "Barça": "Barcelona", ...},
  "por_competicao":          {"Premier League": {"Liverpool": "clubes/liverpool-inglaterra.png", ...}, ...},
  "apelidos_por_competicao": {"Premier League": {"LIV": "Liverpool", ...}, ...},
  "homonimos": {"Liverpool": [{"nome": "Liverpool", "pais": "inglaterra", "logo": "clubes/liverpool-inglaterra.png",
                               "competicoes": ["Premier League", ...]},
                              {"nome": "Liverpool", "pais": "uruguai", "logo": "clubes/liverpool-uruguai.png", ...}]},
  "ids_por_competicao": {"Premier League": {"Liverpool": "364", ...}, ...},
  "donos": {"clubes/liverpool-inglaterra.png": "364", ...},
  "times_espn": {"364": {"nome": "Liverpool", "pais": "inglaterra", "logo": "clubes/liverpool-inglaterra.png",
                         "competicoes": [...]}, ...}
}

Clubes de mesmo nome (21/12/2026): cada time da ESPN é identificado pelo id, não pelo nome. Quando
dois times diferentes têm o mesmo nome (Liverpool da Inglaterra e do Uruguai, Guarani de Campinas e
Guaraní do Paraguai...), cada um ganha o próprio arquivo com o país no nome e o nome sai de "clubes"
e vai para "homonimos". Para escolher o escudo, use scripts/acha_logo.py com a competição do jogo.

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

# País de cada liga nacional (para separar clubes de mesmo nome)
PAIS_DA_LIGA = {"bra": "brasil", "esp": "espanha", "eng": "inglaterra", "ita": "italia", "ger": "alemanha",
                "fra": "franca", "arg": "argentina", "uru": "uruguai", "par": "paraguai", "chi": "chile",
                "col": "colombia", "ecu": "equador", "per": "peru", "bol": "bolivia", "ven": "venezuela",
                "mex": "mexico", "por": "portugal", "ned": "holanda", "usa": "estados-unidos"}

# Ligas nacionais lidas só para saber o país dos times (e ter o escudo de quem joga Libertadores,
# Sul-Americana, Copa do Brasil...). O nome é o da competição no estudo.
LIGAS_PAIS = [
    ("soccer/bra.2", "Série B"), ("soccer/bra.3", "Série C"),
    ("soccer/arg.1", "Campeonato Argentino"), ("soccer/uru.1", "Campeonato Uruguaio"),
    ("soccer/par.1", "Campeonato Paraguaio"), ("soccer/chi.1", "Campeonato Chileno"),
    ("soccer/col.1", "Campeonato Colombiano"), ("soccer/ecu.1", "Campeonato Equatoriano"),
    ("soccer/per.1", "Campeonato Peruano"), ("soccer/bol.1", "Campeonato Boliviano"),
    ("soccer/ven.1", "Campeonato Venezuelano"), ("soccer/mex.1", "Liga MX"),
    ("soccer/eng.2", "Championship"), ("soccer/esp.2", "LaLiga 2"), ("soccer/por.1", "Liga Portugal"),
    ("soccer/ned.1", "Eredivisie"), ("soccer/usa.1", "MLS"),
]


def pais_da_liga(caminho):
    """"soccer/bra.copa_do_brazil" -> "brasil"; ligas internacionais -> None."""
    return PAIS_DA_LIGA.get(caminho.split("/")[-1].split(".")[0])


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


def registra(ind, times, comp, pais):
    """Guarda cada time da ESPN pelo id (nome, país, logos, competições) em ind["times_espn"]."""
    reg = ind["times_espn"]
    tabela = ind["ids_por_competicao"].setdefault(comp, {})
    apel = ind["apelidos_por_competicao"].setdefault(comp, {})
    for item in times:
        t = item.get("team", {})
        tid, nome = str(t.get("id") or ""), t.get("displayName") or t.get("name")
        if not tid or not nome:
            continue
        r = reg.setdefault(tid, {"nome": nome, "competicoes": []})
        r["nome"] = nome
        if pais and not r.get("pais"):
            r["pais"] = pais
        if comp not in r["competicoes"]:
            r["competicoes"] = sorted(set(r["competicoes"]) | {comp})
        logos = [l["href"] for l in t.get("logos", []) if l.get("href")]
        if logos:
            r["urls"] = logos
        r["sigla"] = t.get("abbreviation") or r.get("sigla")
        tabela[nome] = tid
        for ap in {t.get("shortDisplayName"), t.get("abbreviation"), t.get("name"), t.get("location")}:
            if ap and ap != nome:
                apel[ap] = nome


def monta_clubes(ind):
    """Dá um arquivo a cada time (com o país no nome quando há outro time de mesmo nome), baixa o que
    falta ou mudou de dono e refaz "clubes", "por_competicao" e "homonimos"."""
    reg = ind["times_espn"]
    grupos = {}
    for tid, r in reg.items():
        grupos.setdefault(slug(r["nome"]), []).append(tid)
    usados = set()
    for base, ids in sorted(grupos.items()):
        for tid in sorted(ids, key=int):
            r = reg[tid]
            if len(ids) == 1:
                rel = f"clubes/{base}.png"
            else:
                sufixo = r.get("pais") or slug(r.get("sigla") or "") or tid
                rel = f"clubes/{base}-{sufixo}.png"
                if rel in usados:
                    rel = f"clubes/{base}-{sufixo}-{tid}.png"
            usados.add(rel)
            dono = ind.setdefault("donos", {}).get(rel)
            if not existe(rel) or dono != tid:
                if r.get("urls") and tenta(r["urls"], rel):
                    ind["donos"][rel] = tid
                    print(f"+ clubes: {r['nome']} ({r.get('pais') or tid}) -> {rel}")
                elif existe(rel) and dono is None and len(ids) == 1:
                    ind["donos"][rel] = tid   # arquivo antigo do mesmo nome, sem outro time igual
                else:
                    print(f"- {r['nome']} ({tid}): sem escudo")
                    r.pop("logo", None)
                    continue
            r["logo"] = rel

    homonimos = {}
    for base, ids in grupos.items():
        com_logo = [reg[i] for i in ids if reg[i].get("logo")]
        nomes = {reg[i]["nome"] for i in ids}
        if len(ids) > 1:
            lista = [{"nome": r["nome"], "pais": r.get("pais"), "logo": r["logo"],
                      "competicoes": r["competicoes"]} for r in com_logo]
            for n in nomes:
                homonimos[n] = lista
                ind["clubes"].pop(n, None)
        elif com_logo:
            ind["clubes"][com_logo[0]["nome"]] = com_logo[0]["logo"]
    ind["homonimos"] = homonimos

    ind["por_competicao"] = {comp: {nome: reg[tid]["logo"] for nome, tid in tabela.items()
                                    if reg.get(tid, {}).get("logo")}
                             for comp, tabela in ind["ids_por_competicao"].items()}
    # apelido global que é o nome de outro clube (ex.: "Nacional") só confunde
    nomes_reais = {r["nome"] for r in reg.values()}
    for ap in [a for a, n in ind["apelidos"].items() if a in nomes_reais and a != n]:
        ind["apelidos"].pop(ap)

    # escudos que nenhum índice usa mais (ex.: o antigo clubes/liverpool.png do Liverpool do Uruguai)
    em_uso = set(ind["clubes"].values()) | {r["logo"] for r in reg.values() if r.get("logo")}
    pasta = os.path.join(DEST, "clubes")
    for arq in sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []:
        rel = "clubes/" + arq
        if arq.endswith(".png") and rel not in em_uso:
            os.remove(os.path.join(pasta, arq))
            ind.get("donos", {}).pop(rel, None)
            print(f"x clubes: {rel} (sem uso)")


def main():
    os.makedirs(DEST, exist_ok=True)
    ind = json.load(open(INDICE, encoding="utf-8")) if os.path.exists(INDICE) else {}
    for k in ("clubes", "selecoes", "bandeiras", "nba", "f1", "competicoes", "apelidos",
              "por_competicao", "apelidos_por_competicao", "homonimos", "times_espn", "donos", "ids_por_competicao"):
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
        if cat == "clubes":
            registra(ind, times, comp, pais_da_liga(caminho))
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

    for caminho, comp in LIGAS_PAIS:
        try:
            times = json_de(f"{ESPN}/{caminho}/teams?limit=500")["sports"][0]["leagues"][0]["teams"]
        except Exception as e:  # noqa: BLE001
            print(f"{comp}: lista de times indisponível ({e})")
            continue
        registra(ind, times, comp, pais_da_liga(caminho))
    monta_clubes(ind)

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
        if k in ("por_competicao", "apelidos_por_competicao", "ids_por_competicao"):
            ind[k] = {c: dict(sorted(v.items())) for c, v in ind[k].items()}
    json.dump(ind, open(INDICE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print({k: len(v) for k, v in ind.items()})


if __name__ == "__main__":
    main()
