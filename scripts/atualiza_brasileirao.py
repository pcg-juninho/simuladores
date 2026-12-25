#!/usr/bin/env python3
"""Atualiza o simulador do Brasileirão Série A 2027 (pasta brasileirao/) — criado em 14/12/2026.

Roda no GitHub Actions (.github/workflows/atualiza-brasileirao.yml) e no computador:

    FOOTBALL_DATA_TOKEN=sua_chave python3 scripts/atualiza_brasileirao.py

O que faz:
1. Busca no football-data.org (competição BSA, temporada 2027) a tabela de jogos: rodada, data e horário de cada
   jogo. Enquanto a tabela de 2027 não estiver publicada lá, não faz nada (a página mostra que está aguardando).
2. Jogos encerrados: confere o placar também na ESPN; só entra quando as duas fontes concordam (com uma fonte só,
   entra como PROVISÓRIO na simulação e vira definitivo depois de 6 horas, como nos outros simuladores).
3. Recalcula classificação, mandante, visitante e últimos 10 jogos (completados com os 10 jogos de referência de
   2026 enquanto o time tem menos de 10 jogos).
4. Busca as cotações 1X2 dos jogos dos próximos 7 dias (DraftKings, via ESPN), quando houver.
5. Roda brasileirao/simula.py e copia a página nova para brasileirao/index.html.

Nomes diferentes nas fontes: acrescente em scripts/apelidos_brasileirao.json.
Para testar sem a API: --arquivo resposta.json (formato do football-data.org) e --amostras-espn PASTA.
"""
import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atualiza_champions as AC  # noqa: E402  (busca na ESPN, identificação de nomes e cotações)
from conferencia import alerta, decide  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "brasileirao")
DADOS = os.path.join(PASTA, "dados.json")
APELIDOS = os.path.join(RAIZ, "scripts", "apelidos_brasileirao.json")
TEMPORADA = 2027
URL = f"https://api.football-data.org/v4/competitions/BSA/matches?season={TEMPORADA}"
BRT = timezone(timedelta(hours=-3))
AC.ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/bra.1/scoreboard?dates={dia}"
AC.ESPN_ODDS = "https://sports.core.api.espn.com/v2/sports/soccer/leagues/bra.1/events/{ev}/competitions/{comp}/odds"


def identifica(t, clubes, apelidos):
    for k in ("name", "shortName", "tla"):
        n = t.get(k)
        if n and n in apelidos and apelidos[n] in clubes:
            return apelidos[n]
        if n in clubes:
            return n
    return AC.identifica(t, clubes, apelidos)


def recalcula(d, resultados):
    """classificacao, casa, fora e ultimos10 (completado com a base) a partir dos resultados reais."""
    clubes = sorted(d["clubes"])
    z = lambda: dict(P=0, J=0, V=0, GP=0, GC=0)
    cl = {c: z() for c in clubes}; casa = {c: z() for c in clubes}; fora = {c: z() for c in clubes}
    seq = {c: [] for c in clubes}
    ordem = sorted(resultados, key=lambda r: (r.get("inicio") or "", r["rodada"]))
    for r in ordem:
        for t, gp, gc, blk in ((r["mandante"], r["gm"], r["gv"], casa), (r["visitante"], r["gv"], r["gm"], fora)):
            p = 3 if gp > gc else 1 if gp == gc else 0
            for b in (cl[t], blk[t]):
                b["P"] += p; b["J"] += 1; b["V"] += p == 3; b["GP"] += gp; b["GC"] += gc
            seq[t].append((p, gp, gc))
    u10 = {}
    for c in clubes:
        ult = seq[c][-10:]; falta = 10 - len(ult); b = d["base"][c]; jb = max(b["J"], 1)
        u10[c] = dict(P=round(sum(x[0] for x in ult) + falta * b["P"] / jb, 2),
                      GP=round(sum(x[1] for x in ult) + falta * b["GP"] / jb, 2),
                      GC=round(sum(x[2] for x in ult) + falta * b["GC"] / jb, 2))
    return cl, casa, fora, u10


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arquivo", help="usar um JSON salvo no lugar da API (teste)")
    ap.add_argument("--amostras-espn", help="pasta com ucl_AAAAMMDD.json e odds_ID.json no lugar da ESPN (teste)")
    ap.add_argument("--sorteios", default=None)
    a = ap.parse_args()

    d = json.load(open(DADOS, encoding="utf-8"))
    if d.get("encerrado"):
        print("Brasileirão encerrado: nada a atualizar.")
        return
    if a.arquivo:
        api = json.load(open(a.arquivo, encoding="utf-8"))
    else:
        token = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()
        if not token:
            sys.exit("ERRO: falta o segredo FOOTBALL_DATA_TOKEN.")
        try:
            req = urllib.request.Request(URL, headers={"X-Auth-Token": token})
            with urllib.request.urlopen(req, timeout=60) as r:
                api = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                print(f"Temporada {TEMPORADA} ainda não existe no football-data.org ({e.code}). Nada a fazer.")
                return
            raise
    clubes = set(d["clubes"]); apelidos = json.load(open(APELIDOS, encoding="utf-8"))
    agora = datetime.fromisoformat(os.environ["AGORA_TESTE"]) if os.environ.get("AGORA_TESTE") else datetime.now(BRT)
    estado_antes = json.dumps(d.get("conferencia", {}), sort_keys=True)
    antes = json.dumps([d.get("jogos_restantes"), d.get("provisorios", [])], sort_keys=True, ensure_ascii=False)

    jogos, desconhecidos = {}, set()
    for m in api.get("matches", []):
        if not (m.get("homeTeam") or {}).get("name") or not (m.get("awayTeam") or {}).get("name"):
            continue
        h = identifica(m["homeTeam"], clubes, apelidos); v = identifica(m["awayTeam"], clubes, apelidos)
        if h is None or v is None:
            desconhecidos.update(t["name"] for t, x in ((m["homeTeam"], h), (m["awayTeam"], v)) if x is None)
            continue
        q = datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00")).astimezone(BRT) if m.get("utcDate") else None
        ft = (m.get("score") or {}).get("fullTime") or {}
        fin = m.get("status") == "FINISHED" and ft.get("home") is not None and ft.get("away") is not None
        jogos[(h, v)] = dict(rodada=m.get("matchday") or 0, mandante=h, visitante=v,
                             data=f"{q:%d/%m/%Y}" if q else "", inicio=f"{q:%Y-%m-%dT%H:%M}" if q else "",
                             adiado=m.get("status") in ("POSTPONED", "SUSPENDED"),
                             fd=(int(ft["home"]), int(ft["away"])) if fin else None)
    if desconhecidos:
        alerta("Brasileirão: times que não reconheci (adicione em scripts/apelidos_brasileirao.json): "
               + ", ".join(sorted(desconhecidos)))
    if not jogos:
        print(f"Tabela de {TEMPORADA} ainda não publicada no football-data.org. Nada a fazer.")
        return
    if len(jogos) != 380:
        print(f"AVISO: {len(jogos)} jogos na tabela (esperado 380).")

    feitos = {(r["mandante"], r["visitante"]) for r in d.get("resultados", [])}
    pend = {k: j for k, j in jogos.items() if k not in feitos}
    passados = {k: j for k, j in pend.items() if j["data"] and datetime.strptime(j["data"], "%d/%m/%Y").date() <= agora.date()}
    es = AC.resultados_espn(passados, clubes, apelidos, agora, a.amostras_espn, set()) if passados else {}
    novos, prov = [], []
    for k, j in passados.items():
        sit, placar, obs = decide(d, f"{k[0]}|{k[1]}", {"football-data.org": j["fd"], "ESPN": es.get(k)}, agora)
        if sit in ("ok", "uma_fonte", "espera"):
            r = dict(rodada=j["rodada"], data=j["data"], inicio=j["inicio"], mandante=k[0], visitante=k[1], gm=placar[0], gv=placar[1])
            if sit == "uma_fonte":
                r["conferido"] = f"uma fonte só ({obs})"
            if sit == "espera":
                r["provisorio"] = obs; prov.append(r)
            else:
                novos.append(r)
        elif sit == "conflito":
            alerta(f"Brasileirão: placares diferentes para {k[0]} x {k[1]} ({obs}); o jogo ficou de fora até conferir.")
    for r in novos:
        pend.pop((r["mandante"], r["visitante"]))
        print(f"+ R{r['rodada']} {r['data']}: {r['mandante']} {r['gm']} x {r['gv']} {r['visitante']}"
              + (f" [{r['conferido']}]" if r.get("conferido") else " [conferido em 2 fontes]"))
    d.setdefault("resultados", []).extend(novos)
    d["provisorios"] = prov
    d["jogos_restantes"] = sorted(({k_: j[k_] for k_ in ("rodada", "mandante", "visitante", "data", "inicio")}
                                   | ({"adiado": True} if j["adiado"] else {}) for j in pend.values()),
                                  key=lambda j: (j["rodada"], j["inicio"], j["mandante"]))
    for h in d.get("historico_previsoes", []):
        for r in novos:
            if (h["mandante"], h["visitante"]) == (r["mandante"], r["visitante"]) and not h.get("placar"):
                h["placar"] = f"{r['gm']}x{r['gv']}"

    chaves_prov = {(r["mandante"], r["visitante"]) for r in prov}
    futuros = {k: dict(j, rodada=j["rodada"]) for k, j in pend.items() if k not in chaves_prov}
    mudou_linha = AC.grava_linhas(d, AC.busca_cotacoes(futuros, clubes, apelidos, agora, a.amostras_espn), futuros, agora)
    mudou = json.dumps([d.get("jogos_restantes"), prov], sort_keys=True, ensure_ascii=False) != antes
    # mudança no código ou execução manual: refaz a página mesmo sem dado novo (25/12/2026)
    if not (novos or mudou or mudou_linha or os.environ.get("GITHUB_EVENT_NAME") in ("push", "workflow_dispatch")) and os.path.exists(os.path.join(PASTA, "index.html")):
        print("Nada novo: nenhum jogo conferido; tabela, provisórios e cotações iguais.")
        if json.dumps(d.get("conferencia", {}), sort_keys=True) != estado_antes:
            json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return

    # blocos usados pelo simula.py
    def prepara(x, resultados):
        x["classificacao"], x["casa"], x["fora"], x["ultimos10"] = recalcula(x, resultados)
        n = len(resultados); rods = [r["rodada"] for r in resultados]
        completas = max([r for r in set(rods) if not any(j["rodada"] == r for j in x["jogos_restantes"])] or [0])
        x["data_base"] = f"{agora:%d/%m/%Y}"
        x["rodada_base"] = f"{completas}ª" if n else "antes da 1ª rodada"
        x["nota_base"] = (f"{n} jogos disputados, atualizados automaticamente em {agora:%d/%m/%Y}; cada placar conferido no "
                          f"football-data.org e na ESPN" if n else
                          "nenhum jogo disputado ainda: força de cada time pelos 10 jogos de referência de 2026")
        pv = [r for r in resultados if r.get("provisorio")]
        if pv:
            x["nota_base"] += "; placar provisório, aguardando a 2ª fonte: " + ", ".join(
                f"{r['mandante']} {r['gm']} x {r['gv']} {r['visitante']}" for r in pv)
        x["fonte"] = "football-data.org e ESPN (atualização automática no GitHub)"
        if not x["jogos_restantes"] and not pv:
            x["encerrado"] = True

    prepara(d, d["resultados"])
    json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if d.get("encerrado"):
        print("Último jogo conferido: Brasileirão encerrado.")
        return
    with tempfile.TemporaryDirectory() as out:
        t = copy.deepcopy(d)
        if prov:
            t["jogos_restantes"] = [j for j in t["jogos_restantes"] if (j["mandante"], j["visitante"]) not in chaves_prov]
            prepara(t, t["resultados"] + prov)
        arq = os.path.join(out, "dados.json")
        json.dump(t, open(arq, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        subprocess.run([sys.executable, os.path.join(PASTA, "simula.py"), arq, out] + ([a.sorteios] if a.sorteios else []), check=True)
        t = json.load(open(arq, encoding="utf-8"))
        d["historico_previsoes"] = t.get("historico_previsoes", [])
        json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        shutil.copy(os.path.join(out, "brasileirao_simulacao.html"), os.path.join(PASTA, "index.html"))
    print(f"Página atualizada: {len(novos)} jogo(s) novo(s), {len(prov)} provisório(s).")


if __name__ == "__main__":
    main()
