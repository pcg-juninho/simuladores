#!/usr/bin/env python3
"""Posições volta a volta e paradas de cada corrida, para o "Fluxo da corrida" da página da F1 (25/12/2026).

Fonte: API Jolpica (o f1db não publica as voltas). Só busca as corridas de f1/dados.json que ainda não têm arquivo
e só grava quando a corrida está completa. Se a fonte falhar, tenta de novo na próxima execução.

    python3 scripts/atualiza_f1_voltas.py

Gera f1/voltas/<ano>-<etapa>.json: {voltas, pos: {piloto: [posição em cada volta]}, pit: {piloto: [[volta, segundos no pit lane]]}}
"""
import json
import os
import time
import urllib.error
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F1 = os.path.join(RAIZ, "f1")
DEST = os.path.join(F1, "voltas")
API = "https://api.jolpi.ca/ergast/f1"


def pega(caminho):
    for t in range(4):
        try:
            time.sleep(.5)                       # limite da Jolpica: 4 por segundo e 500 por hora
            req = urllib.request.Request(f"{API}/{caminho}", headers={"User-Agent": "pcg-juninho-simuladores/1.0"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)["MRData"]
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500:
                raise
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(10 * (t + 1))
    raise RuntimeError(f"Jolpica não respondeu: {caminho}")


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


def main():
    d = json.load(open(os.path.join(F1, "dados.json"), encoding="utf-8"))
    os.makedirs(DEST, exist_ok=True)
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
