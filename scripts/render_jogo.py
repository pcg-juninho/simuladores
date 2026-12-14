#!/usr/bin/env python3
"""Layout de jogo individual (dois times), chamado por render_estudo.py quando o JSON tem "times".

Campos novos opcionais no JSON (se ausentes, o bloco some):
  times: [{sigla, nome, cor, cor2, logo, campanha, forma: ["V","D",...]}]  (visitante, mandante)
  qbs: [{nome, linha, detalhe}]  (mesma ordem de times)
  comparacao: [{rotulo, a, b, maior_melhor, fmt}]
  linhas: [{rotulo, valor}]
Caminhos de logo podem ser relativos à raiz do repositório (ex.: "nfl/escudos/pittsburgh-steelers.png"),
relativos à pasta do JSON ou absolutos. Logo ausente vira selo com a sigla na cor do time.
"""
import os
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

W, H = A4
M = 30
ESCURO = HexColor("#111827")
DOURADO = HexColor("#F2B705")
CINZA_CLARO = HexColor("#E5E7EB")
CINZA_TEXTO = HexColor("#4B5563")
CINZA_SUAVE = HexColor("#9CA3AF")
BLOCO = HexColor("#F3F4F6")
VERDE, VERMELHO, AMARELO = HexColor("#16A34A"), HexColor("#DC2626"), HexColor("#9CA3AF")
F, FB = "Helvetica", "Helvetica-Bold"
FALHAS = []
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASES = [RAIZ]


def hx(v, p="#111827"):
    try:
        return HexColor(v)
    except Exception:
        return HexColor(p)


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


def escreve(c, x, y, t, f=F, s=9, w=None, cor=black, ent=None, lim=40):
    ent = ent or s * 1.35
    c.setFont(f, s)
    c.setFillColor(cor)
    for ln in quebra(t, f, s, w or (W - 2 * M)):
        y -= ent
        if y < lim:
            FALHAS.append(f"texto não cabe: '{str(t)[:40]}...'")
            return y
        c.drawString(x, y, ln)
    return y


def titulo(c, x, y, t, cor_barra):
    y -= 17
    c.setFillColor(cor_barra)
    c.rect(x, y - 2, 3, 13, fill=1, stroke=0)
    c.setFont(FB, 12)
    c.setFillColor(ESCURO)
    c.drawString(x + 9, y, t)
    return y - 4


def logo(c, caminho, x, y, tam, circulo=False):
    """Desenha o logo centrado em (x, y). Sem logo, devolve False."""
    if not caminho:
        return False
    p = caminho if os.path.isabs(caminho) else next(
        (os.path.join(b, caminho) for b in BASES if os.path.exists(os.path.join(b, caminho))), "")
    if not p or not os.path.exists(p):
        return False
    if circulo:
        c.setFillColor(white)
        c.circle(x, y, tam * 0.62, fill=1, stroke=0)
    c.drawImage(ImageReader(p), x - tam / 2, y - tam / 2, tam, tam, mask="auto", preserveAspectRatio=True)
    return True


def selo(c, t, x, y, tam):
    if not logo(c, t.get("logo"), x, y, tam, circulo=True):
        c.setFillColor(hx(t.get("cor")))
        c.circle(x, y, tam * 0.55, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont(FB, tam * 0.3)
        c.drawCentredString(x, y - tam * 0.1, t.get("sigla", ""))


def desenha(d, pdf):
    c = canvas.Canvas(pdf, pagesize=A4)
    times = d.get("times", [])
    ta, tb = (times + [{}, {}])[:2]
    ca, cb = hx(ta.get("cor", d["cor"])), hx(tb.get("cor", d["cor_destaque"]))
    cdest = hx(d["cor_destaque"])
    LW = W - 2 * M

    # ---------- Cabeçalho ----------
    HC = 142
    c.setFillColor(ESCURO)
    c.rect(0, H - HC, W, HC, fill=1, stroke=0)
    c.setFillColor(DOURADO)
    c.setFont(FB, 10)
    c.drawString(M, H - 26, d["competicao"].upper() + (" • " + d["subtitulo"].upper() if d.get("subtitulo") else ""))
    if d.get("logo_competicao"):
        logo(c, d["logo_competicao"], W - M - 12, H - 22, 24)
    # logos + nomes
    yl = H - 72
    if times:
        selo(c, ta, M + 26, yl, 44)
        c.setFillColor(white)
        nomes = [ta.get("nome", ""), tb.get("nome", "")]
        tam = 19
        while max(stringWidth(n, FB, tam) for n in nomes) > 250 and tam > 13:
            tam -= 1
        xn = M + 60
        c.setFont(FB, tam)
        c.drawString(xn, yl + 4, nomes[0])
        c.setFillColor(DOURADO)
        c.setFont(FB, 11)
        c.drawString(xn, yl - 12, "@")
        c.setFillColor(white)
        c.setFont(FB, tam)
        c.drawString(xn + 16, yl - 14, nomes[1])
        xb = xn + 16 + stringWidth(nomes[1], FB, tam) + 34
        xb = max(xb, xn + stringWidth(nomes[0], FB, tam) + 34)
        selo(c, tb, min(xb, W - 190), yl, 44)
    else:
        c.setFillColor(white)
        c.setFont(FB, 22)
        c.drawString(M, yl, d["titulo"])
    c.setFont(F, 9.5)
    c.setFillColor(CINZA_CLARO)
    c.drawString(M, H - 112, d.get("local", ""))
    c.drawString(M, H - 126, "Onde assistir: " + d.get("canais", "a confirmar"))
    # selo de horário
    c.setFillColor(DOURADO)
    c.roundRect(W - 150, H - 128, 120, 72, 8, fill=1, stroke=0)
    c.setFillColor(ESCURO)
    c.setFont(FB, 24)
    c.drawCentredString(W - 90, H - 92, d["horario_brt"])
    c.setFont(FB, 8)
    c.drawCentredString(W - 90, H - 106, "HORÁRIO DE BRASÍLIA")
    c.setFont(F, 8)
    c.drawCentredString(W - 90, H - 118, d["data"])
    # faixa
    c.setFillColor(hx(d["cor"]))
    c.rect(0, H - HC - 5, W, 5, fill=1, stroke=0)
    c.setFillColor(cdest)
    c.rect(0, H - HC - 9, W, 4, fill=1, stroke=0)

    y = H - HC - 14
    # ---------- Panorama ----------
    pan = d.get("panorama", {})
    if pan:
        y = titulo(c, M, y, "PANORAMA", cdest)
        probs = pan.get("prob")
        if probs and len(probs) == 2:
            y -= 28
            a = LW * probs[0] / float(sum(probs))
            c.setFillColor(ca)
            c.roundRect(M, y, LW, 24, 6, fill=1, stroke=0)
            c.setFillColor(cb)
            c.roundRect(M + a, y, LW - a, 24, 6, fill=1, stroke=0)
            c.rect(M + a, y, 8, 24, fill=1, stroke=0)
            rot = pan.get("rotulos", [ta.get("sigla", ""), tb.get("sigla", "")])
            c.setFillColor(white)
            c.setFont(FB, 11)
            c.drawString(M + 10, y + 8, f"{rot[0]}  {probs[0]}%")
            c.drawRightString(W - M - 10, y + 8, f"{probs[1]}%  {rot[1]}")
            if pan.get("fonte_prob"):
                c.setFont(F, 7.5)
                c.setFillColor(CINZA_TEXTO)
                c.drawCentredString(W / 2, y - 11, "Chance de vitória • " + pan["fonte_prob"])
            y -= 14
        # forma
        if times and ta.get("forma"):
            y -= 4
            colw = LW / 2
            for i, t in enumerate((ta, tb)):
                x0 = M + i * colw
                c.setFillColor(BLOCO)
                c.roundRect(x0 + (0 if i == 0 else 6), y - 50, colw - 6, 50, 6, fill=1, stroke=0)
                xi = x0 + (12 if i == 0 else 18)
                logo(c, t.get("logo"), xi + 10, y - 25, 22)
                c.setFillColor(ESCURO)
                c.setFont(FB, 11)
                c.drawString(xi + 28, y - 20, f"{t.get('sigla','')}  {t.get('campanha','')}")
                c.setFont(F, 8)
                c.setFillColor(CINZA_TEXTO)
                c.drawString(xi + 28, y - 33, t.get("posicao", ""))
                c.setFont(FB, 6.5)
                c.drawCentredString(x0 + colw - 6 * 17 - (6 if i == 0 else 0) + 38, y - 44, "ÚLTIMOS 5 →")
                bx = x0 + colw - 6 * 17 - (6 if i == 0 else 0)
                for j, r in enumerate(t["forma"][-5:]):
                    cx = bx + j * 17
                    c.setFillColor({"V": VERDE, "D": VERMELHO}.get(r, AMARELO))
                    c.circle(cx, y - 22, 8, fill=1, stroke=0)
                    c.setFillColor(white)
                    c.setFont(FB, 8)
                    c.drawCentredString(cx, y - 25, r)
            y -= 54
        if pan.get("situacao"):
            y = escreve(c, M, y, pan["situacao"], s=8.5, cor=CINZA_TEXTO)
        y -= 4

    # ---------- Duelo de QBs ----------
    qbs = d.get("qbs")
    cont = d.get("conteudo", {})
    if qbs:
        y = titulo(c, M, y, cont.get("titulo", "DUELO DE QUARTERBACKS").upper(), cdest)
        colw = (LW - 10) / 2
        alt = 50
        for i, q in enumerate(qbs[:2]):
            t = (ta, tb)[i]
            x0 = M + i * (colw + 10)
            c.setFillColor(hx(t.get("cor", "#111827")))
            c.roundRect(x0, y - alt - 6, colw, alt, 6, fill=1, stroke=0)
            logo(c, t.get("logo"), x0 + 24, y - 6 - alt / 2, 30, circulo=True)
            c.setFillColor(hx(t.get("cor2", "#FFFFFF")))
            c.setFont(FB, 12)
            c.drawString(x0 + 50, y - 22, q.get("nome", ""))
            c.setFillColor(white)
            c.setFont(FB, 9)
            c.drawString(x0 + 50, y - 35, q.get("linha", ""))
            c.setFont(F, 8)
            escreve(c, x0 + 50, y - 37, q.get("detalhe", ""), s=8, w=colw - 58, cor=CINZA_CLARO, lim=y - alt - 4)
        y -= alt + 10
        if cont.get("texto"):
            y = escreve(c, M, y, cont["texto"], s=8.5, cor=CINZA_TEXTO)
    elif cont.get("texto"):
        y = titulo(c, M, y, cont.get("titulo", "CONTEÚDO PRINCIPAL").upper(), cdest)
        y = escreve(c, M, y, cont["texto"], s=8.5, cor=CINZA_TEXTO)

    # ---------- Comparação ----------
    comp = d.get("comparacao")
    if comp:
        y = titulo(c, M, y - 2, "TEMPORADA LADO A LADO", cdest)
        y -= 6
        cx = W / 2
        meia = 150
        c.setFont(FB, 9)
        c.setFillColor(ca)
        c.drawRightString(cx - 60, y, ta.get("sigla", ""))
        c.setFillColor(cb)
        c.drawString(cx + 60, y, tb.get("sigla", ""))
        y -= 6
        for item in comp:
            y -= 15
            a, b = float(item["a"]), float(item["b"])
            mx = max(abs(a), abs(b)) or 1
            fmt = item.get("fmt", "{:g}")
            mm = item.get("maior_melhor", True)
            melhor_a = (a > b) if mm else (a < b)
            melhor_b = (b > a) if mm else (b < a)
            wa, wb = meia * abs(a) / mx, meia * abs(b) / mx
            c.setFillColor(ca if melhor_a else CINZA_SUAVE)
            c.roundRect(cx - 62 - wa, y, wa, 12, 3, fill=1, stroke=0)
            c.setFillColor(cb if melhor_b else CINZA_SUAVE)
            c.roundRect(cx + 62, y, wb, 12, 3, fill=1, stroke=0)
            c.setFillColor(ESCURO)
            c.setFont(FB, 8)
            c.drawCentredString(cx, y + 3, item["rotulo"])
            c.setFont(FB, 9)
            c.drawRightString(cx - 66 - wa, y + 2.5, fmt.format(a).replace(".", ","))
            c.drawString(cx + 66 + wb, y + 2.5, fmt.format(b).replace(".", ","))
        y -= 6

    # ---------- Linhas (chips) ----------
    linhas = d.get("linhas")
    if linhas:
        y -= 8
        n = len(linhas)
        cw = (LW - (n - 1) * 8) / n
        for i, l in enumerate(linhas):
            x0 = M + i * (cw + 8)
            c.setFillColor(BLOCO)
            c.roundRect(x0, y - 36, cw, 36, 6, fill=1, stroke=0)
            c.setFillColor(CINZA_TEXTO)
            c.setFont(FB, 7.5)
            c.drawCentredString(x0 + cw / 2, y - 13, l["rotulo"].upper())
            c.setFillColor(ESCURO)
            s = 11
            while stringWidth(l["valor"], FB, s) > cw - 10 and s > 7.5:
                s -= 0.5
            c.setFont(FB, s)
            c.drawCentredString(x0 + cw / 2, y - 28, l["valor"])
        y -= 40
    elif cont.get("itens"):
        for it in cont["itens"]:
            y = escreve(c, M + 8, y, "• " + it, s=9)

    # ---------- Médico + chave ----------
    dm, chave = d.get("departamento_medico", []), d.get("chave")
    if dm or chave:
        topo = y
        meia = (LW - 20) / 2
        ye = titulo(c, M, topo, "DEPARTAMENTO MÉDICO", cdest)
        for ln in dm:
            ye = escreve(c, M, ye, "• " + ln, s=8.5, w=meia) - 2
        yd = titulo(c, M + meia + 20, topo, "A CHAVE", cdest)
        if chave:
            yd = escreve(c, M + meia + 20, yd, chave, s=8.5, w=meia)
        y = min(ye, yd) - 2

    # ---------- De olho ----------
    de_olho = d.get("de_olho", [])[:3]
    if de_olho:
        y = titulo(c, M, y, "DE OLHO NELES", cdest)
        cw = (LW - 20) / 3
        alt = 56
        top = y - 4
        sig = {t.get("sigla"): t for t in times}
        for i, j in enumerate(de_olho):
            x0 = M + i * (cw + 10)
            t = sig.get(str(j.get("time", "")).split(" ")[0], {})
            c.setFillColor(BLOCO)
            c.roundRect(x0, top - alt, cw, alt, 6, fill=1, stroke=0)
            c.setFillColor(hx(t.get("cor", d["cor_destaque"])))
            c.rect(x0, top - alt, 4, alt, fill=1, stroke=0)
            logo(c, t.get("logo"), x0 + cw - 16, top - 15, 18)
            c.setFillColor(ESCURO)
            c.setFont(FB, 9.5)
            c.drawString(x0 + 11, top - 15, str(j.get("nome", "")))
            c.setFont(FB, 7.5)
            c.setFillColor(CINZA_TEXTO)
            c.drawString(x0 + 11, top - 26, str(j.get("time", "")))
            escreve(c, x0 + 11, top - 27, j.get("texto", ""), s=8, w=cw - 20, cor=CINZA_TEXTO, lim=top - alt + 3)
        y = top - alt - 10

    # ---------- Veredito ----------
    ver = d.get("veredito")
    if ver:
        rod_topo = 62
        alt = y - rod_topo - 8
        if alt < 78:
            FALHAS.append("veredito não cabe na página")
        alt = min(alt, 150)
        yb = y - alt
        c.setFillColor(ESCURO)
        c.roundRect(M, yb, LW, alt, 8, fill=1, stroke=0)
        c.setFillColor(DOURADO)
        c.setFont(FB, 11)
        c.drawString(M + 14, y - 18, "VEREDITO DO COMENTARISTA")
        escreve(c, M + 14, y - 22, ver.get("texto", ""), s=9, w=LW - 28, cor=white, lim=yb + 44)
        pl = ver.get("placar", {})
        rot = ver.get("rotulos", ["A", "B"])
        if pl:
            bw, bh = 190, 32
            for i, (t, k) in enumerate(((ta, "A"), (tb, "B"))):
                x0 = M + 14 if i == 0 else W - M - 14 - bw
                c.setFillColor(hx(t.get("cor", d["cor"] if i == 0 else d["cor_destaque"])))
                c.setStrokeColor(hx(t.get("cor2", "#FFFFFF")))
                c.setLineWidth(1.5)
                c.roundRect(x0, yb + 12, bw, bh, 6, fill=1, stroke=1)
                logo(c, t.get("logo"), x0 + 22, yb + 12 + bh / 2, 22, circulo=True)
                c.setFillColor(white)
                c.setFont(FB, 12)
                c.drawString(x0 + 42, yb + 23, rot[i])
                c.setFont(FB, 22)
                c.drawRightString(x0 + bw - 14, yb + 19, str(pl.get(k, "")))
            c.setFillColor(DOURADO)
            c.setFont(FB, 9)
            c.drawCentredString(W / 2, yb + 32, "PALPITE")
            c.setFillColor(white)
            c.setFont(F, 8)
            if ver.get("extra"):
                c.drawCentredString(W / 2, yb + 20, ver["extra"])

    rod = d["rodape"]
    tr = f"Informações apuradas em {rod.get('data_apuracao', d['data'])}, às {rod.get('hora','')} (Brasília), antes do início."
    if rod.get("fontes"):
        tr += " Fontes: " + "; ".join(rod["fontes"]) + "."
    escreve(c, M, 56, tr, s=7, cor=CINZA_TEXTO, lim=12, ent=9.5)
    c.showPage()
    c.save()
