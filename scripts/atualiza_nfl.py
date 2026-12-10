#!/usr/bin/env python3
"""Atualiza o simulador da NFL (pasta nfl/) com placares e linhas de aposta.

Roda no GitHub Actions (.github/workflows/atualiza-nfl.yml) e também no computador:

    python3 scripts/atualiza_nfl.py

Fontes: placar público da ESPN (site.api.espn.com) e TheSportsDB (chave pública "123"),
sem cadastro. Cada placar só entra quando as duas fontes concordam (ver scripts/conferencia.py).
As linhas de aposta (spread) vêm do placar da ESPN, publicadas pela DraftKings.

O que faz:
1. Para cada semana que ainda tem jogo em "jogos_restantes", baixa o placar da ESPN.
2. Jogos encerrados: atualiza a campanha dos dois times (V-D-E, pontos pró e contra,
   campanha na divisão e na conferência, sequência), tira o jogo de "jogos_restantes"
   e preenche o resultado no histórico de previsões.
3. Jogos ainda por disputar com linha publicada: grava a linha em "linhas_mercado"
   (spread do mandante; negativo = mandante favorito). O simulador usa
   50% modelo + 50% linha nesses jogos.
4. Roda nfl/simula.py e copia a página nova para nfl/index.html.

Para testar sem a internet: --pasta-amostras PASTA (arquivos semana_N.json no formato da ESPN).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from conferencia import alerta, decide  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "nfl")
DADOS = os.path.join(PASTA, "dados.json")
URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?seasontype=2&week={semana}&dates={ano}"
TSDB = "https://www.thesportsdb.com/api/v1/json/123/eventsround.php?id=4391&r={semana}&s={ano}"
TSDB_FINAL = {"FT", "AOT", "AET", "OT", "Match Finished", "Final", "FT/OT"}
BRT = timezone(timedelta(hours=-3))


def baixa(semana, ano, amostras):
    if amostras:
        return json.load(open(os.path.join(amostras, f"semana_{semana}.json"), encoding="utf-8"))
    req = urllib.request.Request(URL.format(semana=semana, ano=ano), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def baixa_tsdb(semana, ano, amostras):
    if amostras:
        arq = os.path.join(amostras, f"tsdb_{semana}.json")
        return json.load(open(arq, encoding="utf-8")) if os.path.exists(arq) else {"events": None}
    req = urllib.request.Request(TSDB.format(semana=semana, ano=ano), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def spread_mandante(odds):
    """Linha do mandante a partir do bloco de odds da ESPN (negativo = mandante favorito)."""
    if not odds:
        return None, ""
    o = odds[0] or {}
    prov = (o.get("provider") or {}).get("name", "ESPN")
    det = (o.get("details") or "").strip()
    if det.upper() in ("EVEN", "PK", "PICK", "PICK'EM"):
        return 0.0, prov
    sp = o.get("spread")
    if sp is None:
        m = re.search(r"(-?\d+(?:\.\d+)?)\s*$", det)
        if not m:
            return None, prov
        sp = float(m.group(1))
    sp = abs(float(sp))
    casa_fav = (o.get("homeTeamOdds") or {}).get("favorite")
    fora_fav = (o.get("awayTeamOdds") or {}).get("favorite")
    if casa_fav is None and fora_fav is None:
        return None, prov
    if sp == 0:
        return 0.0, prov
    return (-sp if casa_fav else sp), prov


def aplica(T, mand, vis, pm, pv):
    """Atualiza a campanha dos dois times com um resultado."""
    mesmo_div = T[mand]["div"] == T[vis]["div"]
    mesma_conf = T[mand]["div"].split()[0] == T[vis]["div"].split()[0]
    for t, pp, pc in ((mand, pm, pv), (vis, pv, pm)):
        x = T[t]
        k = 0 if pp > pc else (1 if pp < pc else 2)          # 0 = vitória, 1 = derrota, 2 = empate
        x[("W", "L", "T")[k]] += 1
        x["PF"] += pp
        x["PA"] += pc
        if mesmo_div:
            x["div_rec"][k] += 1
        if mesma_conf:
            x["conf_rec"][k] += 1
        letra = "WLT"[k]
        s = x.get("strk") or ""
        x["strk"] = f"{letra}{int(s[1:]) + 1}" if s[:1] == letra and s[1:].isdigit() else f"{letra}1"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta-amostras", help="usar arquivos semana_N.json no lugar da ESPN (teste)")
    a = ap.parse_args()

    d = json.load(open(DADOS, encoding="utf-8"))
    T = d["times"]
    restantes = d.get("jogos_restantes", [])
    if not restantes:
        print("Temporada regular encerrada: nada a atualizar.")
        return
    m = re.search(r"(20\d\d)", d.get("competicao", ""))
    ano = m.group(1) if m else str(datetime.now(BRT).year)

    pend = {(j["semana"], j["visitante"], j["mandante"]): j for j in restantes}
    novos, linhas, desconhecidos = [], [], set()
    espn, tsdb = {}, {}
    estado_antes = json.dumps(d.get("conferencia", {}), sort_keys=True)
    n_semana = {}
    mudou_hora = False
    agora = datetime.fromisoformat(os.environ["AGORA_TESTE"]) if os.environ.get("AGORA_TESTE") else datetime.now(BRT)

    for semana in sorted({j["semana"] for j in restantes}):
        dados = baixa(semana, ano, a.pasta_amostras)
        n_semana[semana] = len(dados.get("events", []))
        for ev in dados.get("events", []):
            c = ev["competitions"][0]
            lado = {t["homeAway"]: t for t in c["competitors"]}
            mand = lado["home"]["team"].get("displayName")
            vis = lado["away"]["team"].get("displayName")
            for nome in (mand, vis):
                if nome not in T:
                    desconhecidos.add(nome)
            chave = (semana, vis, mand)
            if chave not in pend:
                continue
            # data e horário do jogo (Brasília), para a aba do simulador (10/12/2026)
            if ev.get("date"):
                ini = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(BRT).strftime("%Y-%m-%dT%H:%M")
                if pend[chave].get("inicio") != ini:
                    pend[chave]["inicio"] = ini
                    mudou_hora = True
            st = ev["status"]["type"]
            if st.get("completed") and st.get("name", "").startswith("STATUS_FINAL"):
                espn[chave] = (int(lado["home"]["score"]), int(lado["away"]["score"]))
            elif st.get("state") == "pre":
                sp, prov = spread_mandante(c.get("odds"))
                if sp is not None:
                    linhas.append(dict(semana=semana, visitante=vis, mandante=mand, spread_mandante=sp,
                                       fonte=f"{prov} via ESPN, {agora:%d/%m}"))

        # segunda fonte: TheSportsDB
        try:
            for ev in baixa_tsdb(semana, ano, a.pasta_amostras).get("events") or []:
                mand, vis = ev.get("strHomeTeam"), ev.get("strAwayTeam")
                if (semana, vis, mand) in pend and ev.get("strStatus") in TSDB_FINAL \
                        and ev.get("intHomeScore") not in (None, "") and ev.get("intAwayScore") not in (None, ""):
                    tsdb[(semana, vis, mand)] = (int(ev["intHomeScore"]), int(ev["intAwayScore"]))
        except Exception as e:
            print(f"AVISO: TheSportsDB indisponível na semana {semana} ({e}).")

    if desconhecidos:
        alerta("NFL: times da ESPN que não estão no dados.json: " + ", ".join(sorted(desconhecidos)))

    for chave, j in list(pend.items()):
        sit, placar, obs = decide(d, f"S{chave[0]}|{chave[1]}|{chave[2]}",
                                  {"ESPN": espn.get(chave), "TheSportsDB": tsdb.get(chave)}, agora)
        if sit in ("ok", "uma_fonte"):
            pend.pop(chave)
            if sit == "uma_fonte":
                j = dict(j, conferido=f"uma fonte só ({obs})")
            novos.append((j, placar[0], placar[1]))
        elif sit == "conflito":
            alerta(f"NFL: placares diferentes para {chave[1]} @ {chave[2]} ({obs}); o jogo ficou de fora até conferir.")
        elif sit == "espera":
            print(f"Aguardando a segunda fonte: {chave[1]} @ {chave[2]} ({obs})")
    mudou_estado = json.dumps(d.get("conferencia", {}), sort_keys=True) != estado_antes
    linhas = [x for x in linhas if (x["semana"], x["visitante"], x["mandante"]) in pend]

    # resultados
    hist = d.get("historico_previsoes", [])
    for j, pm, pv in novos:
        aplica(T, j["mandante"], j["visitante"], pm, pv)
        r = 1 if pm > pv else (0 if pm < pv else 0.5)
        for h in hist:
            if (h["semana"], h["visitante"], h["mandante"]) == (j["semana"], j["visitante"], j["mandante"]) \
                    and h.get("resultado") is None:
                h["resultado"] = r
        print(f"+ S{j['semana']} {j['data']}: {j['visitante']} {pv} x {pm} {j['mandante']}"
              + (f" [{j['conferido']}]" if j.get("conferido") else " [conferido em 2 fontes]"))
    d["jogos_restantes"] = [j for j in restantes if (j["semana"], j["visitante"], j["mandante"]) in pend]

    # linhas de aposta (só jogos ainda por disputar)
    antigas = d.get("linhas_mercado") or {}
    chave_l = lambda x: (x["semana"], x["visitante"], x["mandante"], x["spread_mandante"])
    mudou_linha = sorted(map(chave_l, linhas)) != sorted(map(chave_l, [x for x in antigas.get("jogos", [])
                                                                       if (x["semana"], x["visitante"], x["mandante"]) in pend]))
    if not novos and not mudou_linha and not mudou_hora:
        print("Nada novo: nenhum jogo conferido, linhas e horários iguais.")
        if mudou_estado:
            json.dump(d, open(DADOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return
    d["linhas_mercado"] = dict(
        descricao="spread do mandante (negativo = mandante favorito); margem esperada = 50% modelo + 50% (−spread)",
        fonte=f"DraftKings via ESPN, consultado em {agora:%d/%m/%Y %H:%M} (Brasília)",
        data=f"{agora:%d/%m/%Y}", jogos=linhas)

    # textos de referência
    if novos:
        sem_rest = {j["semana"] for j in d["jogos_restantes"]}
        aberta = min(sem_rest) if sem_rest else 19
        faltam = sum(1 for j in d["jogos_restantes"] if j["semana"] == aberta)
        feitos = n_semana.get(aberta, faltam) - faltam
        d["semana_base"] = f"{aberta - 1}ª completa" + (f" + {feitos} jogo(s) da {aberta}ª" if feitos > 0 else "")
        d["data_base"] = f"{agora:%d/%m/%Y}"
        d["nota_base"] = (f"placares atualizados automaticamente em {agora:%d/%m/%Y} pelo placar da ESPN; "
                          f"últimos incluídos: " + "; ".join(f"{j['visitante']} {pv} x {pm} {j['mandante']} (S{j['semana']})"
                                                             for j, pm, pv in novos))
        uma = [f"{j['visitante']} {pv} x {pm} {j['mandante']}" for j, pm, pv in novos if j.get("conferido")]
        if uma:
            d["nota_base"] += "; conferidos em uma fonte só: " + ", ".join(uma)
        d["fonte"] = ("ESPN e TheSportsDB (placares conferidos nas duas fontes, atualização automática no GitHub); "
                      "linhas de aposta: DraftKings via ESPN")
    print(f"Linhas de aposta: {len(linhas)} jogos")

    with tempfile.TemporaryDirectory() as out:
        tmp = os.path.join(out, "dados.json")
        json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        subprocess.run([sys.executable, os.path.join(PASTA, "simula.py"), tmp, out], check=True)
        shutil.copy(os.path.join(out, "dados_atualizado.json"), DADOS)
        shutil.copy(os.path.join(out, "nfl_simulacao.html"), os.path.join(PASTA, "index.html"))
    print(f"Página atualizada: {len(novos)} jogo(s) novo(s).")


if __name__ == "__main__":
    main()
