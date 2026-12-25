#!/usr/bin/env python3
"""Gera o PNG de um estudo a partir de um JSON, no layout padrão de estudos/instrucoes/comum.md.

O modelo só preenche o JSON (dados e textos curtos). O desenho fica aqui, então o layout é
sempre o mesmo e não gasta tokens com código de desenho.

    python3 scripts/render_estudo.py entrada.json saida.png

Recusa o JSON se faltar campo obrigatório, se ainda houver placeholder entre colchetes [ ]
ou se algum texto não couber na página.

Se o JSON tiver o campo "times" (jogo entre dois times) ou "jogos" (grade de jogos), usa o layout de jogo de
scripts/render_jogo.py: logos, barra de probabilidade nas cores dos times, forma em bolinhas,
cartões de quarterbacks ou destaques, barras lado a lado, caixas de linhas e placar com logos.
Se tiver "blocos" (resumão de segunda), usa scripts/render_resumao.py.
Sem nenhum desses, usa o layout simples abaixo.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

W, H = A4
MARGEM = 30
FUNDO_CABECALHO = HexColor("#111827")
DOURADO = HexColor("#F2B705")
CINZA_CLARO = HexColor("#E5E7EB")
CINZA_TEXTO = HexColor("#6B7280")
CINZA_BLOCO = HexColor("#F3F4F6")
F, FB = "Helvetica", "Helvetica-Bold"
FT = FB
TEXTO = black
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tema_estudo  # noqa: E402
OBRIGATORIOS = ["tipo", "competicao", "titulo", "horario_brt", "data", "cor", "cor_destaque", "rodape", "legenda"]
FALHAS = []


def cor(valor, padrao):
    try:
        return HexColor(valor)
    except Exception:
        return HexColor(padrao)


def quebra(texto, fonte, tamanho, largura):
    """Quebra um texto em linhas que cabem na largura dada."""
    linhas = []
    for paragrafo in str(texto).split("\n"):
        atual = ""
        for palavra in paragrafo.split():
            teste = (atual + " " + palavra).strip()
            if stringWidth(teste, fonte, tamanho) <= largura:
                atual = teste
            else:
                if atual:
                    linhas.append(atual)
                atual = palavra
        linhas.append(atual)
    return linhas


def escreve(c, x, y, texto, fonte=None, tamanho=9, largura=None, cor_texto=None, entrelinha=None, limite_y=60):
    """Escreve um bloco de texto e devolve o y final. Registra falha se passar do limite."""
    fonte = fonte or F
    cor_texto = TEXTO if cor_texto is None else cor_texto
    entrelinha = entrelinha or tamanho * 1.35
    c.setFont(fonte, tamanho)
    c.setFillColor(cor_texto)
    linhas = quebra(texto, fonte, tamanho, largura or (W - 2 * MARGEM))
    for linha in linhas:
        y -= entrelinha
        if y < limite_y:
            FALHAS.append(f"texto não cabe na página: '{str(texto)[:50]}...'")
            return y
        c.drawString(x, y, linha)
    return y


def titulo_bloco(c, x, y, texto, cor_titulo=None):
    """Desenha o título abaixo de y e devolve a linha usada (mesma convenção de escreve)."""
    y = y - 18
    c.setFont(FT, 12 if FT == FB else 13)
    c.setFillColor(TEXTO if cor_titulo is None else cor_titulo)
    c.drawString(x, y, texto)
    return y


def valida(d):
    for campo in OBRIGATORIOS:
        if not d.get(campo):
            FALHAS.append(f"campo obrigatório ausente: {campo}")
    for texto in folhas(d):
        for trecho in re.findall(r"\[[^\[\]]+\]", texto):
            FALHAS.append(f"placeholder não preenchido: {trecho}")


def folhas(obj):
    """Devolve só os textos do JSON, para o validador não confundir listas com placeholders."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from folhas(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from folhas(v)


def aplica_tema(d):
    """Cores e fontes do visual da competição (scripts/tema_estudo.py); no padrão, fica igual ao de antes."""
    global F, FB, FT, TEXTO, FUNDO_CABECALHO, DOURADO, CINZA_CLARO, CINZA_TEXTO, CINZA_BLOCO
    t = tema_estudo.tema(d)
    if t["nome"] == "padrao":
        return t
    F, FB, FT = t["F"], t["FB"], t["FT"]
    TEXTO, CINZA_TEXTO, CINZA_BLOCO = HexColor(t["texto"]), HexColor(t["texto2"]), HexColor(t["cartao"])
    return t


def desenha(d, pdf):
    t = aplica_tema(d)
    c = tema_estudo.Tela(pdf, pagesize=A4)
    cor_principal = cor(d["cor"], "#111827")
    cor_dest = cor(d["cor_destaque"], "#F2B705")

    # Cabeçalho
    c.setFillColor(HexColor(t["cab_fundo"]))
    c.rect(0, H - 130, W, 130, fill=1, stroke=0)
    if t.get("cab_topo"):
        c.setFillColor(HexColor(t["cab_topo"]))
        c.rect(0, H - 40, W, 40, fill=1, stroke=0)
    c.setFillColor(HexColor(t["cab_comp"]))
    c.setFont(FB, 10)
    c.drawString(MARGEM, H - 26, d["competicao"].upper() + (" • " + d["subtitulo"].upper() if d.get("subtitulo") else ""))
    c.setFillColor(HexColor(t["cab_nome"]))
    tamanho_titulo = 24
    while stringWidth(d["titulo"], FT, tamanho_titulo) > W - 2 * MARGEM - 150 and tamanho_titulo > 14:
        tamanho_titulo -= 1
    c.setFont(FT, tamanho_titulo)
    c.drawString(MARGEM, H - 68 if t.get("cab_topo") else H - 62, d["titulo"])
    c.setFont(F, 10)
    c.setFillColor(HexColor(t["cab_sub"]))
    c.drawString(MARGEM, H - 90 if t.get("cab_topo") else H - 84, d.get("local", ""))
    c.drawString(MARGEM, H - 105 if t.get("cab_topo") else H - 100, "Canais no Brasil: " + d.get("canais", "a confirmar"))
    c.setFillColor(HexColor(t["selo_fundo"]))
    c.roundRect(W - 150, H - 114 if t.get("cab_topo") else H - 108, 120, 56, 6, fill=1, stroke=0)
    c.setFillColor(HexColor(t["selo_txt"]))
    yselo = -6 if t.get("cab_topo") else 0
    c.setFont(t["FN"] if t["nome"] != "padrao" else FB, 14 if t["nome"] == "padrao" else 17)
    c.drawCentredString(W - 90, H - 74 + yselo, d["horario_brt"])
    c.setFont(F, 8)
    c.drawCentredString(W - 90, H - 88 + yselo, "Brasília • " + d["data"])
    if t.get("faixa1"):
        c.setFillColor(HexColor(t["faixa1"]))
        c.rect(0, H - 134, W, 4, fill=1, stroke=0)
        c.setFillColor(HexColor(t["faixa2"]))
        c.rect(0, H - 138, W, 4, fill=1, stroke=0)
    else:
        c.setFillColor(cor_dest)
        c.rect(0, H - 138, W, 8, fill=1, stroke=0)
    FUNDO_VER, TIT_VER = HexColor(t["ver_fundo"]), HexColor(t["ver_tit"])

    y = H - 170
    # Panorama
    pan = d.get("panorama")
    if pan:
        y = titulo_bloco(c, MARGEM, y, "PANORAMA")
        if pan.get("prob"):
            probs = pan["prob"]
            total = float(sum(probs)) or 1.0
            x = MARGEM
            cores = [cor_principal, HexColor("#9CA3AF"), cor_dest]
            for i, p in enumerate(probs):
                largura = (W - 2 * MARGEM) * float(p) / total
                c.setFillColor(cores[i % 3])
                c.rect(x, y - 22, largura, 12, fill=1, stroke=0)
                x += largura
            rot = pan.get("rotulos", [])
            c.setFont(FB, 9)
            c.setFillColor(TEXTO)
            if rot:
                c.drawString(MARGEM, y - 40, " • ".join(f"{r} {p}%" for r, p in zip(rot, probs)))
            y -= 46
        if pan.get("situacao"):
            y = escreve(c, MARGEM, y, pan["situacao"], tamanho=9, cor_texto=CINZA_TEXTO)
        y -= 8

    # Conteúdo principal
    cont = d.get("conteudo")
    if cont:
        y = titulo_bloco(c, MARGEM, y, cont.get("titulo", "CONTEÚDO PRINCIPAL").upper())
        if cont.get("texto"):
            y = escreve(c, MARGEM, y, cont["texto"], tamanho=9, cor_texto=CINZA_TEXTO)
        for item in cont.get("itens", []):
            y = escreve(c, MARGEM + 8, y, "• " + item, tamanho=9)
        y -= 8

    # Departamento médico e chave (duas colunas)
    dm, chave = d.get("departamento_medico", []), d.get("chave")
    if dm or chave:
        topo = y
        meia = (W - 2 * MARGEM - 20) / 2
        y_esq = titulo_bloco(c, MARGEM, topo, "DEPARTAMENTO MÉDICO")
        for linha in dm:
            y_esq = escreve(c, MARGEM, y_esq, "• " + linha, tamanho=9, largura=meia)
        y_dir = titulo_bloco(c, MARGEM + meia + 20, topo, "A CHAVE")
        if chave:
            y_dir = escreve(c, MARGEM + meia + 20, y_dir, chave, tamanho=9, largura=meia)
        y = min(y_esq, y_dir) - 8

    # De olho neles
    de_olho = d.get("de_olho", [])[:3]
    if de_olho:
        y = titulo_bloco(c, MARGEM, y, "DE OLHO NELES")
        largura_cartao = (W - 2 * MARGEM - 20) / 3
        altura = 78
        topo_cartao = y - 8
        for i, jog in enumerate(de_olho):
            x = MARGEM + i * (largura_cartao + 10)
            c.setFillColor(CINZA_BLOCO)
            c.roundRect(x, topo_cartao - altura, largura_cartao, altura, 6, fill=1, stroke=0)
            c.setFillColor(cor_dest)
            c.rect(x, topo_cartao - altura, 4, altura, fill=1, stroke=0)
            c.setFillColor(TEXTO)
            c.setFont(FB, 9)
            c.drawString(x + 10, topo_cartao - 16, str(jog.get("nome", ""))[:34])
            c.setFont(F, 8)
            c.setFillColor(CINZA_TEXTO)
            c.drawString(x + 10, topo_cartao - 28, str(jog.get("time", ""))[:40])
            escreve(c, x + 10, topo_cartao - 28, jog.get("texto", ""), tamanho=8, largura=largura_cartao - 20, cor_texto=CINZA_TEXTO, limite_y=topo_cartao - altura + 4)
        y = topo_cartao - altura - 14

    # Veredito
    ver = d.get("veredito")
    if ver:
        altura = 110
        if y - altura < 70:
            FALHAS.append("veredito não cabe na página")
        c.setFillColor(FUNDO_VER)
        c.roundRect(MARGEM, y - altura, W - 2 * MARGEM, altura, 6, fill=1, stroke=0)
        c.setFillColor(TIT_VER)
        c.setFont(FT, 11 if FT == FB else 13)
        c.drawString(MARGEM + 14, y - 20, "VEREDITO DO COMENTARISTA")
        escreve(c, MARGEM + 14, y - 22, ver.get("texto", ""), tamanho=9, largura=W - 2 * MARGEM - 28, cor_texto=white, limite_y=y - altura + 36)
        placar = ver.get("placar", {})
        rot = ver.get("rotulos", ["A", "B"])
        if placar:
            # no visual da liga, a caixa da esquerda não pode sumir no fundo do veredito
            c.setFillColor(HexColor("#3A3A44") if cor_principal.hexval() == FUNDO_VER.hexval() else cor_principal)
            c.roundRect(MARGEM + 14, y - altura + 12, 150, 22, 4, fill=1, stroke=0)
            c.setFillColor(cor_dest)
            c.roundRect(W - MARGEM - 164, y - altura + 12, 150, 22, 4, fill=1, stroke=0)
            c.setFillColor(white)
            c.setFont(FB, 10)
            c.drawCentredString(MARGEM + 89, y - altura + 19, f"{rot[0]}  {placar.get('A', '')}")
            c.drawCentredString(W - MARGEM - 89, y - altura + 19, f"{rot[1]}  {placar.get('B', '')}")
        y -= altura + 10

    # Rodapé
    rod = d["rodape"]
    texto_rodape = f"Informações apuradas em {rod.get('data_apuracao', d['data'])}, às {rod.get('hora', '')} (Brasília), antes do início."
    if rod.get("fontes"):
        texto_rodape += " Fontes: " + "; ".join(rod["fontes"]) + "."
    escreve(c, MARGEM, 58, texto_rodape, tamanho=7.5, cor_texto=CINZA_TEXTO, limite_y=20, entrelinha=10)
    c.showPage()
    c.save()


def main():
    if len(sys.argv) != 3:
        print("uso: render_estudo.py entrada.json saida.png")
        sys.exit(2)
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    valida(d)
    if FALHAS:
        print("ERRO: " + " | ".join(FALHAS))
        sys.exit(1)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "estudo.pdf")
        if d.get("blocos"):
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import render_resumao
            render_resumao.BASES.append(os.path.dirname(os.path.abspath(sys.argv[1])))
            render_resumao.desenha(d, pdf)
            FALHAS.extend(render_resumao.FALHAS)
        elif d.get("times") or d.get("jogos"):
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import render_jogo
            render_jogo.BASES.append(os.path.dirname(os.path.abspath(sys.argv[1])))
            render_jogo.desenha(d, pdf)
            FALHAS.extend(render_jogo.FALHAS)
        else:
            desenha(d, pdf)
        if FALHAS:
            print("ERRO: " + " | ".join(FALHAS))
            sys.exit(1)
        base = sys.argv[2][:-4] if sys.argv[2].endswith(".png") else sys.argv[2]
        subprocess.run(["pdftoppm", "-png", "-r", "200", "-singlefile", pdf, base], check=True)
    print("ok:", sys.argv[2])


if __name__ == "__main__":
    main()
