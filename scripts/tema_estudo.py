"""Visual de cada liga nos estudos em PNG (25/12/2026), igual ao dos simuladores do site (comum/liga.css).

O tema sai sozinho da competição do JSON (campos `tipo` e `competicao`), então os JSONs de antes
continuam funcionando sem campo novo. Para forçar um tema, use o campo opcional `visual`
(uma chave de TEMAS, ex.: "nfl", "laliga", "paulistao", ou "padrao").

    NFL         -> faixa azul, cabeçalho branco, letra preta inclinada (Barlow + Archivo), detalhes em vermelho
    Champions   -> azul-noite com degradê e detalhes em ciano (Manrope)
    NBA         -> faixa azul, barra preta, detalhes em amarelo (Roboto e Roboto Condensed)
    Brasileirão -> azul e amarelo, etiqueta verde (Exo e Poppins)
    Premier     -> roxo com verde-limão e magenta (Poppins e Archivo)
    Jogos de Corinthians e Barcelona seguem a competição do jogo: LaLiga, Copa do Rei, Paulistão, Copa do Brasil,
    Libertadores, Sul-Americana (e Brasileirão/Champions, acima)
    Seleção     -> verde, amarelo e azul da CBF (amistosos); Eliminatórias/Copa América e Copa do Mundo com o
                   visual da competição
    F1          -> preto e vermelho (Exo e Archivo)
    Amistosos de Corinthians e Barcelona (e competição sem tema) -> cores do próprio clube
    padrao      -> o visual de antes (competições sem tema de outros tipos)

As fontes ficam em estudos/fontes (TTF convertidas de comum/fontes). Se faltar alguma, o estudo sai no
visual padrão, com Helvetica.
"""
import os

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA_FONTES = os.path.join(RAIZ, "estudos", "fontes")

FONTES = {
    "ArcR": "archivo-400.ttf", "ArcB": "archivo-700.ttf",
    "BarI8": "barlow-800i.ttf", "BarI9": "barlow-900i.ttf",
    "RobR": "roboto-400.ttf", "RobB": "roboto-700.ttf", "RocB": "robotoc-700.ttf",
    "ManR": "manrope-400.ttf", "ManS": "manrope-600.ttf", "ManB": "manrope-800.ttf",
    "PopR": "poppins-400.ttf", "PopS": "poppins-600.ttf", "Exo9": "exo-900.ttf",
}
# fonte usada quando um caractere não existe na fonte da liga (ex.: a seta →)
SUBSTITUTA = {"ArcR": "Helvetica", "RobR": "Helvetica", "ManR": "Helvetica", "PopR": "Helvetica"}

PADRAO = {
    "nome": "padrao", "escuro_pagina": False,
    "F": "Helvetica", "FB": "Helvetica-Bold", "FT": "Helvetica-Bold", "FN": "Helvetica-Bold",
    "pagina": None, "degrade": None,
    "texto": "#111827", "texto2": "#4B5563", "cartao": "#F3F4F6", "vazio": "#E5E7EB", "neutro": "#9CA3AF",
    "empate": "#9CA3AF",  # faixa do empate na barra de chances (texto branco por cima)
    "cab_fundo": "#111827", "cab_topo": None, "cab_topo_alt": 0, "cab_comp": "#F2B705", "cab_nome": "#FFFFFF",
    "cab_sep": "#F2B705", "cab_sub": "#E5E7EB", "cab_degrade": None,
    "selo_fundo": "#F2B705", "selo_txt": "#111827", "selo_borda": None,
    "faixa1": None, "faixa2": None,   # None = cores do JSON (cor e cor_destaque)
    "tit_barra": None, "tit_inclinado": False,
    "ver_fundo": "#111827", "ver_tit": "#F2B705", "ver_txt": "#FFFFFF", "ver_borda": None,
    "selo_comp": None,  # etiqueta inclinada atrás do logo da competição (Brasileirão)
}

TEMAS = {
    "nfl": {
        "F": "ArcR", "FB": "ArcB", "FT": "BarI9", "FN": "BarI9",
        "pagina": "#F3F4F6", "texto": "#0B0D12", "texto2": "#5C6370", "cartao": "#FFFFFF", "vazio": "#E1E4E9",
        "neutro": "#C3C7CF",
        "cab_fundo": "#FFFFFF", "cab_topo": "#0B45C9", "cab_topo_alt": 40, "cab_comp": "#FFFFFF",
        "cab_nome": "#0B0D12", "cab_sep": "#D50A0A", "cab_sub": "#5C6370",
        "selo_fundo": "#0B45C9", "selo_txt": "#FFFFFF",
        "faixa1": "#D50A0A", "faixa2": "#0B45C9", "tit_barra": "#D50A0A",
        "ver_fundo": "#0B0D12", "ver_tit": "#FFFFFF", "ver_txt": "#FFFFFF",
    },
    "champions": {
        "escuro_pagina": True,
        "F": "ManR", "FB": "ManB", "FT": "ManB", "FN": "ManB",
        "pagina": "#070A3A", "degrade": ("#2A37C8", "#141B7A"),
        "texto": "#FFFFFF", "texto2": "#AAB1E0", "cartao": "#10155A", "vazio": "#2A3180", "neutro": "#39419A", "empate": "#4A53B0",
        "cab_fundo": "#1A22A6", "cab_degrade": ("#1D46F0", "#1A22A6", "#10155A"), "cab_topo": "#03051F",
        "cab_topo_alt": 40, "cab_comp": "#45E0EF", "cab_nome": "#FFFFFF", "cab_sep": "#45E0EF", "cab_sub": "#C9CEF0",
        "selo_fundo": "#45E0EF", "selo_txt": "#04113A",
        "faixa1": "#45E0EF", "faixa2": "#070A3A", "tit_barra": "#45E0EF",
        "ver_fundo": "#03051F", "ver_tit": "#45E0EF", "ver_txt": "#FFFFFF", "ver_borda": "#45E0EF",
    },
    "nba": {
        "F": "RobR", "FB": "RobB", "FT": "RocB", "FN": "RocB",
        "pagina": "#F4F4F5", "texto": "#0A0A0B", "texto2": "#62656C", "cartao": "#FFFFFF", "vazio": "#E2E3E6",
        "neutro": "#C3C7CF",
        "cab_fundo": "#000000", "cab_topo": "#1555C0", "cab_topo_alt": 40, "cab_comp": "#FFFFFF",
        "cab_nome": "#FFFFFF", "cab_sep": "#FFC72C", "cab_sub": "#D4D6DB",
        "selo_fundo": "#FFC72C", "selo_txt": "#0A0A0B",
        "faixa1": "#FFC72C", "faixa2": "#1555C0", "tit_barra": "#1555C0",
        "ver_fundo": "#000000", "ver_tit": "#FFC72C", "ver_txt": "#FFFFFF",
    },
    "brasileirao": {
        "F": "PopR", "FB": "PopS", "FT": "Exo9", "FN": "Exo9",
        "pagina": "#FFFFFF", "texto": "#211A61", "texto2": "#5F6274", "cartao": "#F5F6FA", "vazio": "#E4E5EC",
        "neutro": "#C5C8D6", "empate": "#8F93A8",
        "cab_fundo": "#004DFF", "cab_topo": "#211A61", "cab_topo_alt": 40, "cab_comp": "#FFFFFF",
        "cab_nome": "#FFFFFF", "cab_sep": "#FFCF00", "cab_sub": "#DCE5FF",
        "selo_fundo": "#FFCF00", "selo_txt": "#211A61",
        "faixa1": "#FFCF00", "faixa2": "#00963A", "tit_barra": "#00963A", "tit_inclinado": True,
        "ver_fundo": "#211A61", "ver_tit": "#FFCF00", "ver_txt": "#FFFFFF",
        "selo_comp": "#FFCF00",
    },
    "premier": {
        "F": "ArcR", "FB": "PopS", "FT": "PopS", "FN": "PopS",
        "pagina": "#FFFFFF", "texto": "#37003C", "texto2": "#6B5A71", "cartao": "#F4F1F6", "vazio": "#E6DFEA",
        "neutro": "#CFC4D6", "empate": "#8C7A93",
        "cab_fundo": "#37003C", "cab_degrade": ("#37003C", "#37003C", "#5C0F63"), "cab_topo": None,
        "cab_comp": "#00FF85", "cab_nome": "#FFFFFF", "cab_sep": "#00FF85", "cab_sub": "#E3D4E6",
        "selo_fundo": "#00FF85", "selo_txt": "#37003C",
        "faixa1": "#00FF85", "faixa2": "#E90052", "tit_barra": "#E90052",
        "ver_fundo": "#37003C", "ver_tit": "#00FF85", "ver_txt": "#FFFFFF",
    },
}



def _claro(cab, topo, acento, selo_txt, faixa2, fontes, texto="#111827", texto2="#5B6170", cartao="#F4F5F8",
           empate="#8F93A8", ver=None, sep=None, inclinado=False, cab_degrade=None, selo_comp=None):
    """Tema de página clara com cabeçalho na cor da competição (usado nas competições dos times)."""
    F, FB, FT = fontes
    return {
        "F": F, "FB": FB, "FT": FT, "FN": FT,
        "pagina": "#FFFFFF", "texto": texto, "texto2": texto2, "cartao": cartao, "vazio": "#E4E5EC",
        "neutro": "#C5C8D6", "empate": empate,
        "cab_fundo": cab, "cab_degrade": cab_degrade, "cab_topo": topo, "cab_topo_alt": 40 if topo else 0,
        "cab_comp": "#FFFFFF" if topo else acento, "cab_nome": "#FFFFFF", "cab_sep": sep or acento,
        "cab_sub": "#E6E8EF", "selo_fundo": acento, "selo_txt": selo_txt,
        "faixa1": acento, "faixa2": faixa2, "tit_barra": faixa2 if faixa2 != "#FFFFFF" else acento,
        "tit_inclinado": inclinado, "ver_fundo": ver or cab, "ver_tit": acento, "ver_txt": "#FFFFFF",
        "selo_comp": selo_comp,
    }


# competições dos jogos de Corinthians e Barcelona (25/12/2026): cores dos logos oficiais, fontes do site
TEMAS.update({
    "laliga": _claro("#0B0B0D", None, "#FF4B44", "#FFFFFF", "#0B0B0D", ("ArcR", "ArcB", "ManB"),
                     cab_degrade=("#0B0B0D", "#0B0B0D", "#2A0F12")),
    "copadorei": _claro("#AA151B", "#5E0B0F", "#F1BF00", "#3D0709", "#AA151B", ("RobR", "RobB", "RocB")),
    "paulistao": _claro("#111111", "#C8102E", "#FFFFFF", "#111111", "#C8102E", ("ArcR", "ArcB", "BarI9"),
                        sep="#E8303F", ver="#111111"),
    "sulamericana": _claro("#0E2A63", "#081A40", "#F2C230", "#0E2A63", "#2E6BD9", ("ManR", "ManB", "Exo9"),
                           selo_comp="#F2C230"),
    "libertadores": _claro("#0A0A0A", None, "#C9A24D", "#0A0A0A", "#C9A24D", ("ManR", "ManB", "BarI8"),
                           cab_degrade=("#0A0A0A", "#0A0A0A", "#2B2416")),
    "copadobrasil": _claro("#0B6B3A", "#064424", "#F2C94C", "#064424", "#0B6B3A", ("PopR", "PopS", "Exo9"),
                           inclinado=True),
})
# Seleção (por competição) e Fórmula 1
TEMAS.update({
    "selecao": _claro("#009C3B", "#002776", "#FFDF00", "#002776", "#002776", ("ManR", "ManB", "Exo9"),
                      texto="#0B2A1A", inclinado=True),
    "eliminatorias": _claro("#0A2351", "#061636", "#00B2E3", "#061636", "#0A2351", ("ArcR", "ArcB", "BarI9"),
                            selo_comp="#00B2E3"),
    "copadomundo": _claro("#0B0B0B", "#326295", "#FFFFFF", "#0B0B0B", "#326295", ("ArcR", "ArcB", "ManB")),
    "f1": _claro("#15151E", "#E10600", "#E10600", "#FFFFFF", "#15151E", ("ArcR", "ArcB", "Exo9")),
})
# amistosos (e competições sem tema) de Corinthians e Barcelona: as cores do próprio clube
TEMAS.update({
    "corinthians": _claro("#000000", None, "#FFFFFF", "#000000", "#000000", ("ArcR", "ArcB", "BarI9"),
                          ver="#000000"),
    "barcelona": _claro("#A50044", "#004D98", "#EDBB00", "#0E1E5B", "#004D98", ("ManR", "ManB", "ManB"),
                        cab_degrade=("#A50044", "#7A0F45", "#004D98")),
})
TEMAS["corinthians"].update({"faixa1": "#000000", "faixa2": "#D9D9D9", "tit_barra": "#000000", "cab_sub": "#CFCFCF"})
TEMAS["barcelona"].update({"faixa1": "#EDBB00", "faixa2": "#A50044", "tit_barra": "#A50044"})
TEMAS["copadomundo"].update({"faixa1": "#326295", "faixa2": "#0B0B0B", "tit_barra": "#326295"})
TEMAS["f1"].update({"cab_comp": "#FFFFFF", "ver_tit": "#E10600", "tit_barra": "#E10600"})
TEMAS["paulistao"].update({"faixa1": "#C8102E", "faixa2": "#111111", "tit_barra": "#C8102E"})

# cores das competições nas faixas e etiquetas do resumão: (fundo, texto, destaque, fonte do título)
COMPETICOES = {
    "nfl": ("#0B45C9", "#FFFFFF", "#D50A0A", "BarI9"),
    "nba": ("#000000", "#FFFFFF", "#FFC72C", "RocB"),
    "f1": ("#15151E", "#FFFFFF", "#E10600", "BarI9"),
    "champions": ("#10155A", "#FFFFFF", "#45E0EF", "ManB"),
    "premier": ("#37003C", "#FFFFFF", "#00FF85", "PopS"),
    "laliga": ("#0B0B0D", "#FFFFFF", "#FF4B44", "ManB"),
    "seriea": ("#0C2C83", "#FFFFFF", "#3CB4E5", "ManB"),
    "bundesliga": ("#D20515", "#FFFFFF", "#FFFFFF", "ArcB"),
    "ligue1": ("#091C3E", "#FFFFFF", "#DAE025", "ManB"),
    "copadorei": ("#AA151B", "#FFFFFF", "#F1BF00", "RocB"),
    "brasileirao": ("#004DFF", "#FFFFFF", "#FFCF00", "Exo9"),
    "paulistao": ("#111111", "#FFFFFF", "#C8102E", "BarI9"),
    "copadobrasil": ("#0B6B3A", "#FFFFFF", "#F2C94C", "Exo9"),
    "libertadores": ("#0A0A0A", "#FFFFFF", "#C9A24D", "BarI8"),
    "sulamericana": ("#0E2A63", "#FFFFFF", "#F2C230", "Exo9"),
    "selecoes": ("#B45309", "#FFFFFF", "#FDE68A", "ArcB"),
    "selecao": ("#009C3B", "#FFFFFF", "#FFDF00", "Exo9"),
    "eliminatorias": ("#0A2351", "#FFFFFF", "#00B2E3", "BarI9"),
    "copadomundo": ("#0B0B0B", "#FFFFFF", "#326295", "ManB"),
    "europa": ("#4C1D95", "#FFFFFF", "#C4B5FD", "ManB"),
    "brasil": ("#16A34A", "#FFFFFF", "#FDE047", "Exo9"),
}


def chave_competicao(texto):
    """Nome de competição (ou chave já pronta) -> chave de COMPETICOES/TEMAS, ou "" se não reconhecer."""
    t = str(texto).strip().lower()
    if t in COMPETICOES:
        return t
    pares = [("nfl", "nfl"), ("nba", "nba"), ("fórmula 1", "f1"), ("formula 1", "f1"), ("champions", "champions"),
             ("premier league", "premier"), ("laliga", "laliga"), ("la liga", "laliga"), ("copa do rei", "copadorei"),
             ("copa del rey", "copadorei"), ("serie a", "seriea"), ("bundesliga", "bundesliga"), ("ligue 1", "ligue1"),
             ("brasileir", "brasileirao"), ("paulist", "paulistao"), ("copa do brasil", "copadobrasil"),
             ("libertadores", "libertadores"), ("sul-americana", "sulamericana"), ("sulamericana", "sulamericana"),
             ("sudamericana", "sulamericana"), ("supercopa da espanha", "copadorei"),
             ("supercopa de espanha", "copadorei"), ("supercopa do brasil", "copadobrasil"),
             ("eliminat", "eliminatorias"), ("copa américa", "eliminatorias"), ("copa america", "eliminatorias"),
             ("copa do mundo", "copadomundo"), ("mundial", "copadomundo")]
    for k, v in pares:
        if k in t:
            return v
    return ""


def nome_tema(d):
    """Escolhe o tema pela competição do estudo."""
    v = str(d.get("visual", "")).strip().lower()
    if v in TEMAS or v == "padrao":
        return v
    tipo = str(d.get("tipo", "")).lower()
    comp = str(d.get("competicao", "")).lower()
    if tipo == "nfl" or comp.startswith("nfl"):
        return "nfl"
    if tipo == "nba" or comp.startswith("nba"):
        return "nba"
    if tipo == "ucl" or "champions" in comp:
        return "champions"
    if tipo in ("pl", "premier", "premier_dia") or "premier league" in comp:
        return "premier"
    if tipo.startswith("f1") or "fórmula 1" in comp or "formula 1" in comp:
        return "f1"
    k = chave_competicao(comp)
    if k in TEMAS:
        return k
    return {"sel": "selecao", "cor": "corinthians", "bar": "barcelona"}.get(tipo, "padrao")


def _registra(nomes):
    for n in nomes:
        if n.startswith("Helvetica") or n in pdfmetrics.getRegisteredFontNames():
            continue
        caminho = os.path.join(PASTA_FONTES, FONTES[n])
        if not os.path.exists(caminho):
            return False
        pdfmetrics.registerFont(TTFont(n, caminho))
    return True


def tema(d):
    """Devolve o dicionário do tema (padrão + o que a liga muda), com as fontes já registradas."""
    nome = nome_tema(d)
    t = dict(PADRAO)
    if nome in TEMAS:
        t.update(TEMAS[nome])
        t["nome"] = nome
        if not _registra({t["F"], t["FB"], t["FT"], t["FN"]}):
            t = dict(PADRAO)
    return t


def _tem_glifos(fonte, texto):
    try:
        f = pdfmetrics.getFont(fonte)
    except KeyError:
        return True
    mapa = getattr(getattr(f, "face", None), "charToGlyph", None)
    if not mapa:
        return True
    return all(ord(ch) in mapa or ch in " \n" for ch in str(texto))


class Tela(canvas.Canvas):
    """Canvas que troca para Helvetica só no texto que tem caractere ausente na fonte da liga."""

    def _com_fonte(self, metodo, x, y, texto, *a, **k):
        nome, tam = self._fontname, self._fontsize
        if _tem_glifos(nome, texto):
            return metodo(self, x, y, texto, *a, **k)
        self.setFont(SUBSTITUTA.get(nome, "Helvetica-Bold"), tam)
        try:
            return metodo(self, x, y, texto, *a, **k)
        finally:
            self.setFont(nome, tam)

    def drawString(self, x, y, texto, *a, **k):
        return self._com_fonte(canvas.Canvas.drawString, x, y, texto, *a, **k)

    def drawCentredString(self, x, y, texto, *a, **k):
        return self._com_fonte(canvas.Canvas.drawCentredString, x, y, texto, *a, **k)

    def drawRightString(self, x, y, texto, *a, **k):
        return self._com_fonte(canvas.Canvas.drawRightString, x, y, texto, *a, **k)
