#!/usr/bin/env python3
"""Layout do resumão de segunda (vários campeonatos), chamado por render_estudo.py quando o JSON tem "blocos".

Cada bloco e cada grupo sai na cor e na fonte da sua competição (scripts/tema_estudo.py, COMPETICOES),
iguais às dos simuladores e dos estudos. Modelo: estudos/exemplos/resumao_exemplo.json.

Campos:
  titulo, periodo (ex.: "18 a 20/12/2026"), subtitulo (linha dourada do topo), ligas (linha cinza)
  destaque: {titulo, a: time, b: time, placar, texto, nota}      time = {sigla, logo, campanha}
  blocos: lista, cada um com
    comp (chave ou nome da competição: "nfl", "Premier League", "brasileirao"...), titulo, nota, logo
    separador ("@" na NFL, "x" no futebol; padrão "x")
    jogos: [{a, b, placar: [pa, pb] ou "HOJE", dia}]            -> grade de 3 colunas (NFL, NBA)
    grupos: [{comp, nome, logo, jogos: [{a, b, placar: "3 x 2", nota}]}]  -> futebol por país/campeonato
    caixas: [{titulo, linhas: [...]} ou {titulo, itens: [...]}]     -> caixas lado a lado
    texto: parágrafo curto
  de_olho: até 3 {nome, time, texto, logo}
  analise: texto (três frases)
  rodape: {texto (linha em negrito), fontes: [...]}
"""
import os
import sys

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tema_estudo  # noqa: E402

W, H = A4
M = 24
LW = W - 2 * M
FALHAS = []
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASES = [RAIZ]
TXT, TXT2, CARTAO, PAGINA = HexColor("#111827"), HexColor("#5B6170"), HexColor("#FFFFFF"), HexColor("#F2F3F6")
CAB, VERDE, DOURADO = HexColor("#111827"), HexColor("#16A34A"), HexColor("#F2B705")
F, FB, FT = "ArcR", "ArcB", "ManB"
LIMITE = 47  # o rodapé fica abaixo daqui


def hx(v, p="#111827"):
    try:
        return HexColor(v)
    except Exception:
        return HexColor(p)


def comp(chave):
    k = tema_estudo.chave_competicao(chave)
    fundo, texto, dest, fonte = tema_estudo.COMPETICOES.get(k, ("#374151", "#FFFFFF", "#F2B705", FB))
    return {"fundo": hx(fundo), "texto": hx(texto), "dest": hx(dest), "fonte": fonte}


def quebra(t, f, s, w):
    out = []
    for par in str(t).split("\n"):
        a = ""
        for p in par.split():
            x = (a + " " + p).strip()
            if stringWidth(x, f, s) <= w:
                a = x
            else:
                if a:
                    out.append(a)
                a = p
        out.append(a)
    return out


def escreve(c, x, y, t, f=None, s=8.5, w=LW, cor=None, ent=None, lim=LIMITE, maxl=None):
    f, cor = f or F, cor or TXT
    ent = ent or s * 1.3
    linhas = quebra(t, f, s, w)
    if maxl and len(linhas) > maxl:
        FALHAS.append(f"texto longo demais ({len(linhas)} linhas, cabem {maxl}): '{str(t)[:40]}...'")
    c.setFont(f, s)
    c.setFillColor(cor)
    for ln in linhas:
        y -= ent
        if y < lim:
            FALHAS.append(f"texto não cabe: '{str(t)[:40]}...'")
            return y
        c.drawString(x, y, ln)
    return y


def logo(c, caminho, x, y, tam, circulo=False):
    if not caminho:
        return False
    p = caminho if os.path.isabs(caminho) else next(
        (os.path.join(b, caminho) for b in BASES if os.path.exists(os.path.join(b, caminho))), "")
    if not p:
        return False
    if circulo:
        c.setFillColor(white)
        c.circle(x, y, tam * 0.62, fill=1, stroke=0)
    c.drawImage(ImageReader(p), x - tam / 2, y - tam / 2, tam, tam, mask="auto", preserveAspectRatio=True)
    return True


def selo(c, t, x, y, tam, cor="#9CA3AF"):
    if not logo(c, t.get("logo"), x, y, tam):
        c.setFillColor(hx(t.get("cor", cor)))
        c.circle(x, y, tam * 0.45, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont(FB, tam * 0.3)
        c.drawCentredString(x, y - tam * 0.1, t.get("sigla", "")[:3])


def faixa(c, y, b):
    """Faixa de título do bloco, na cor e na fonte da competição."""
    k = comp(b.get("comp", ""))
    alt = 20
    y -= alt
    c.setFillColor(k["fundo"])
    c.roundRect(M, y, LW, alt, 4, fill=1, stroke=0)
    c.setFillColor(k["dest"])
    c.rect(M, y, LW, 2, fill=1, stroke=0)
    x = M + 10
    if b.get("logo") and logo(c, b["logo"], M + 16, y + alt / 2 + 1, 14, circulo=True):
        x = M + 32
    c.setFillColor(k["texto"])
    c.setFont(k["fonte"], 13)
    c.drawString(x, y + 6, str(b.get("titulo", "")).upper())
    if b.get("nota"):
        c.setFont(F, 8)
        c.drawRightString(W - M - 10, y + 6.5, b["nota"])
    return y - 4


def cartao_placar(c, x, top, w, h, j, sep, k):
    a, b = j.get("a", {}), j.get("b", {})
    c.setFillColor(CARTAO)
    c.roundRect(x, top - h, w, h, 4, fill=1, stroke=0)
    pl = j.get("placar")
    venc = None
    if isinstance(pl, list) and len(pl) == 2:
        venc = "a" if pl[0] > pl[1] else ("b" if pl[1] > pl[0] else None)
    ym = top - h / 2
    selo(c, a, x + 13, ym, 18)
    selo(c, b, x + w - 13, ym, 18)
    for lado, t, xs, alinha in (("a", a, x + 26, "e"), ("b", b, x + w - 26, "d")):
        c.setFillColor(TXT)
        c.setFont(FB if venc == lado else F, 9.5)
        (c.drawString if alinha == "e" else c.drawRightString)(xs, ym + 1.5, t.get("sigla", ""))
        c.setFillColor(TXT2)
        c.setFont(F, 6.8)
        (c.drawString if alinha == "e" else c.drawRightString)(xs, ym - 7.5, t.get("campanha", ""))
    cx = x + w / 2
    c.setFillColor(TXT)
    if isinstance(pl, list) and len(pl) == 2:
        c.setFont(k["fonte"], 12)
        c.drawRightString(cx - 7, ym - 1, str(pl[0]))
        c.drawString(cx + 7, ym - 1, str(pl[1]))
        c.setFont(F, 8)
        c.setFillColor(TXT2)
        c.drawCentredString(cx, ym - 0.5, sep)
    else:
        c.setFont(FB, 9)
        c.drawCentredString(cx, ym - 1, str(pl or ""))
    if j.get("dia"):
        c.setFont(F, 6.5)
        c.setFillColor(TXT2)
        c.drawCentredString(cx, ym - 10, j["dia"])


def grade(c, y, b):
    jogos = b.get("jogos", [])
    k = comp(b.get("comp", ""))
    sep = b.get("separador", "x")
    n = 3
    cw, h, gap = (LW - (n - 1) * 5) / n, 24, 3
    for i, j in enumerate(jogos):
        x = M + (i % n) * (cw + 5)
        cartao_placar(c, x, y, cw, h, j, sep, k)
        if i % n == n - 1 or i == len(jogos) - 1:
            y -= h + gap
    return y


def grupos(c, y, b):
    for g in b.get("grupos", []):
        k = comp(g.get("comp", b.get("comp", "")))
        jogos = g.get("jogos", [])
        linhas = (len(jogos) + 1) // 2
        rh = 22
        alt = max(linhas * rh + 4, 36)
        top = y
        if top - alt < LIMITE:
            FALHAS.append(f"grupo {g.get('nome')} não cabe na página")
        c.setFillColor(CARTAO)
        c.roundRect(M, top - alt, LW, alt, 4, fill=1, stroke=0)
        # etiqueta da competição
        tw = 66
        c.setFillColor(k["fundo"])
        c.roundRect(M, top - alt, tw, alt, 4, fill=1, stroke=0)
        c.rect(M + tw - 6, top - alt, 6, alt, fill=1, stroke=0)
        c.setFillColor(k["dest"])
        c.rect(M + tw - 2, top - alt, 2, alt, fill=1, stroke=0)
        tem_logo = g.get("logo") and logo(c, g["logo"], M + tw / 2, top - alt / 2 + 7, 16, circulo=True)
        c.setFillColor(k["texto"])
        nome = str(g.get("nome", "")).upper()
        s = 8.5
        while stringWidth(nome, k["fonte"], s) > tw - 8 and s > 6:
            s -= 0.25
        c.setFont(k["fonte"], s)
        c.drawCentredString(M + tw / 2, top - alt / 2 - (10 if tem_logo else 3), nome)
        # jogos em duas colunas
        x0 = M + tw + 6
        cw = (W - M - x0 - 6) / 2
        for i, j in enumerate(jogos):
            x = x0 + (i % 2) * (cw + 6)
            yc = top - 2 - (i // 2) * rh - rh / 2
            linha_jogo(c, x, yc, cw, j, k)
        y = top - alt - 3
    return y


def linha_jogo(c, x, yc, cw, j, k):
    a, b = j.get("a", {}), j.get("b", {})
    pl = str(j.get("placar", ""))
    gols = pl.replace(" ", "").split("x")
    venc = None
    if len(gols) == 2 and all(g.isdigit() for g in gols):
        ga, gb = int(gols[0]), int(gols[1])
        venc = "a" if ga > gb else ("b" if gb > ga else None)
    selo(c, a, x + 8, yc, 14)
    c.setFillColor(TXT)
    c.setFont(FB if venc == "a" else F, 8.5)
    c.drawString(x + 18, yc - 3, a.get("sigla", ""))
    c.setFont(k["fonte"] if venc is not None or len(gols) == 2 else FB, 10)
    c.drawCentredString(x + 62, yc - 3.5, pl)
    c.setFont(FB if venc == "b" else F, 8.5)
    c.drawRightString(x + 106, yc - 3, b.get("sigla", ""))
    selo(c, b, x + 116, yc, 14)
    if j.get("nota"):
        nw = cw - 132
        linhas = quebra(j["nota"], F, 6.8, nw)
        if len(linhas) > 2:
            FALHAS.append(f"nota longa demais (cabem 2 linhas): '{j['nota'][:40]}...'")
        c.setFont(F, 6.8)
        c.setFillColor(TXT2)
        y0 = yc + (len(linhas[:2]) - 1) * 4.3 - 2.3
        for i, ln in enumerate(linhas[:2]):
            c.drawString(x + 127, y0 - i * 8.6, ln)


def caixas(c, y, b):
    cx = b.get("caixas", [])
    if not cx:
        return y
    n = len(cx)
    cw = (LW - (n - 1) * 8) / n
    k = comp(b.get("comp", ""))
    alturas = []
    for bx in cx:
        txts = bx.get("linhas") or ["• " + i for i in bx.get("itens", [])]
        nl = sum(len(quebra(t, F, 8, cw - 16)) for t in txts)
        alturas.append(20 + nl * 9.8 + 4)
    alt = max(alturas)
    top = y - 2
    for i, bx in enumerate(cx):
        x = M + i * (cw + 8)
        c.setFillColor(CARTAO)
        c.roundRect(x, top - alt, cw, alt, 4, fill=1, stroke=0)
        c.setFillColor(k["fundo"])
        c.rect(x, top - alt, 3, alt, fill=1, stroke=0)
        c.setFont(k["fonte"], 10)
        c.setFillColor(TXT)
        c.drawString(x + 10, top - 13, str(bx.get("titulo", "")).upper())
        yy = top - 16
        for t in (bx.get("linhas") or ["• " + i for i in bx.get("itens", [])]):
            yy = escreve(c, x + 10, yy, t, s=8, w=cw - 16, ent=9.8)
    return top - alt - 4


def desenha(d, pdf):
    tema_estudo._registra({F, FB, FT, "BarI9", "BarI8", "RocB", "PopS", "Exo9", "ManB"})
    c = tema_estudo.Tela(pdf, pagesize=A4)
    c.setFillColor(PAGINA)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    # ---------- cabeçalho ----------
    HC = 118
    c.setFillColor(CAB)
    c.rect(0, H - HC, W, HC, fill=1, stroke=0)
    c.setFillColor(DOURADO)
    c.setFont(FB, 9)
    c.drawString(M + 6, H - 22, str(d.get("subtitulo", "")).upper())
    c.setFillColor(white)
    tam = 26
    tit = str(d.get("titulo", "RESUMÃO DO FIM DE SEMANA")).upper()
    while stringWidth(tit, FT, tam) > W - 2 * M - 200 and tam > 16:
        tam -= 0.5
    c.setFont(FT, tam)
    c.drawString(M + 6, H - 52, tit)
    c.setFont(FT, 17)
    c.drawString(M + 6, H - 72, d.get("periodo", ""))
    c.setFont(F, 9)
    c.setFillColor(HexColor("#C9CDD6"))
    c.drawString(M + 6, H - 93, d.get("ligas", ""))
    # destaque da semana
    de = d.get("destaque")
    if de:
        bx, bw, bh = W - M - 176, 176, 94
        by = H - 12 - bh
        c.setFillColor(VERDE)
        c.roundRect(bx, by, bw, bh, 8, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont(FB, 8.5)
        c.drawCentredString(bx + bw / 2, by + bh - 15, str(de.get("titulo", "DESTAQUE DA SEMANA")).upper())
        logo(c, de.get("a", {}).get("logo"), bx + 26, by + 50, 28, circulo=True)
        logo(c, de.get("b", {}).get("logo"), bx + bw - 26, by + 50, 28, circulo=True)
        c.setFont(FT, 19)
        c.drawCentredString(bx + bw / 2, by + 43, de.get("placar", ""))
        c.setFont(FB, 8)
        c.drawCentredString(bx + bw / 2, by + 18, de.get("texto", ""))
        c.setFont(F, 7)
        c.drawCentredString(bx + bw / 2, by + 7, de.get("nota", ""))
    c.setFillColor(VERDE)
    c.rect(0, H - HC - 4, W, 4, fill=1, stroke=0)

    y = H - HC - 12
    for b in d.get("blocos", []):
        y = faixa(c, y, b)
        if b.get("jogos"):
            y = grade(c, y, b)
        if b.get("grupos"):
            y = grupos(c, y, b)
        if b.get("caixas"):
            y = caixas(c, y, b)
        if b.get("texto"):
            y = escreve(c, M + 6, y + 2, b["texto"], s=8.5, w=LW - 12) - 6
        y -= 2

    # ---------- de olho ----------
    do = d.get("de_olho", [])[:3]
    if do:
        c.setFillColor(TXT)
        c.setFont(FT, 12)
        c.drawString(M, y - 12, "DE OLHO NELES")
        top = y - 17
        cw, alt = (LW - 16) / 3, 48
        for i, j in enumerate(do):
            x = M + i * (cw + 8)
            c.setFillColor(CARTAO)
            c.roundRect(x, top - alt, cw, alt, 4, fill=1, stroke=0)
            c.setFillColor(VERDE)
            c.rect(x, top - alt, 3, alt, fill=1, stroke=0)
            logo(c, j.get("logo"), x + cw - 14, top - 13, 16)
            c.setFillColor(TXT)
            c.setFont(FB, 9.5)
            c.drawString(x + 10, top - 14, j.get("nome", ""))
            c.setFont(F, 7.5)
            c.setFillColor(TXT2)
            c.drawString(x + 10, top - 24, j.get("time", ""))
            escreve(c, x + 10, top - 25, j.get("texto", ""), s=7.8, w=cw - 18, ent=9.6, lim=top - alt + 2)
        y = top - alt - 8
    # ---------- análise ----------
    an = d.get("analise")
    if an:
        linhas = quebra(an, F, 9, LW - 24)
        alt = 22 + len(linhas) * 11 + 6
        if y - alt < LIMITE:
            FALHAS.append("análise do comentarista não cabe na página")
        c.setFillColor(CAB)
        c.roundRect(M, y - alt, LW, alt, 6, fill=1, stroke=0)
        c.setFillColor(DOURADO)
        c.setFont(FT, 11)
        c.drawString(M + 12, y - 15, "ANÁLISE DO COMENTARISTA")
        escreve(c, M + 12, y - 19, an, s=9, w=LW - 24, cor=white, ent=11, lim=0)
        y -= alt
    # ---------- rodapé ----------
    rod = d.get("rodape", {})
    c.setStrokeColor(HexColor("#D1D5DB"))
    c.setLineWidth(0.6)
    c.line(M, 43, W - M, 43)
    c.setFillColor(TXT)
    c.setFont(FB, 7.5)
    c.drawString(M, 34, rod.get("texto", ""))
    if rod.get("fontes"):
        escreve(c, M, 31, "Fontes: " + "; ".join(rod["fontes"]) + ".", s=6.8, cor=TXT2, ent=8.6, lim=4)
    c.showPage()
    c.save()
