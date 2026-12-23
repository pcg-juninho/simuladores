#!/usr/bin/env python3
"""Gera agenda/agenda.json: os eventos dos próximos DIAS dias que pedem estudo em PNG.

Roda no GitHub Actions (duas vezes por dia). Cada evento já sai com o horário de
Brasília e com o horário em que o estudo deve ser enviado (início menos 2h, ou o
horário próprio dos resumões). O planejador diário lê esse arquivo e cria as tarefas
de envio único; nenhuma tarefa fica rodando de hora em hora.

    python3 scripts/gera_agenda.py [dias]

Fontes: placares públicos da ESPN (NFL, NBA, Champions, Brasileirão, Libertadores,
Copa do Brasil, LaLiga, seleções) e a grade oficial de sessões da F1 (OpenF1).
Quando uma fonte não responde, o script registra o aviso e segue com as outras.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAIDA = os.path.join(RAIZ, "agenda", "agenda.json")
BRT = timezone(timedelta(hours=-3))
ET = timezone(timedelta(hours=-5))  # ET no inverno; a diferença de 1h só afeta a faixa de domingo
ESPN = "https://site.api.espn.com/apis/site/v2/sports/{esporte}/{liga}/scoreboard?dates={dia}"
OPENF1 = "https://api.openf1.org/v1/sessions?year={ano}"

# Ligas da ESPN e o tipo de estudo que cada uma gera.
LIGAS_FUTEBOL = [
    "bra.1", "conmebol.libertadores", "bra.copa_do_brazil", "conmebol.sudamericana",
    "esp.1", "esp.copa_del_rey", "uefa.champions",
    "fifa.friendly", "fifa.worldq.conmebol", "conmebol.worldq", "fifa.world", "conmebol.america",
]
TIMES = {"Corinthians": "corinthians", "Barcelona": "barcelona", "Brazil": "selecao"}

ALERTAS = []


def baixa(url):
    req = urllib.request.Request(url, headers={"User-Agent": "simuladores-agenda/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def parse_iso(texto):
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


def slug(texto):
    s = re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")
    return s


def eventos_espn(esporte, liga, ini, fim):
    """Lê o placar da ESPN dia a dia (a consulta por intervalo recusa alguns campeonatos)."""
    saida, vistos = [], set()
    inicio, final = datetime.strptime(ini, "%Y%m%d"), datetime.strptime(fim, "%Y%m%d")
    while inicio <= final:
        dia = inicio.strftime("%Y%m%d")
        inicio += timedelta(days=1)
        try:
            dados = baixa(ESPN.format(esporte=esporte, liga=liga, dia=dia))
        except urllib.error.HTTPError as erro:
            if erro.code == 400:
                # slug desconhecido na ESPN: registra uma vez e não repete a consulta nos outros dias
                ALERTAS.append(f"ESPN {liga}: campeonato não encontrado (400); ajustar o nome em LIGAS_FUTEBOL")
                break
            ALERTAS.append(f"ESPN {liga} {dia}: HTTP {erro.code}")
            continue
        except (urllib.error.URLError, ValueError) as erro:
            ALERTAS.append(f"ESPN {liga} {dia}: {erro}")
            continue
        for ev in dados.get("events", []):
            if ev.get("id") in vistos:
                continue
            vistos.add(ev.get("id"))
            comp = (ev.get("competitions") or [{}])[0]
            times = {c.get("homeAway"): c.get("team", {}).get("displayName", "") for c in comp.get("competitors", [])}
            saida.append({
                "liga": liga,
                "nome": ev.get("name", ""),
                "inicio": parse_iso(ev["date"]),
                "mandante": times.get("home", ""),
                "visitante": times.get("away", ""),
                "temporada_tipo": (ev.get("season") or {}).get("type"),
                "semana": (ev.get("week") or {}).get("number"),
                "pais": ((comp.get("venue") or {}).get("address") or {}).get("country", ""),
            })
    return saida


def eventos_f1(ano):
    try:
        sessoes = baixa(OPENF1.format(ano=ano))
    except (urllib.error.URLError, ValueError) as erro:
        ALERTAS.append(f"OpenF1: {erro}")
        return []
    mapa = {"Practice 1": "f1_tl1", "Sprint": "f1_sprint", "Race": "f1_corrida"}
    saida = []
    for s in sessoes:
        tipo = mapa.get(s.get("session_name"))
        if not tipo:
            continue
        saida.append({
            "tipo": tipo,
            "inicio": parse_iso(s["date_start"]),
            "gp": s.get("meeting_name", ""),
        })
    return saida


def evento(tipo, competicao, inicio, titulo, estudo=None):
    inicio_brt = inicio.astimezone(BRT)
    estudo_brt = estudo.astimezone(BRT) if estudo else inicio_brt - timedelta(hours=2)
    return {
        "id": f"{tipo}-{inicio_brt.strftime('%Y%m%d%H%M')}-{slug(titulo)[:40]}",
        "tipo": tipo,
        "competicao": competicao,
        "titulo": titulo,
        "inicio_brt": inicio_brt.isoformat(timespec="minutes"),
        "estudo_brt": estudo_brt.isoformat(timespec="minutes"),
    }


def monta(dias):
    agora = datetime.now(BRT)
    limite = agora + timedelta(days=dias)
    ini = agora.strftime("%Y%m%d")
    fim = limite.strftime("%Y%m%d")
    eventos = []

    # NFL: prime time, internacionais e playoffs geram estudo; os demais de domingo à tarde
    # viram um resumão por faixa (13h ET e 16h ET).
    faixas = {}
    for j in eventos_espn("football", "nfl", ini, fim):
        dia_et = j["inicio"].astimezone(ET)
        prime = dia_et.weekday() in (1, 2, 3, 4, 5) or (dia_et.weekday() in (0, 6) and dia_et.hour >= 19)
        internacional = bool(j["pais"]) and j["pais"] not in ("USA", "United States")
        mata_mata = j["temporada_tipo"] == 3
        titulo = f"{j['visitante']} @ {j['mandante']}"
        if prime or internacional or mata_mata:
            rotulo = "playoffs" if mata_mata else "internacional" if internacional else "prime"
            eventos.append(evento("nfl", "NFL", j["inicio"], f"{titulo} ({rotulo})"))
        elif j["temporada_tipo"] == 2:
            faixa = "13h" if dia_et.hour < 15 else "16h"
            chave = (dia_et.date().isoformat(), faixa)
            faixas.setdefault(chave, []).append(j["inicio"])
    for (dia, faixa), inicios in faixas.items():
        primeiro = min(inicios)
        eventos.append(evento("nfl_faixa", "NFL", primeiro, f"Faixa de domingo {faixa} ET ({dia})"))

    # NBA: tudo que não é temporada regular (All-Star, play-in, playoffs e finais).
    for j in eventos_espn("basketball", "nba", ini, fim):
        if j["temporada_tipo"] != 2:
            eventos.append(evento("nba", "NBA", j["inicio"], f"{j['visitante']} @ {j['mandante']}"))

    # Futebol: Champions (estudo do dia e resumão), e jogos de Corinthians, Barcelona e Brasil.
    dias_champions = {}
    semanas_champions = {}
    for liga in LIGAS_FUTEBOL:
        for j in eventos_espn("soccer", liga, ini, fim):
            titulo = f"{j['mandante']} x {j['visitante']}"
            if liga == "uefa.champions":
                dia = j["inicio"].astimezone(BRT).date()
                dias_champions.setdefault(dia, []).append(j["inicio"])
                if j["semana"] is not None:
                    semanas_champions.setdefault(j["semana"], []).append(j["inicio"])
            for nome, tipo in TIMES.items():
                if nome in (j["mandante"], j["visitante"]):
                    comp = "Seleção" if tipo == "selecao" else liga
                    eventos.append(evento(tipo, comp, j["inicio"], titulo))
                    break

    for dia, inicios in dias_champions.items():
        eventos.append(evento("champions_dia", "UEFA Champions League", min(inicios), f"Jogos de {dia.isoformat()}"))
    for semana, inicios in semanas_champions.items():
        ultimo = max(inicios).astimezone(BRT).date()
        resumo_em = datetime(ultimo.year, ultimo.month, ultimo.day, 8, 0, tzinfo=BRT) + timedelta(days=1)
        eventos.append(evento("champions_resumao", "UEFA Champions League", resumo_em,
                              f"Resumão da rodada {semana}", estudo=resumo_em))

    # F1: TL1, largada da Sprint e largada da corrida (todos com estudo 2h antes).
    for s in eventos_f1(agora.year):
        if s["inicio"] >= agora - timedelta(hours=1) and s["inicio"] <= limite:
            nomes = {"f1_tl1": "TL1", "f1_sprint": "Sprint", "f1_corrida": "Corrida"}
            eventos.append(evento(s["tipo"], "Fórmula 1", s["inicio"], f"{s['gp']} — {nomes[s['tipo']]}"))

    # Só o que ainda não passou e cujo estudo cai na janela.
    eventos = [e for e in eventos if datetime.fromisoformat(e["inicio_brt"]) > agora]
    eventos.sort(key=lambda e: e["estudo_brt"])
    return {
        "gerado_em": agora.isoformat(timespec="minutes"),
        "janela_ate": limite.isoformat(timespec="minutes"),
        "avisos": ALERTAS,
        "eventos": eventos,
    }


def sincroniza_supabase(agenda):
    """Grava os eventos também na tabela public.eventos do Supabase (só se as variáveis existirem).

    Não substitui o JSON: o site continua lendo agenda/agenda.json. Falha aqui não derruba a geração.
    """
    url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "")
    if not url or not chave:
        print("Supabase: SUPABASE_URL/SUPABASE_SERVICE_KEY não definidas; pulando.")
        return
    linhas = []
    for e in agenda["eventos"]:
        linhas.append({
            "ext_id": e["id"],
            "tipo": e["tipo"],
            "competicao": e["competicao"],
            "descricao": e["titulo"],
            "data_hora": e["inicio_brt"],
            "estudo_envio_em": e["estudo_brt"],
            "status": "agendado",
        })
    if not linhas:
        return
    corpo = json.dumps(linhas).encode("utf-8")
    req = urllib.request.Request(
        f"{url}/rest/v1/eventos?on_conflict=ext_id",
        data=corpo,
        method="POST",
        headers={
            "apikey": chave,
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates,return=minimal",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"Supabase: {len(linhas)} eventos sincronizados (HTTP {r.status}).")
    except Exception as erro:  # não quebra o pipeline do site
        print(f"AVISO Supabase: falha ao sincronizar: {erro}")


def aplica_ajustes(agenda):
    """Corrige datas que a ESPN errou, a partir de agenda/ajustes.json (sobrevive às gerações)."""
    caminho = os.path.join(RAIZ, "agenda", "ajustes.json")
    if not os.path.exists(caminho):
        return agenda
    with open(caminho, encoding="utf-8") as f:
        ajustes = json.load(f)
    novos = []
    for e in agenda["eventos"]:
        for a in ajustes:
            if a["titulo_contem"] in e["titulo"]:
                inicio = datetime.fromisoformat(a["inicio_brt"])
                e = evento(e["tipo"], e["competicao"], inicio, e["titulo"])
                print(f"Ajuste aplicado: {e['titulo']} -> {a['inicio_brt']} ({a['motivo']})")
                break
        novos.append(e)
    agenda["eventos"] = novos
    return agenda


def aplica_extras(agenda):
    """Acrescenta eventos fixos de agenda/extras.json (pedidos avulsos, ex.: Boxing Day da Premier League).

    Cada item precisa de tipo, competicao, titulo e inicio_brt; estudo_brt é opcional (padrão: início − 2h)
    e campos a mais (ex.: "instrucoes", "jogos") passam direto para a agenda. Itens já passados são ignorados,
    então o arquivo pode ficar com eventos antigos sem atrapalhar.
    """
    caminho = os.path.join(RAIZ, "agenda", "extras.json")
    if not os.path.exists(caminho):
        return agenda
    with open(caminho, encoding="utf-8") as f:
        extras = json.load(f)
    agora = datetime.now(BRT)
    ids = {e["id"] for e in agenda["eventos"]}
    for x in extras:
        inicio = datetime.fromisoformat(x["inicio_brt"])
        if inicio <= agora:
            continue
        estudo = datetime.fromisoformat(x["estudo_brt"]) if x.get("estudo_brt") else None
        e = evento(x["tipo"], x["competicao"], inicio, x["titulo"], estudo=estudo)
        e.update({k: v for k, v in x.items() if k not in e})
        if e["id"] not in ids:
            agenda["eventos"].append(e)
            ids.add(e["id"])
            print(f"Extra incluído: {e['titulo']} ({e['inicio_brt']})")
    agenda["eventos"].sort(key=lambda e: e["estudo_brt"])
    return agenda


def main():
    dias = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    agenda = aplica_extras(aplica_ajustes(monta(dias)))
    os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(agenda, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{len(agenda['eventos'])} eventos; avisos: {len(ALERTAS)}")
    for a in ALERTAS:
        print("AVISO:", a)
    sincroniza_supabase(agenda)


if __name__ == "__main__":
    main()
