#!/usr/bin/env python3
"""Classificação (treino) e posições volta a volta da F2, dos PDFs da FIA (em construção, 01/01/2027)."""
import concurrent.futures as cf
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atualiza_f2 as F  # noqa: E402


def existe(nome):
    try:
        r = urllib.request.Request(F.FIA + nome + ".pdf", method="HEAD", headers={"User-Agent": "simuladores-pcg-juninho/1.0 (https://github.com/pcg-juninho/simuladores)"})
        with urllib.request.urlopen(r, timeout=40) as x: return nome if x.status == 200 else None
    except Exception: return None  # noqa: BLE001


def descobre():
    docs = "lapchart historychart lapanalysis laptimes pitstopsummary pitstops startinggrid provisionalstartinggrid finalstartinggrid fastestlaps bestsectortimes sectoranalysis racecontrolmessages maximumspeeds positions lapbylap racehistory history chart finalclassification".split()
    nomes = [f"2026_08_aut_f2_{s}_timing_{p}{x}_v01" for s, p0 in (("r2", "featurerace"), ("r1", "sprintrace")) for p in (p0, "", "race") for x in docs]
    nomes += [f"2026_08_aut_f2_q0_timing_{p}{x}_v01" for p in ("qualifyingsession", "qualifying", "") for x in docs + ["provisionalclassification"]]
    with cf.ThreadPoolExecutor(6) as ex: ok = [n for n in ex.map(existe, nomes) if n]
    print("EXISTEM:", *ok, sep="\n  ")
    for pg in ("season-2026/austrian-grand-prix/eventtiming-information", "season-2026/austrian-grand-prix/eventtiming"):
        try:
            h = F.baixa("https://www.fia.com/events/fia-formula-one-world-championship/" + pg)
            l = sorted(set(re.findall(r"[\w./:-]*_f2_[\w.-]*\.pdf", (h or b"").decode("utf8", "ignore")))); print(pg, len(h or b""), *l, sep="\n  ")
        except Exception as e: print(pg, e)  # noqa: BLE001
    for r, cs in ((5, ["can"]), (11, ["hun"]), (12, ["hun", "ned", "ita"]), (13, ["ita", "hun"]), (14, ["ita", "esp"]), (16, ["esp", "aze"])):
        for c in cs:
            n = existe(f"2026_{r:02d}_{c}_f2_r1_timing_sprintraceprovisionalclassification_v01"); print(r, c, bool(n))
    for n in ok:
        if re.search("lapchart|historychart|lapanalysis|laptimes|pitstop|grid", n) and "_r2_" in n or "q0" in n and "class" in n:
            t = F.pdf(n, None); print("=====", n, len(t)); print(t[:3800])


if __name__ == "__main__":
    descobre()
