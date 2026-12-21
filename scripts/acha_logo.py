#!/usr/bin/env python3
"""Escolhe o escudo de um clube para os estudos e o resumão, pela competição do jogo (21/12/2026).

Há clubes diferentes com o mesmo nome (Liverpool da Inglaterra e do Uruguai, Guarani de Campinas e
Guaraní do Paraguai...). Por isso o escudo nunca é escolhido só pelo nome: passe sempre a competição
do jogo (ou o país do clube).

    python3 scripts/acha_logo.py "Liverpool" --competicao "Premier League"
        -> estudos/logos/clubes/liverpool-inglaterra.png
    python3 scripts/acha_logo.py "Guarani" --competicao "Série B"
        -> estudos/logos/clubes/guarani-brasil.png
    python3 scripts/acha_logo.py "Guarani" --pais paraguai
        -> estudos/logos/clubes/guarani-paraguai.png

Imprime o caminho relativo à raiz do repositório (o formato do campo "logo" dos JSON dos estudos).
Saída 0: achou. Saída 1: não achou (use o selo com a sigla). Saída 2: nome ambíguo, faltou competição
ou país; as opções saem no stderr. Nunca escolha uma delas no chute.

Também pode ser importado: from acha_logo import acha; acha("Liverpool", competicao="Premier League").
"""
import argparse
import json
import os
import sys
import unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGOS = os.path.join(RAIZ, "estudos", "logos")
INDICE = os.path.join(LOGOS, "indice.json")
CHAMPIONS = os.path.join(RAIZ, "champions", "escudos", "escudos.json")


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(s.replace("-", " ").replace(".", " ").split())


# Nomes de competição como aparecem nos estudos -> nome no índice
COMPETICOES = {
    "brasileirao": "Brasileirão", "campeonato brasileiro": "Brasileirão", "brasileirao serie a": "Brasileirão",
    "serie b": "Série B", "brasileirao serie b": "Série B", "serie c": "Série C", "brasileirao serie c": "Série C",
    "copa do brasil": "Copa do Brasil", "paulistao": "Paulistão", "campeonato paulista": "Paulistão",
    "libertadores": "Libertadores", "copa libertadores": "Libertadores", "conmebol libertadores": "Libertadores",
    "sul americana": "Sul-Americana", "sudamericana": "Sul-Americana", "copa sul americana": "Sul-Americana",
    "premier league": "Premier League", "campeonato ingles": "Premier League", "championship": "Championship",
    "laliga": "LaLiga", "la liga": "LaLiga", "campeonato espanhol": "LaLiga", "laliga 2": "LaLiga 2",
    "copa do rei": "Copa do Rei", "copa del rey": "Copa do Rei", "supercopa da espanha": "Supercopa da Espanha",
    "serie a": "Serie A", "campeonato italiano": "Serie A", "bundesliga": "Bundesliga",
    "campeonato alemao": "Bundesliga", "ligue 1": "Ligue 1", "campeonato frances": "Ligue 1",
    "champions": "Champions League", "champions league": "Champions League", "liga dos campeoes": "Champions League",
    "uefa champions league": "Champions League", "mundial de clubes": "Mundial de Clubes",
    "copa do mundo de clubes": "Mundial de Clubes", "liga portugal": "Liga Portugal",
    "campeonato portugues": "Liga Portugal", "liga mx": "Liga MX", "mls": "MLS", "eredivisie": "Eredivisie",
    "campeonato argentino": "Campeonato Argentino", "campeonato uruguaio": "Campeonato Uruguaio",
    "campeonato paraguaio": "Campeonato Paraguaio", "campeonato chileno": "Campeonato Chileno",
    "campeonato colombiano": "Campeonato Colombiano", "campeonato equatoriano": "Campeonato Equatoriano",
    "campeonato peruano": "Campeonato Peruano", "campeonato boliviano": "Campeonato Boliviano",
    "campeonato venezuelano": "Campeonato Venezuelano",
}

# País de cada competição nacional (para separar clubes de mesmo nome)
PAIS_DA_COMPETICAO = {
    "Brasileirão": "brasil", "Série B": "brasil", "Série C": "brasil", "Copa do Brasil": "brasil",
    "Paulistão": "brasil", "Premier League": "inglaterra", "Championship": "inglaterra", "LaLiga": "espanha",
    "LaLiga 2": "espanha", "Copa do Rei": "espanha", "Supercopa da Espanha": "espanha", "Serie A": "italia",
    "Bundesliga": "alemanha", "Ligue 1": "franca", "Liga Portugal": "portugal", "Liga MX": "mexico",
    "MLS": "estados-unidos", "Eredivisie": "holanda", "Campeonato Argentino": "argentina",
    "Campeonato Uruguaio": "uruguai", "Campeonato Paraguaio": "paraguai", "Campeonato Chileno": "chile",
    "Campeonato Colombiano": "colombia", "Campeonato Equatoriano": "equador", "Campeonato Peruano": "peru",
    "Campeonato Boliviano": "bolivia", "Campeonato Venezuelano": "venezuela",
}

# Competições nacionais que não têm lista própria no índice: só o país
PAIS_SEM_LISTA = {"fa cup": "inglaterra", "copa da inglaterra": "inglaterra", "carabao cup": "inglaterra",
                  "copa da liga inglesa": "inglaterra", "efl cup": "inglaterra", "community shield": "inglaterra",
                  "coppa italia": "italia", "copa da italia": "italia", "supercopa da italia": "italia",
                  "dfb pokal": "alemanha", "copa da alemanha": "alemanha", "coupe de france": "franca",
                  "copa da franca": "franca", "supercopa do brasil": "brasil", "supercopa rei": "brasil",
                  "carioca": "brasil", "campeonato carioca": "brasil", "mineiro": "brasil",
                  "campeonato mineiro": "brasil", "gauchao": "brasil", "campeonato gaucho": "brasil",
                  "copa do nordeste": "brasil", "taca de portugal": "portugal", "copa argentina": "argentina"}

# País escrito de outras formas -> como está no índice
PAISES = {"inglaterra": "inglaterra", "england": "inglaterra", "uruguai": "uruguai", "uruguay": "uruguai",
          "brasil": "brasil", "brazil": "brasil", "paraguai": "paraguai", "paraguay": "paraguai",
          "espanha": "espanha", "spain": "espanha", "italia": "italia", "italy": "italia",
          "alemanha": "alemanha", "germany": "alemanha", "franca": "franca", "france": "franca",
          "argentina": "argentina", "chile": "chile", "colombia": "colombia", "equador": "equador",
          "ecuador": "equador", "peru": "peru", "bolivia": "bolivia", "venezuela": "venezuela",
          "mexico": "mexico", "portugal": "portugal", "holanda": "holanda", "netherlands": "holanda",
          "estados unidos": "estados-unidos", "eua": "estados-unidos", "usa": "estados-unidos"}


def _competicao(texto, ind):
    if not texto:
        return None
    if "série a" in texto.lower():          # "Série A" com acento é o Brasileirão; "Serie A" é a italiana
        return "Brasileirão"
    n = norm(texto)
    if n in COMPETICOES:
        return COMPETICOES[n]
    for c in ind.get("por_competicao", {}):
        if norm(c) == n:
            return c
    return None


def _busca(nome, tabela, apelidos):
    """Nome exato, apelido exato ou parte do nome (só se houver um único)."""
    n = norm(nome)
    for k, v in tabela.items():
        if norm(k) == n:
            return [v]
    for ap, real in apelidos.items():
        if norm(ap) == n and real in tabela:
            return [tabela[real]]
    parciais = {v for k, v in tabela.items() if n and (n in norm(k) or norm(k) in n)}
    return sorted(parciais)


def acha(nome, competicao=None, pais=None, ind=None):
    """Devolve (caminho relativo à raiz ou None, lista de opções quando ambíguo)."""
    if ind is None:
        ind = json.load(open(INDICE, encoding="utf-8"))
    comp = _competicao(competicao, ind)
    if pais:
        pais = PAISES.get(norm(pais), norm(pais).replace(" ", "-"))
    else:
        pais = PAIS_DA_COMPETICAO.get(comp) or PAIS_SEM_LISTA.get(norm(competicao))
    n = norm(nome)

    def caminho(rel):
        return "estudos/logos/" + rel

    # 1) a própria competição do jogo
    if comp == "Champions League" and os.path.exists(CHAMPIONS):
        esc = json.load(open(CHAMPIONS, encoding="utf-8"))
        achados = _busca(nome, esc, {})
        if len(achados) == 1:
            return "champions/" + achados[0], []
    if comp in ind.get("por_competicao", {}):
        tabela = ind["por_competicao"][comp]
        achados = _busca(nome, tabela, ind.get("apelidos_por_competicao", {}).get(comp, {}))
        if len(achados) == 1:
            return caminho(achados[0]), []
        if len(achados) > 1:   # parte do nome bate com vários times desta competição (ex.: "Atlético")
            return None, [f"{k} ({comp}): {caminho(v)}" for k, v in sorted(tabela.items()) if v in achados]

    # 2) clubes de mesmo nome: decide pelo país
    homs = ind.get("homonimos", {})
    real = next((k for k in homs if norm(k) == n), None)
    if real is None:
        ap = next((v for k, v in ind.get("apelidos", {}).items() if norm(k) == n), None)
        real = ap if ap in homs else None
    if real is not None:
        opcoes = homs[real]
        if pais:
            certos = [o for o in opcoes if o.get("pais") == pais]
            if len(certos) == 1:
                return caminho(certos[0]["logo"]), []
        if comp:
            certos = [o for o in opcoes if comp in o.get("competicoes", [])]
            if len(certos) == 1:
                return caminho(certos[0]["logo"]), []
        return None, [f'{o["nome"]} ({o.get("pais") or "país?"}; {", ".join(o.get("competicoes", []))}): '
                      f'{caminho(o["logo"])}' for o in opcoes]

    # 3) todos os times da ESPN com esse nome ou apelido (em qualquer competição), filtrados pelo país
    reg = ind.get("times_espn", {})
    nomes = {r["nome"] for r in reg.values() if norm(r["nome"]) == n}
    if not nomes:
        for apel in ind.get("apelidos_por_competicao", {}).values():
            nomes |= {real for ap, real in apel.items() if norm(ap) == n}
    cands = [r for r in reg.values() if r["nome"] in nomes and r.get("logo")]
    if pais and cands:
        cands = [r for r in cands if r.get("pais") == pais] or (
            [] if comp in PAIS_DA_COMPETICAO or norm(competicao) in PAIS_SEM_LISTA else cands)
    if comp and len(cands) > 1:
        cands = [r for r in cands if comp in r.get("competicoes", [])] or cands
    logos = sorted({r["logo"] for r in cands})
    if len(logos) == 1:
        return caminho(logos[0]), []
    if len(logos) > 1:
        return None, [f'{r["nome"]} ({r.get("pais") or "país?"}; {", ".join(r.get("competicoes", []))}): '
                      f'{caminho(r["logo"])}' for r in cands]
    if nomes:
        return None, []

    # 4) nome único entre os escudos antigos (de antes de 21/12/2026)
    achados = _busca(nome, ind.get("clubes", {}), ind.get("apelidos", {}))
    if len(achados) == 1:
        return caminho(achados[0]), []
    if len(achados) > 1:
        return None, [caminho(a) for a in achados]
    return None, []


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("nome")
    p.add_argument("--competicao", "-c")
    p.add_argument("--pais", "-p")
    a = p.parse_args()
    rel, opcoes = acha(a.nome, a.competicao, a.pais)
    if rel:
        print(rel)
        return 0
    if opcoes:
        print(f'"{a.nome}" é ambíguo; passe a competição do jogo ou o país. Opções:', file=sys.stderr)
        for o in opcoes:
            print("  " + o, file=sys.stderr)
        return 2
    print(f'Sem escudo para "{a.nome}"; use o selo com a sigla.', file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
