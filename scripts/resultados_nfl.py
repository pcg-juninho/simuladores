#!/usr/bin/env python3
"""Grava em nfl/resultados.json os jogos já disputados da temporada regular (placar da ESPN).

Serve só para a lista "Jogos do time" da primeira aba; o simulador continua usando a
campanha conferida em duas fontes do nfl/dados.json. Rebaixa as semanas 1 até a semana
atual a cada execução e só reescreve o arquivo se algo mudou.

    python3 scripts/resultados_nfl.py
"""
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "nfl")
DADOS = os.path.join(PASTA, "dados.json")
SAIDA = os.path.join(PASTA, "resultados.json")
URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?seasontype=2&week={semana}&dates={ano}"
BRT = timezone(timedelta(hours=-3))


def main():
    d = json.load(open(DADOS, encoding="utf-8"))
    m = re.search(r"(20\d\d)", d.get("competicao", ""))
    ano = m.group(1) if m else str(datetime.now(BRT).year)
    rest = [j["semana"] for j in d.get("jogos_restantes", [])]
    ate = min(rest) if rest else 18
    jogos = []
    for semana in range(1, ate + 1):
        req = urllib.request.Request(URL.format(semana=semana, ano=ano), headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            dados = json.load(r)
        for ev in dados.get("events", []):
            st = ev["status"]["type"]
            if not (st.get("completed") and st.get("name", "").startswith("STATUS_FINAL")):
                continue
            c = ev["competitions"][0]
            lado = {t["homeAway"]: t for t in c["competitors"]}
            quando = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(BRT)
            jogos.append(dict(semana=semana, data=f"{quando:%d/%m}",
                              mandante=lado["home"]["team"]["displayName"], visitante=lado["away"]["team"]["displayName"],
                              pm=int(lado["home"]["score"]), pv=int(lado["away"]["score"])))
    jogos.sort(key=lambda j: (j["semana"], j["mandante"]))
    novo = json.dumps(jogos, ensure_ascii=False, indent=0)
    if os.path.exists(SAIDA) and open(SAIDA, encoding="utf-8").read() == novo:
        print("Sem jogos novos.")
        return
    open(SAIDA, "w", encoding="utf-8").write(novo)
    print(f"{len(jogos)} jogos disputados gravados.")


if __name__ == "__main__":
    main()
