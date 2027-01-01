#!/usr/bin/env python3
"""Renovação mensal de TODOS os logos (simuladores, estudos pré-jogo e resumão).

Os scripts de download só baixam o que falta. Este script força a conferência geral:
1. guarda uma cópia das pastas de logos;
2. esvazia as pastas e roda de novo todos os scripts de download;
3. para cada arquivo: se a imagem nova for igual à antiga (pixel a pixel), mantém o arquivo
   antigo (sem mudança no Git); se mudou, fica a nova; se a fonte falhou e não veio nada,
   volta a antiga. Entradas dos índices (.json) que sumiram também voltam.
Assim só entram no commit os logos que realmente mudaram (ex.: escudo novo de um clube).

    FOOTBALL_DATA_TOKEN=... python3 scripts/renova_logos.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTAS = ["champions/escudos", "nfl/escudos", "cfb/escudos", "logos", "estudos/logos", "f1/logos", "f2/logos"]
SCRIPTS = ["baixa_escudos.py", "baixa_logos_nfl.py", "baixa_logos_cfb.py", "baixa_logos_ligas.py", "baixa_logos_estudos.py", "baixa_logos_f1.py", "baixa_logos_f2.py"]


def mesma_imagem(a, b):
    try:
        ia, ib = Image.open(a).convert("RGBA"), Image.open(b).convert("RGBA")
        return ia.size == ib.size and ia.tobytes() == ib.tobytes()
    except Exception:  # noqa: BLE001
        return open(a, "rb").read() == open(b, "rb").read()


def junta(antigo, novo):
    """Devolve o índice novo completado com as entradas antigas que sumiram."""
    if isinstance(antigo, dict) and isinstance(novo, dict):
        for k, v in antigo.items():
            novo[k] = junta(v, novo[k]) if k in novo else v
        return novo
    return novo


def ordena(d):
    return {k: ordena(d[k]) for k in sorted(d)} if isinstance(d, dict) else d


def limpa(d):
    """Ignora categorias vazias na comparação."""
    if isinstance(d, dict):
        return {k: limpa(v) for k, v in d.items() if not (isinstance(v, dict) and not v)}
    return d


def main():
    copia = tempfile.mkdtemp(prefix="logos_")
    for p in PASTAS:
        origem = os.path.join(RAIZ, p)
        if os.path.isdir(origem):
            shutil.copytree(origem, os.path.join(copia, p))
            shutil.rmtree(origem)

    for sc in SCRIPTS:
        print(f"== {sc}")
        r = subprocess.run([sys.executable, os.path.join(RAIZ, "scripts", sc)], cwd=RAIZ)
        if r.returncode:
            print(f"   {sc} terminou com erro {r.returncode}; o que faltar volta da cópia")

    mudou, voltou = [], []
    for p in PASTAS:
        base = os.path.join(copia, p)
        for pasta, _, arquivos in os.walk(base):
            for a in arquivos:
                velho = os.path.join(pasta, a)
                rel = os.path.relpath(velho, copia)
                novo = os.path.join(RAIZ, rel)
                if a.endswith(".json"):
                    continue
                if not os.path.exists(novo):
                    os.makedirs(os.path.dirname(novo), exist_ok=True)
                    shutil.copy2(velho, novo)
                    voltou.append(rel)
                elif mesma_imagem(velho, novo):
                    shutil.copy2(velho, novo)
                else:
                    mudou.append(rel)
        for pasta, _, arquivos in os.walk(base):
            for a in arquivos:
                if not a.endswith(".json"):
                    continue
                velho = os.path.join(pasta, a)
                novo = os.path.join(RAIZ, os.path.relpath(velho, copia))
                antigo = json.load(open(velho, encoding="utf-8"))
                atual = json.load(open(novo, encoding="utf-8")) if os.path.exists(novo) else {}
                junto = junta(antigo, atual)
                os.makedirs(os.path.dirname(novo), exist_ok=True)
                if limpa(junto) == limpa(antigo):
                    shutil.copy2(velho, novo)  # nada mudou: mantém o arquivo como estava
                else:
                    json.dump(ordena(junto), open(novo, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    shutil.rmtree(copia, ignore_errors=True)
    print(f"Logos atualizados: {len(mudou)}")
    for m in mudou:
        print("  *", m)
    print(f"Mantidos da cópia porque a fonte falhou: {len(voltou)}")


if __name__ == "__main__":
    main()
