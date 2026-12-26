#!/usr/bin/env python3
"""Posições volta a volta e paradas de cada corrida, para o "Fluxo da corrida" da página da F1 (25/12/2026).

Fonte: API Jolpica (o f1db não publica as voltas). Só busca as corridas de f1/dados.json que ainda não têm arquivo
e só grava quando a corrida está completa. Se a fonte falhar, tenta de novo na próxima execução.

    python3 scripts/atualiza_f1_voltas.py

Sprint (26/12/2026): a Jolpica só tem as voltas de domingo, então as da Sprint vêm da OpenF1. Lá cada volta tem a hora
de início e o tempo, e a posição é a ordem de passagem na linha. Testado contra a Jolpica nas corridas de Abu Dhabi e
da Grã-Bretanha de 2026: 2.265 de 2.265 posições iguais.

Gera f1/voltas/<ano>-<etapa>.json e f1/voltas/<ano>-<etapa>-sprint.json: {voltas, pos: {piloto: [posição em cada volta]}, pit: {piloto: [[volta, segundos no pit lane]]}}
"""
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F1 = os.path.join(RAIZ, "f1")
DEST = os.path.join(F1, "voltas")
API = "https://api.jolpi.ca/ergast/f1"
OPENF1 = "https://api.openf1.org/v1"


def pega(caminho, base=API, espera=.5):         # limite da Jolpica: 4 por segundo e 500 por hora; OpenF1: 30 por minuto
    for t in range(4):
        try:
            time.sleep(espera)
            req = urllib.request.Request(f"{base}/{caminho}", headers={"User-Agent": "pcg-juninho-simuladores/1.0"})
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.load(r)
                return d["MRData"] if base == API else d
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500:
                raise
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(10 * (t + 1))
    raise RuntimeError(f"{base} não respondeu: {caminho}")


def segundos(s):
    """'21.464' ou '1:02.300' (bandeira vermelha) em segundos; vazio se não houver."""
    try:
        v = 0.0
        for p in str(s).split(":"):
            v = v * 60 + float(p)
        return round(v, 1)
    except ValueError:
        return None


def corrida(ano, c):
    base = f"{ano}/{c['r']}"
    corridas = pega(f"{base}/results.json?limit=100")["RaceTable"]["Races"]
    if not corridas:
        return None
    # liga os nomes da Jolpica aos do f1db pelo número do carro
    nosso = {str(x[3]): x[1] for x in c["res"]["corrida"]}
    ident = {x["Driver"]["driverId"]: nosso.get(str(x["number"])) for x in corridas[0]["Results"]}
    falta = [k for k, v in ident.items() if not v]
    if falta:
        print(f"  {base}: sem correspondência para {falta}")
    total = max(x[4] for x in c["res"]["corrida"])
    pos, ini, n = {}, 0, 1
    while ini < n:
        d = pega(f"{base}/laps.json?limit=100&offset={ini}")
        n = int(d["total"])
        for r in d["RaceTable"]["Races"]:
            for v in r["Laps"]:
                for x in v["Timings"]:
                    p = ident.get(x["driverId"])
                    if p:
                        pos.setdefault(p, {})[int(v["number"])] = int(x["position"])
        ini += 100
    if not pos or max(max(v) for v in pos.values()) < total:
        return None
    pit = {}
    for r in pega(f"{base}/pitstops.json?limit=100")["RaceTable"]["Races"]:
        for x in r["PitStops"]:
            p = ident.get(x["driverId"])
            if p:
                pit.setdefault(p, []).append([int(x["lap"]), segundos(x.get("duration"))])
    return {"voltas": total, "pos": {p: [v.get(i) for i in range(1, max(v) + 1)] for p, v in pos.items()}, "pit": pit}


def hora(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() if s else None


def ordem_por_volta(laps, total):
    """{número do carro: [posição ao fim de cada volta]}, pela ordem de passagem na linha."""
    por, fim, out = {}, {}, {}
    for x in laps:
        por.setdefault(str(x["driver_number"]), {})[x["lap_number"]] = (hora(x.get("date_start")), x.get("lap_duration"))
    for d, v in por.items():
        for n in range(1, total + 1):
            ini, dur = v.get(n, (None, None))
            t = ini + dur if ini and dur else v.get(n + 1, (None, None))[0]
            if not t:                            # não completou a volta
                break
            fim.setdefault(n, []).append((t, d))
    for n in sorted(fim):
        for i, (_, d) in enumerate(sorted(fim[n])):
            out.setdefault(d, []).append(i + 1)
    return out


def sprint(sessoes, c):
    quando = hora(c["sessoes"]["sprint"])
    k = next((x["session_key"] for x in sessoes if abs(hora(x["date_start"]) - quando) < 36 * 3600), None)
    if not k:
        return None
    R = c["res"]["sprint"]
    total = max(x[4] for x in R)
    nosso = {str(x[3]): x[1] for x in R}
    pos = {nosso[d]: v for d, v in ordem_por_volta(pega(f"laps?session_key={k}", OPENF1, 2.2), total).items() if d in nosso}
    if not pos or max(map(len, pos.values())) < total:
        return None
    pit = {}
    try:
        for x in pega(f"pit?session_key={k}", OPENF1, 2.2):
            p = nosso.get(str(x["driver_number"]))
            if p:
                pit.setdefault(p, []).append([x["lap_number"], round(x["pit_duration"], 1) if x.get("pit_duration") else None])
    except urllib.error.HTTPError as e:          # a OpenF1 responde 404 quando ninguém parou
        if e.code != 404:
            raise
    return {"voltas": total, "pos": pos, "pit": pit}


def sprints(d):
    for ano, t in d["temporadas"].items():
        falta = [c for c in t["corridas"] if c.get("res", {}).get("sprint") and c["sessoes"].get("sprint")
                 and not os.path.exists(os.path.join(DEST, f"{ano}-{c['r']}-sprint.json"))]
        if not falta:
            continue
        try:
            ss = pega(f"sessions?year={ano}&session_name=Sprint", OPENF1, 2.2)
            for c in falta:
                v = sprint(ss, c)
                if not v:
                    print(f"  {ano}/{c['r']} Sprint: voltas ainda não publicadas")
                    continue
                json.dump(v, open(os.path.join(DEST, f"{ano}-{c['r']}-sprint.json"), "w", encoding="utf-8"), separators=(",", ":"))
                print(f"+ {ano}/{c['r']} {c['nome']}, Sprint: {v['voltas']} voltas, {len(v['pos'])} pilotos")
        except Exception as e:  # noqa: BLE001 - a OpenF1 fecha o acesso livre durante as sessões; tenta na próxima
            print(f"  Sprint {ano}: {e}")


def main():
    d = json.load(open(os.path.join(F1, "dados.json"), encoding="utf-8"))
    os.makedirs(DEST, exist_ok=True)
    sprints(d)
    inicio = time.time()
    for ano, t in reversed(d["temporadas"].items()):
        for c in reversed(t["corridas"]):         # da mais recente para a mais antiga
            if time.time() - inicio > 480:
                print("  limite de 8 minutos: o resto fica para a próxima execução")
                return
            arq = os.path.join(DEST, f"{ano}-{c['r']}.json")
            if "corrida" not in c.get("res", {}) or os.path.exists(arq):
                continue
            try:
                v = corrida(ano, c)
            except RuntimeError as e:             # limite de consultas ou fonte fora do ar: guarda o que já veio e continua na próxima
                print(f"  {ano}/{c['r']}: {e}")
                return
            except Exception as e:  # noqa: BLE001 - a página continua no ar sem o fluxo desta etapa
                print(f"  {ano}/{c['r']}: {e}")
                continue
            if not v:
                print(f"  {ano}/{c['r']} {c['nome']}: voltas ainda não publicadas")
                continue
            json.dump(v, open(arq, "w", encoding="utf-8"), separators=(",", ":"))
            print(f"+ {ano}/{c['r']} {c['nome']}: {v['voltas']} voltas, {len(v['pos'])} pilotos")


if __name__ == "__main__":
    main()
