"""Visual de cada liga nos estudos em PNG (25/12/2026), igual ao dos simuladores do site (comum/liga.css).

O tema sai sozinho da competição do JSON (campos `tipo` e `competicao`), então os JSONs de antes
continuam funcionando sem campo novo. Para forçar um tema, use o campo opcional `visual`
("nfl", "champions", "nba", "brasileirao", "premier" ou "padrao").

    NFL         -> faixa azul, cabeçalho branco, letra preta inclinada (Barlow + Archivo), detalhes em vermelho
    Champions   -> azul-noite com degradê e detalhes em ciano (Manrope)
    NBA         -> faixa azul, barra preta, detalhes em amarelo (Roboto e Roboto Condensed)
    Brasileirão -> azul e amarelo, etiqueta verde (Exo e Poppins)
    Premier     -> roxo com verde-limão e magenta (Poppins e Archivo)
    padrao      -> o visual de antes (Barcelona, Corinthians, Seleção, F1, resumão)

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
    if "brasileir" in comp:
        return "brasileirao"
    return "padrao"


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
