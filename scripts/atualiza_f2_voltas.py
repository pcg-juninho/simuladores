#!/usr/bin/env python3
"""Classificação (treino) e posições volta a volta da F2, dos PDFs da FIA (em construção, 01/01/2027)."""
import os
import sys
import time
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atualiza_f2 as F  # noqa: E402


PAUSA = 5                                              # segundos entre pedidos: a FIA limita quem pede demais (429)


def pdf(nome):
    """Texto do PDF, None se não existe. Espera e tenta de novo quando a FIA pede calma."""
    for t in range(4):
        time.sleep(PAUSA)
        try: return F.pdf(nome, None)
        except urllib.error.HTTPError as e:
            if e.code not in (403, 429, 503): raise
            n = int(e.headers.get("Retry-After") or 0) if str(e.headers.get("Retry-After") or "").isdigit() else 0
            print(f"  {e.code} em {nome}; esperando {max(n, 60 * (t + 1))}s"); time.sleep(min(600, max(n, 60 * (t + 1))))
    raise RuntimeError("a FIA está limitando os pedidos")


def descobre():
    for n in ("r2_timing_featureracehistorychart", "r2_timing_featureracepitstopsummary", "r1_timing_sprintracepitstopsummary", "q0_timing_qualifyingsessionprovisionalclassification"):
        t = pdf(f"2026_08_aut_f2_{n}_v01") or ""; print("=====", n, len(t)); print(t[:9000] if "history" in n else t[:3500])
    for r, c in ((5, "can"), (11, "hun"), (13, "ita"), (14, "esp"), (14, "ita")): print("ETAPA", r, c, bool(pdf(f"2026_{r:02d}_{c}_f2_q0_timing_qualifyingsessionprovisionalclassification_v01")))


if __name__ == "__main__":
    descobre()
