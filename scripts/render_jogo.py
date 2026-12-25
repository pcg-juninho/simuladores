#!/usr/bin/env python3
"""Layout de jogo individual (dois times), chamado por render_estudo.py quando o JSON tem "times".

Campos novos opcionais no JSON (se ausentes, o bloco some):
  times: [{sigla, nome, cor, cor2, logo, campanha, forma: ["V","D",...]}]  (visitante, mandante)
  qbs: [{nome, linha, detalhe}]  (mesma ordem de times)
  comparacao: [{rotulo, a, b, maior_melhor, fmt}]
  linhas: [{rotulo, valor}]
  duelo: igual a qbs (cartões de dois jogadores, qualquer esporte)
  serie: {titulo, a, b, para_vencer}  (placar de série em bolinhas, ex.: NBA)
  titulares: {titulo, a: [5 nomes], b: [5 nomes]}  (ignorado quando há campinho)
  campinho: {titulo, principal, nota, escalacoes: [{formacao, tecnico, jogadores: [11 nomes]}]}  (futebol; mesma ordem de times)
  comparacao_titulo: título do bloco de barras
  separador: texto entre os nomes no cabeçalho ("@" por padrão; "x" no futebol)
  jogos: [{a: time, b: time, info, prob, palpite ou placar, nota, destaque}]  (grade, ex.: Champions)
  veredito.titulo, veredito.rotulo_placar; rodape.texto (substitui a frase padrão do rodapé)
Caminhos de logo podem ser relativos à raiz do repositório (ex.: "nfl/escudos/pittsburgh-steelers.png"),
relativos à pasta do JSON ou absolutos. Logo ausente vira selo com a sigla na cor do time.
"""
import os
import sys
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tema_estudo  # noqa: E402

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
FT, FN = FB, FB  # títulos e números grandes (mudam com o visual da liga)
PRETO = HexColor("#111827")
EMPATE = HexColor("#9CA3AF")  # texto sobre cores claras de time; não muda com o tema
T = dict(tema_estudo.PADRAO)
FALHAS = []
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASES = [RAIZ]


def aplica_tema(d):
    """Troca cores e fontes do módulo pelas do visual da liga (scripts/tema_estudo.py)."""
    global T, F, FB, FT, FN, ESCURO, CINZA_TEXTO, BLOCO, CINZA_CLARO, CINZA_SUAVE, EMPATE
    T = tema_estudo.tema(d)
    F, FB, FT, FN = T["F"], T["FB"], T["FT"], T["FN"]
    ESCURO, CINZA_TEXTO, BLOCO = HexColor(T["texto"]), HexColor(T["texto2"]), HexColor(T["cartao"])
    CINZA_CLARO, CINZA_SUAVE = HexColor(T["vazio"]), HexColor(T["neutro"])
    EMPATE = HexColor(T["empate"])
    return T


def luz(v):
    try:
        h = HexColor(v)
        return 0.299 * h.red + 0.587 * h.green + 0.114 * h.blue
    except Exception:
        return 0.5


def cor_time(t, chave="cor", padrao="#111827"):
    """Cor do time; no fundo escuro (Champions), troca por cor2 ou branco quando a cor some no fundo."""
    v = t.get(chave) or padrao
    if T.get("escuro_pagina") and luz(v) < 0.33:
        v2 = t.get("cor2", "")
        return hx(v2) if v2 and luz(v2) >= 0.33 else HexColor("#FFFFFF")
    return hx(v)


def hx(v, p="#111827"):
    try:
        return HexColor(v)
    except Exception:
        return HexColor(p)


def clara(v):
    """True se a cor for clara (texto branco por cima fica ilegível)."""
    try:
        h = HexColor(v)
        return 0.299 * h.red + 0.587 * h.green + 0.114 * h.blue > 0.72
    except Exception:
        return False


def cor_texto(t):
    """Cor para escrever a sigla do time sobre o fundo dos cartões."""
    if T.get("escuro_pagina"):
        return cor_time(t)
    return hx(t.get("cor2", "#111827")) if clara(t.get("cor", "")) else hx(t.get("cor", "#111827"))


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


def escreve(c, x, y, t, f=None, s=9, w=None, cor=None, ent=None, lim=40):
    f = f or F
    cor = cor if cor is not None else ESCURO
    ent = ent or s * 1.35
    w = w or (W - 2 * M)
    linhas = quebra(t, f, s, w)
    if not f.startswith("Helvetica"):
        # fonte da liga mais larga: diminui um pouco a letra para ocupar as mesmas linhas do visual padrão
        ref = len(quebra(t, "Helvetica-Bold" if f == FB else "Helvetica", s, w))
        s0 = s
        while len(linhas) > ref and s > s0 * 0.86:
            s -= 0.25
            linhas = quebra(t, f, s, w)
    c.setFont(f, s)
    c.setFillColor(cor)
    for ln in linhas:
        y -= ent
        if y < lim:
            FALHAS.append(f"texto não cabe: '{str(t)[:40]}...'")
            return y
        c.drawString(x, y, ln)
    return y


def titulo(c, x, y, t, cor_barra):
    y -= 17
    c.setFillColor(hx(T["tit_barra"]) if T.get("tit_barra") else cor_barra)
    if T.get("tit_inclinado"):
        p = c.beginPath()
        p.moveTo(x, y - 2); p.lineTo(x + 7, y - 2); p.lineTo(x + 10, y + 11); p.lineTo(x + 3, y + 11); p.close()
        c.drawPath(p, fill=1, stroke=0)
        x += 4
    else:
        c.rect(x, y - 2, 3, 13, fill=1, stroke=0)
    c.setFont(FT, 13 if FT != FB else 12)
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
    circulo = circulo or bool(T.get("escuro_pagina"))  # no fundo escuro, logo escuro some sem o círculo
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


def barra_prob(c, x, y, w, h, probs, cores, rotulos, s=11):
    """Barra de probabilidade com 2 ou 3 faixas (a 3ª do meio é o empate)."""
    total = float(sum(probs)) or 1.0
    c.setFillColor(cores[-1])
    c.roundRect(x, y, w, h, min(6, h / 2), fill=1, stroke=0)
    c.setFillColor(cores[0])
    wa = w * probs[0] / total
    c.roundRect(x, y, wa, h, min(6, h / 2), fill=1, stroke=0)
    c.rect(x + wa - 6, y, 6, h, fill=1, stroke=0)
    if len(probs) == 3:
        we = w * probs[1] / total
        c.setFillColor(EMPATE)
        c.rect(x + wa, y, we, h, fill=1, stroke=0)
    if s:
        c.setFont(FB, s)
        ty = y + (h - s * 0.72) / 2
        c.setFillColor(PRETO if clara("#" + cores[0].hexval()[2:]) else white)
        c.drawString(x + 8, ty, f"{rotulos[0]}  {probs[0]}%")
        c.setFillColor(PRETO if clara("#" + cores[-1].hexval()[2:]) else white)
        c.drawRightString(x + w - 8, ty, f"{probs[-1]}%  {rotulos[-1]}")
        c.setFillColor(white)
        if len(probs) == 3 and w * probs[1] / total > stringWidth(f"Empate {probs[1]}%", FB, s) + 6:
            c.drawCentredString(x + wa + w * probs[1] / total / 2, ty, f"Empate {probs[1]}%")


def cartao_jogo(c, x, top, w, h, j, destaque_cor):
    """Cartão de um jogo na grade: escudos, siglas, placar ou palpite, info, barra e nota."""
    a, b = j.get("a", {}), j.get("b", {})
    dest = j.get("destaque")
    c.setFillColor(BLOCO)
    c.roundRect(x, top - h, w, h, 6, fill=1, stroke=0)
    if dest:
        c.setStrokeColor(destaque_cor)
        c.setLineWidth(2)
        c.roundRect(x, top - h, w, h, 6, fill=0, stroke=1)
        c.setFillColor(destaque_cor)
        c.roundRect(x + w / 2 - 42, top - 7, 84, 13, 4, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont(FB, 7.5)
        c.drawCentredString(x + w / 2, top - 3, "JOGO DO DIA")
    tam = 30 if dest else 24
    yl = top - 8 - tam / 2 - (4 if dest else 0)
    selo(c, a, x + 8 + tam / 2, yl, tam)
    selo(c, b, x + w - 8 - tam / 2, yl, tam)
    c.setFont(FB, 11 if dest else 10)
    c.setFillColor(cor_texto(a))
    c.drawString(x + 14 + tam, yl - 4, a.get("sigla", ""))
    c.setFillColor(cor_texto(b))
    c.drawRightString(x + w - 14 - tam, yl - 4, b.get("sigla", ""))
    centro = j.get("placar") or j.get("palpite") or ""
    c.setFillColor(ESCURO)
    c.setFont(FN, 15 if dest else 13)
    c.drawCentredString(x + w / 2, yl - 2, centro)
    c.setFont(FB, 6.5)
    c.setFillColor(CINZA_TEXTO)
    c.drawCentredString(x + w / 2, yl - 11, "PLACAR" if j.get("placar") else ("PALPITE" if centro else ""))
    # forma (últimos 5) em bolinhas pequenas, embaixo da sigla de cada time
    r_b, passo = (4.2, 10) if dest else (3.6, 8.5)
    for t, lado in ((a, 1), (b, -1)):
        forma = [r for r in (t.get("forma") or []) if r in ("V", "E", "D")][-5:]
        if not forma:
            continue
        if lado == 1:
            x0 = x + 14 + tam + r_b
            xs = [x0 + k * passo for k in range(len(forma))]
        else:
            x0 = x + w - 14 - tam - r_b
            xs = [x0 - (len(forma) - 1 - k) * passo for k in range(len(forma))]
        for cx, r in zip(xs, forma):
            c.setFillColor({"V": VERDE, "D": VERMELHO}.get(r, AMARELO))
            c.circle(cx, yl - 13, r_b, fill=1, stroke=0)
            c.setFillColor(white)
            c.setFont(FB, 5 if dest else 4.5)
            c.drawCentredString(cx, yl - 14.6, r)
    c.setFillColor(CINZA_TEXTO)
    yy = top - tam - 16 - (4 if dest else 0)
    if j.get("info"):
        c.setFont(F, 7.5)
        c.drawCentredString(x + w / 2, yy, j["info"])
        yy -= 4
    if j.get("prob"):
        yy -= 11
        barra_prob(c, x + 8, yy, w - 16, 10, j["prob"],
                   [cor_time(a), cor_time(b, padrao="#6B7280")],
                   [a.get("sigla", ""), b.get("sigla", "")], s=6.5)
    if j.get("nota"):
        escreve(c, x + 8, yy - 1, j["nota"], s=7.5, w=w - 16, cor=CINZA_TEXTO, ent=9.5, lim=top - h + 2)


VERDE_CAMPO, VERDE_CAMPO2 = HexColor("#2E7D32"), HexColor("#388E3C")


def linhas_formacao(esc):
    """Divide os 11 nomes pelas linhas da formação ("4-2-3-1" -> [1, 4, 2, 3, 1])."""
    try:
        partes = [int(p) for p in str(esc.get("formacao", "")).replace(" ", "").split("-") if p]
    except ValueError:
        FALHAS.append(f"formação inválida no campinho: {esc.get('formacao')}")
        return []
    nomes = list(esc.get("jogadores", []))
    if not partes or sum(partes) + 1 != len(nomes):
        FALHAS.append(f"campinho: a formação {esc.get('formacao')} pede {sum(partes) + 1} nomes e vieram {len(nomes)}")
        return []
    out, i = [], 1
    out.append(nomes[:1])
    for n in partes:
        out.append(nomes[i:i + n])
        i += n
    return out


def campinho(c, d, y, ta, tb, cdest):
    """Campo de futebol com as prováveis escalações. O time principal fica à esquerda e ataca para a direita."""
    cp = d["campinho"]
    LW = W - 2 * M
    escs = (cp.get("escalacoes", []) + [{}, {}])[:2]
    principal = str(cp.get("principal") or d.get("tipo", "")).upper()
    pares = [(ta, escs[0]), (tb, escs[1])]
    if tb.get("sigla", "").upper() == principal:
        pares.reverse()
    y = titulo(c, M, y, cp.get("titulo", "PROVÁVEIS ESCALAÇÕES").upper(), cdest)
    # técnicos e formações no topo
    y -= 4
    meia = (LW - 10) / 2
    for i, (t, e) in enumerate(pares):
        x0 = M + i * (meia + 10)
        c.setFillColor(hx(t.get("cor", "#111827")))
        c.roundRect(x0, y - 18, meia, 18, 4, fill=1, stroke=0)
        c.setFillColor(PRETO if clara(t.get("cor", "")) else white)
        txt = f"{t.get('sigla', '')}  {e.get('formacao', '')}  •  Técnico: {e.get('tecnico', 'a confirmar')}"
        s = 9
        while stringWidth(txt, FB, s) > meia - 16 and s > 7:
            s -= 0.5
        c.setFont(FB, s)
        if i == 0:
            c.drawString(x0 + 8, y - 12.5, txt)
        else:
            c.drawRightString(x0 + meia - 8, y - 12.5, txt)
    y -= 24
    # campo
    ch = float(cp.get("altura", 178))
    cx0, cy0 = M, y - ch
    faixas = 12
    for k in range(faixas):
        c.setFillColor(VERDE_CAMPO if k % 2 == 0 else VERDE_CAMPO2)
        c.rect(cx0 + k * LW / faixas, cy0, LW / faixas, ch, fill=1, stroke=0)
    c.setStrokeColor(white)
    c.setLineWidth(1.1)
    c.rect(cx0 + 6, cy0 + 6, LW - 12, ch - 12, fill=0, stroke=1)
    xm, ym = W / 2, cy0 + ch / 2
    c.line(xm, cy0 + 6, xm, cy0 + ch - 6)
    c.circle(xm, ym, ch * 0.15, fill=0, stroke=1)
    c.setFillColor(white)
    c.circle(xm, ym, 1.6, fill=1, stroke=0)
    comp = LW - 12
    alt_util = ch - 12
    ga_p, ga_w = comp * 16.5 / 105, alt_util * 40.3 / 68
    pa_p, pa_w = comp * 5.5 / 105, alt_util * 18.3 / 68
    gol_w = alt_util * 7.32 / 68
    for lado in (0, 1):
        xl = cx0 + 6 if lado == 0 else cx0 + LW - 6
        sg = 1 if lado == 0 else -1
        c.rect(min(xl, xl + sg * ga_p), ym - ga_w / 2, ga_p, ga_w, fill=0, stroke=1)
        c.rect(min(xl, xl + sg * pa_p), ym - pa_w / 2, pa_p, pa_w, fill=0, stroke=1)
        c.rect(min(xl, xl - sg * 5), ym - gol_w / 2, 5, gol_w, fill=0, stroke=1)
        c.circle(xl + sg * comp * 11 / 105, ym, 1.4, fill=1, stroke=0)
    # jogadores: primeiro as bolinhas, depois os nomes, sem sobrepor nada
    ocupados, nomes = [], []
    for lado, (t, e) in enumerate(pares):
        linhas = linhas_formacao(e)
        if not linhas:
            continue
        n = len(linhas)
        x_gol = cx0 + 20
        x_ini = cx0 + 6 + ga_p * 0.9
        x_fim = xm - 26
        passo = (x_fim - x_ini) / max(n - 2, 1)
        xs = [x_gol] + [x_ini + k * passo for k in range(n - 1)]
        if lado == 1:
            xs = [W - x for x in xs]
        for k, grupo in enumerate(linhas):
            m = len(grupo)
            for j, nome in enumerate(grupo):
                frac = (j + 0.5) / m
                # o lado direito do time que ataca para a direita fica embaixo
                py = cy0 + 6 + alt_util * (frac if lado == 0 else 1 - frac)
                px = xs[k]
                c.setFillColor(hx(t.get("cor", "#111827")))
                c.setStrokeColor(hx(t.get("cor2", "#FFFFFF")))
                c.setLineWidth(1.5)
                c.circle(px, py, 6.5, fill=1, stroke=1)
                ocupados.append((px - 7, py - 7, px + 7, py + 7))
                nomes.append((str(nome), px, py, lado))

    def livre(r):
        return all(r[2] <= o[0] or r[0] >= o[2] or r[3] <= o[1] or r[1] >= o[3] for o in ocupados)

    for nome, px, py, lado in nomes:
        feito = False
        opcoes = [nome] + ([nome.split()[-1]] if len(nome.split()) > 1 else [])
        for texto in opcoes:
            for s in (8, 7.5, 7):
                tw = stringWidth(texto, FB, s)
                cx_t = min(max(px, cx0 + 4 + tw / 2 + 2.5), cx0 + LW - 4 - tw / 2 - 2.5)
                # time da esquerda: nome embaixo da bolinha; time da direita: em cima (o outro lado se colidir)
                for ty in ((py - 16, py + 9) if lado == 0 else (py + 9, py - 16)):
                    r = (cx_t - tw / 2 - 2.5, ty - 2.2, cx_t + tw / 2 + 2.5, ty + s + 0.8)
                    if r[1] < cy0 + 1 or r[3] > cy0 + ch - 1 or not livre(r):
                        continue
                    c.setFillColor(PRETO)
                    c.setFillAlpha(0.6)
                    c.roundRect(r[0], r[1], r[2] - r[0], r[3] - r[1], 2, fill=1, stroke=0)
                    c.setFillAlpha(1)
                    c.setFillColor(white)
                    c.setFont(FB, s)
                    c.drawCentredString(cx_t, ty, texto)
                    ocupados.append(r)
                    feito = True
                    break
                if feito:
                    break
            if feito:
                break
        if not feito:
            FALHAS.append(f"campinho: o nome '{nome}' não cabe sem sobrepor (use só o sobrenome)")
    y = cy0 - 3
    nota = cp.get("nota", "Projeção da imprensa, não é a escalação oficial.")
    y = escreve(c, M, y, nota, s=7.5, cor=CINZA_TEXTO, ent=10)
    return y - 2


def fundo_pagina(c):
    if not T.get("pagina"):
        return
    c.setFillColor(hx(T["pagina"]))
    c.rect(0, 0, W, H, fill=1, stroke=0)
    if T.get("degrade"):
        a, b = T["degrade"]
        c.saveState()
        p = c.beginPath()
        p.rect(0, 0, W, H)
        c.clipPath(p, stroke=0, fill=0)
        c.radialGradient(W * 0.82, H, 520, (hx(a), hx(b), hx(T["pagina"])), (0, 0.45, 1), extend=False)
        c.restoreState()


def desenha(d, pdf):
    aplica_tema(d)
    c = tema_estudo.Tela(pdf, pagesize=A4)
    fundo_pagina(c)
    times = d.get("times", [])
    jogos = d.get("jogos", [])
    if not times and jogos:
        jd = next((j for j in jogos if j.get("destaque")), jogos[0])
        times_ref = [jd.get("a", {}), jd.get("b", {})]
    else:
        times_ref = times
    ta, tb = (times_ref + [{}, {}])[:2]
    ca, cb = cor_time(ta, padrao=d["cor"]), cor_time(tb, padrao=d["cor_destaque"])
    cdest = hx(d["cor_destaque"])
    LW = W - 2 * M

    # ---------- Cabeçalho ----------
    HC = 142
    if T.get("cab_degrade"):
        c.saveState()
        p = c.beginPath()
        p.rect(0, H - HC, W, HC)
        c.clipPath(p, stroke=0, fill=0)
        c.linearGradient(0, H, W, H, [hx(v) for v in T["cab_degrade"]], (0, 0.6, 1), extend=True)
        c.restoreState()
    else:
        c.setFillColor(hx(T["cab_fundo"]))
        c.rect(0, H - HC, W, HC, fill=1, stroke=0)
    if T.get("cab_topo"):
        c.setFillColor(hx(T["cab_topo"]))
        c.rect(0, H - T["cab_topo_alt"], W, T["cab_topo_alt"], fill=1, stroke=0)
    c.setFillColor(hx(T["cab_comp"]))
    c.setFont(FB, 10)
    c.drawString(M, H - 26, d["competicao"].upper() + (" • " + d["subtitulo"].upper() if d.get("subtitulo") else ""))
    if d.get("logo_competicao"):
        if T.get("selo_comp"):
            c.setFillColor(hx(T["selo_comp"]))
            p = c.beginPath()
            p.moveTo(W - M - 52, H); p.lineTo(W, H); p.lineTo(W, H - T["cab_topo_alt"])
            p.lineTo(W - M - 40, H - T["cab_topo_alt"]); p.close()
            c.drawPath(p, fill=1, stroke=0)
            logo(c, d["logo_competicao"], W - M - 8, H - 20, 30)
        else:
            logo(c, d["logo_competicao"], W - M - 12, H - 24, 22, circulo=True)
    # logos + nomes
    yl = H - 72 - (4 if T.get("cab_topo") else 0)
    sep = d.get("separador", "@")
    if times:
        selo(c, ta, M + 26, yl, 44)
        c.setFillColor(hx(T["cab_nome"]))
        nomes = [ta.get("nome", ""), tb.get("nome", "")]
        tam = 19 if FT == FB else 21
        while max(stringWidth(n, FT, tam) for n in nomes) > 250 and tam > 13:
            tam -= 1
        xn = M + 60
        c.setFont(FT, tam)
        c.drawString(xn, yl + 4, nomes[0])
        c.setFillColor(hx(T["cab_sep"]))
        c.setFont(FT, 11 if FT == FB else 13)
        c.drawString(xn, yl - 12, sep)
        c.setFillColor(hx(T["cab_nome"]))
        c.setFont(FT, tam)
        sep_w = stringWidth(sep, FT, 11 if FT == FB else 13) + 6
        c.drawString(xn + sep_w, yl - 14, nomes[1])
        xb = xn + sep_w + stringWidth(nomes[1], FT, tam) + 34
        xb = max(xb, xn + stringWidth(nomes[0], FT, tam) + 34)
        selo(c, tb, min(xb, W - 190), yl, 44)
    else:
        c.setFillColor(hx(T["cab_nome"]))
        tam = 24 if FT == FB else 26
        while stringWidth(d["titulo"], FT, tam) > W - 2 * M - 150 and tam > 14:
            tam -= 1
        c.setFont(FT, tam)
        c.drawString(M, yl - 6, d["titulo"])
    c.setFont(F, 9.5)
    c.setFillColor(hx(T["cab_sub"]))
    c.drawString(M, H - 112 - (2 if T.get("cab_topo") else 0), d.get("local", ""))
    c.drawString(M, H - 126 - (2 if T.get("cab_topo") else 0), "Onde assistir: " + d.get("canais", "a confirmar"))
    # selo de horário
    yc, alt_selo = (H - 128, 72) if not T.get("cab_topo") else (H - 130, 80)
    c.setFillColor(hx(T["selo_fundo"]))
    c.roundRect(W - 150, yc, 120, alt_selo, 8, fill=1, stroke=0)
    yc += (alt_selo - 72) / 2
    c.setFillColor(hx(T["selo_txt"]))
    c.setFont(FN, 24 if FN == FB else 28)
    c.drawCentredString(W - 90, yc + 36, d["horario_brt"])
    c.setFont(FB, 8)
    c.drawCentredString(W - 90, yc + 22, "HORÁRIO DE BRASÍLIA")
    c.setFont(F, 8)
    c.drawCentredString(W - 90, yc + 10, d["data"])
    # faixa
    c.setFillColor(hx(T["faixa1"]) if T.get("faixa1") else hx(d["cor"]))
    c.rect(0, H - HC - 5, W, 5, fill=1, stroke=0)
    c.setFillColor(hx(T["faixa2"]) if T.get("faixa2") else cdest)
    c.rect(0, H - HC - 9, W, 4, fill=1, stroke=0)

    y = H - HC - 14
    # ---------- Panorama ----------
    pan = d.get("panorama", {})
    if pan:
        y = titulo(c, M, y, "PANORAMA", cdest)
        probs = pan.get("prob")
        if probs and len(probs) in (2, 3):
            y -= 28
            rot = pan.get("rotulos", [ta.get("sigla", ""), tb.get("sigla", "")])
            barra_prob(c, M, y, LW, 24, probs, [ca, cb], [rot[0], rot[-1]])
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
        serie = d.get("serie")
        if serie:
            y -= 4
            c.setFillColor(BLOCO)
            c.roundRect(M, y - 40, LW, 40, 6, fill=1, stroke=0)
            n = int(serie.get("para_vencer", 4))
            for i, (t, v) in enumerate(((ta, serie.get("a", 0)), (tb, serie.get("b", 0)))):
                lado = 1 if i == 0 else -1
                x_logo = M + 20 if i == 0 else W - M - 20
                logo(c, t.get("logo"), x_logo, y - 20, 22)
                for k in range(n):
                    cx = (M + 50 + k * 22) if i == 0 else (W - M - 50 - k * 22)
                    c.setFillColor(cor_time(t) if k < int(v) else CINZA_CLARO)
                    c.circle(cx, y - 20, 8, fill=1, stroke=0)
            c.setFillColor(ESCURO)
            c.setFont(FN, 18)
            c.drawCentredString(W / 2, y - 22, f"{serie.get('a', 0)}  x  {serie.get('b', 0)}")
            c.setFont(FB, 7.5)
            c.setFillColor(CINZA_TEXTO)
            c.drawCentredString(W / 2, y - 34, serie.get("titulo", "SÉRIE").upper())
            y -= 42
        if pan.get("situacao"):
            y = escreve(c, M, y, pan["situacao"], s=8.5, cor=CINZA_TEXTO)
        y -= 4

    # ---------- Duelo de QBs ----------
    qbs = d.get("qbs") or d.get("duelo")
    cont = d.get("conteudo", {})
    if jogos:
        y = titulo(c, M, y, cont.get("titulo", "JOGOS").upper(), cdest)
        y -= 4
        destaques = [j for j in jogos if j.get("destaque")]
        outros = [j for j in jogos if not j.get("destaque")]
        for j in destaques[:1]:
            y -= 6
            alt_d = 86 if j.get("nota") else 74
            cartao_jogo(c, M, y, LW, alt_d, j, cdest)
            y -= alt_d + 8
        cw = (LW - 10) / 2
        alt = 62 if any(j.get("nota") for j in outros) else 54
        for k, j in enumerate(outros):
            x0 = M + (k % 2) * (cw + 10)
            cartao_jogo(c, x0, y, cw, alt, j, cdest)
            if k % 2 == 1 or k == len(outros) - 1:
                y -= alt + 8
        if cont.get("texto"):
            y = escreve(c, M, y, cont["texto"], s=8.5, cor=CINZA_TEXTO)
    elif qbs:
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
            escreve(c, x0 + 50, y - 37, q.get("detalhe", ""), s=8, w=colw - 58, cor=HexColor("#E5E7EB"), lim=y - alt - 4)
        y -= alt + 10
        if cont.get("texto"):
            y = escreve(c, M, y, cont["texto"], s=8.5, cor=CINZA_TEXTO)
    elif cont.get("texto"):
        y = titulo(c, M, y, cont.get("titulo", "CONTEÚDO PRINCIPAL").upper(), cdest)
        y = escreve(c, M, y, cont["texto"], s=8.5, cor=CINZA_TEXTO)

    # ---------- Campinho (futebol) ----------
    if d.get("campinho") and times:
        y = campinho(c, d, y, ta, tb, cdest)

    # ---------- Titulares ----------
    tit = None if d.get("campinho") else d.get("titulares")
    if tit:
        y = titulo(c, M, y, tit.get("titulo", "PROVÁVEIS TITULARES").upper(), cdest)
        colw = (LW - 10) / 2
        fim = y
        for i, (t, nomes) in enumerate(((ta, tit.get("a", [])), (tb, tit.get("b", [])))):
            x0 = M + i * (colw + 10)
            c.setFillColor(hx(t.get("cor", "#111827")))
            c.roundRect(x0, y - 20, colw, 16, 4, fill=1, stroke=0)
            c.setFillColor(PRETO if clara(t.get("cor", "")) else white)
            c.setFont(FB, 9)
            c.drawString(x0 + 8, y - 15, t.get("nome", t.get("sigla", "")))
            fim = min(fim, escreve(c, x0 + 4, y - 20, " • ".join(nomes[:5]), s=8.5, w=colw - 8, cor=ESCURO))
        y = fim - 1

    # ---------- Comparação ----------
    comp = d.get("comparacao")
    if comp:
        y = titulo(c, M, y - 2, d.get("comparacao_titulo", "TEMPORADA LADO A LADO"), cdest)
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
    if dm and chave:
        topo = y
        meia = (LW - 20) / 2
        ye = titulo(c, M, topo, "DEPARTAMENTO MÉDICO", cdest)
        for ln in dm:
            ye = escreve(c, M, ye, "• " + ln, s=8.5, w=meia) - 2
        yd = titulo(c, M + meia + 20, topo, "A CHAVE", cdest)
        yd = escreve(c, M + meia + 20, yd, chave, s=8.5, w=meia)
        y = min(ye, yd) - 2
    elif dm:
        y = titulo(c, M, y, "DEPARTAMENTO MÉDICO", cdest)
        for ln in dm:
            y = escreve(c, M, y, "• " + ln, s=8.5) - 2
    elif chave:
        y = titulo(c, M, y, "A CHAVE", cdest)
        y = escreve(c, M, y, chave, s=8.5) - 2

    # ---------- De olho ----------
    de_olho = d.get("de_olho", [])[:3]
    if de_olho:
        y = titulo(c, M, y, "DE OLHO NELES", cdest)
        cw = (LW - 20) / 3
        alt = 56
        top = y - 4
        sig = {t.get("sigla"): t for t in times_ref}
        for j in jogos:
            for lado in ("a", "b"):
                sig.setdefault(j.get(lado, {}).get("sigla"), j.get(lado, {}))
        for i, j in enumerate(de_olho):
            x0 = M + i * (cw + 10)
            t = sig.get(str(j.get("time", "")).split(" ")[0], {})
            c.setFillColor(BLOCO)
            c.roundRect(x0, top - alt, cw, alt, 6, fill=1, stroke=0)
            c.setFillColor(cor_time(t, padrao=d["cor_destaque"]))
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
        pl = ver.get("placar", {})
        if alt < (80 if pl else 52):
            FALHAS.append("veredito não cabe na página")
        alt = min(alt, 150)
        yb = y - alt
        c.setFillColor(hx(T["ver_fundo"]))
        if T.get("ver_borda"):
            c.setStrokeColor(hx(T["ver_borda"]))
            c.setLineWidth(1.2)
        c.roundRect(M, yb, LW, alt, 8, fill=1, stroke=1 if T.get("ver_borda") else 0)
        c.setFillColor(hx(T["ver_tit"]))
        c.setFont(FT, 11 if FT == FB else 13)
        c.drawString(M + 14, y - 18, ver.get("titulo", "VEREDITO DO COMENTARISTA").upper())
        escreve(c, M + 14, y - 22, ver.get("texto", ""), s=9, w=LW - 28, cor=hx(T["ver_txt"]), lim=yb + (44 if pl else 6))
        rot = ver.get("rotulos", [ta.get("sigla", "A"), tb.get("sigla", "B")])
        if pl:
            bw, bh, yc = 190, 30, yb + 10
            for i, (t, k) in enumerate(((ta, "A"), (tb, "B"))):
                x0 = M + 14 if i == 0 else W - M - 14 - bw
                fundo = t.get("cor", d["cor"] if i == 0 else d["cor_destaque"])
                c.setFillColor(hx(fundo))
                c.setStrokeColor(hx(t.get("cor2", "#FFFFFF")))
                c.setLineWidth(1.5)
                c.roundRect(x0, yc, bw, bh, 6, fill=1, stroke=1)
                logo(c, t.get("logo"), x0 + 22, yc + bh / 2, 22, circulo=True)
                c.setFillColor(PRETO if clara(fundo) else white)
                c.setFont(FB, 12)
                c.drawString(x0 + 42, yc + 10.5, rot[i])
                c.setFont(FN, 22)
                c.drawRightString(x0 + bw - 14, yc + 7, str(pl.get(k, "")))
            c.setFillColor(hx(T["ver_tit"]))
            c.setFont(FB, 9)
            c.drawCentredString(W / 2, yb + 29, ver.get("rotulo_placar", "PALPITE"))
            c.setFillColor(hx(T["ver_txt"]))
            c.setFont(F, 8)
            if ver.get("extra"):
                c.drawCentredString(W / 2, yb + 17, ver["extra"])

    rod = d["rodape"]
    tr = rod.get("texto") or f"Informações apuradas em {rod.get('data_apuracao', d['data'])}, às {rod.get('hora','')} (Brasília), antes do início."
    if rod.get("fontes"):
        tr += " Fontes: " + "; ".join(rod["fontes"]) + "."
    escreve(c, M, 56, tr, s=7, cor=CINZA_TEXTO, lim=12, ent=9.5)
    c.showPage()
    c.save()
