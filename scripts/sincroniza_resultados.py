"""Grava os resultados de Champions e NBA na tabela public.resultados do Supabase.

Só roda se SUPABASE_URL e SUPABASE_SERVICE_KEY existirem. Não altera os arquivos dos simuladores.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def dia_iso(texto):
    return datetime.strptime(texto, "%d/%m/%Y").date().isoformat()


def coleta():
    linhas = []
    with open(os.path.join(RAIZ, "champions", "dados.json"), encoding="utf-8") as f:
        for r in json.load(f).get("resultados", []):
            if r.get("gm") is None or r.get("gv") is None:
                continue
            linhas.append({
                "competicao": "UEFA Champions League", "data": dia_iso(r["data"]),
                "mandante": r["mandante"], "visitante": r["visitante"],
                "placar_mandante": r["gm"], "placar_visitante": r["gv"], "fonte": "champions/dados.json",
            })
    with open(os.path.join(RAIZ, "nba", "dados.json"), encoding="utf-8") as f:
        for j in json.load(f).get("jogos", []):
            if j.get("pm") is None or j.get("pv") is None:
                continue
            linhas.append({
                "competicao": "NBA", "data": dia_iso(j["data"]),
                "mandante": j["mandante"], "visitante": j["visitante"],
                "placar_mandante": j["pm"], "placar_visitante": j["pv"], "fonte": "nba/dados.json",
            })
    # NFL: nfl/resultados.json traz dd/mm sem ano; a temporada 2026 vai de setembro a janeiro de 2027.
    with open(os.path.join(RAIZ, "nfl", "resultados.json"), encoding="utf-8") as f:
        for j in json.load(f):
            dia, mes = (int(x) for x in j["data"].split("/"))
            ano = 2026 if mes >= 9 else 2027
            linhas.append({
                "competicao": "NFL", "data": f"{ano:04d}-{mes:02d}-{dia:02d}",
                "mandante": j["mandante"], "visitante": j["visitante"],
                "placar_mandante": j["pm"], "placar_visitante": j["pv"], "fonte": "nfl/resultados.json",
            })
    # Uma linha por partida: o Postgres recusa duas linhas com a mesma chave no mesmo envio.
    unicas = {}
    for l in linhas:
        unicas[(l["competicao"], l["data"], l["mandante"], l["visitante"])] = l
    return list(unicas.values())


def main():
    url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "")
    if not url or not chave:
        print("Supabase: sem variáveis; pulando resultados.")
        return
    linhas = coleta()
    if not linhas:
        print("Supabase: nenhum resultado para gravar.")
        return
    req = urllib.request.Request(
        f"{url}/rest/v1/resultados?on_conflict=competicao,data,mandante,visitante",
        data=json.dumps(linhas).encode("utf-8"), method="POST",
        headers={"apikey": chave, "Content-Type": "application/json",
                 "Prefer": "resolution=merge-duplicates,return=minimal"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"Supabase: {len(linhas)} resultados sincronizados (HTTP {r.status}).")
    except Exception as erro:
        print(f"AVISO Supabase resultados: {erro}")


if __name__ == "__main__":
    sys.exit(main())
