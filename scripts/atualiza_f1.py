#!/usr/bin/env python3
"""Dados da página de Fórmula 1 (f1/): calendário, resultados, classificação, pilotos e equipes (25/12/2026).

Fonte principal: f1db (https://github.com/f1db/f1db, licença CC BY 4.0), atualizado no mesmo dia de cada
treino, classificação e corrida. A classificação do campeonato é comparada com a API Jolpica (sucessora da Ergast).
Sem simulação nem projeção: só tabelas.

    python3 scripts/atualiza_f1.py            (precisa de pyyaml e git)
    F1DB=/pasta/do/f1db python3 scripts/atualiza_f1.py   (usa uma cópia local)

Gera: f1/dados.json, f1/resumo.json (cartão da página inicial), f1/circuitos/*.svg e f1/bandeiras/*.svg.
Fotos dos pilotos são opcionais: arquivos em f1/fotos/<id>.png|webp|jpg entram sozinhos na página.
"""
import glob
import json
import os
import re
import subprocess
import tempfile
import urllib.request
from datetime import datetime, timedelta, timezone

import yaml

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(RAIZ, "f1")
BRT = timezone(timedelta(hours=-3))
PRIMEIRA = 2026                      # primeira temporada mostrada
PASTAS = ["src/data/drivers", "src/data/constructors", "src/data/circuits", "src/data/grands-prix",
          "src/data/countries", "src/data/entrants", "src/data/chassis", "src/data/engines", "src/data/engine-manufacturers",
          "src/assets/circuits/white"]

GPS = {"australia": "Austrália", "china": "China", "japan": "Japão", "miami": "Miami", "canada": "Canadá",
       "monaco": "Mônaco", "barcelona-catalunya": "Barcelona-Catalunha", "austria": "Áustria",
       "great-britain": "Grã-Bretanha", "belgium": "Bélgica", "hungary": "Hungria", "netherlands": "Holanda",
       "italy": "Itália", "spain": "Espanha", "azerbaijan": "Azerbaijão", "bahrain": "Bahrein",
       "singapore": "Singapura", "united-states": "Estados Unidos", "mexico": "México", "mexico-city": "México",
       "sao-paulo": "São Paulo", "las-vegas": "Las Vegas", "qatar": "Catar", "abu-dhabi": "Abu Dhabi",
       "saudi-arabia": "Arábia Saudita", "portugal": "Portugal", "turkey": "Turquia",
       "emilia-romagna": "Emília-Romanha", "france": "França", "germany": "Alemanha", "south-africa": "África do Sul",
       "thailand": "Tailândia", "rwanda": "Ruanda", "south-korea": "Coreia do Sul", "argentina": "Argentina"}
MOTIVOS = {"Accident": "Acidente", "Battery": "Bateria", "Brakes": "Freios", "Broken seat": "Banco quebrado",
           "Clutch": "Embreagem", "Collision": "Colisão", "Collision damage": "Danos de colisão",
           "Coolant leak": "Vazamento", "Cooling system": "Refrigeração", "Electrical": "Elétrica", "Engine": "Motor",
           "Fuel system": "Combustível", "Fuel pressure": "Pressão de combustível", "Gearbox": "Câmbio",
           "Handling": "Dirigibilidade", "Hydraulics": "Hidráulica", "Injury": "Lesão", "Illness": "Doença",
           "Mechanical": "Mecânica", "Overheating": "Superaquecimento", "Oil leak": "Vazamento de óleo",
           "Power loss": "Perda de potência", "Power unit": "Unidade de potência", "Puncture": "Pneu furado",
           "Safety switch": "Chave de segurança", "Spun off": "Rodada", "Suspension": "Suspensão",
           "Transmission": "Transmissão", "Vibrations": "Vibração", "Water pressure": "Pressão de água",
           "Water leak": "Vazamento de água", "Wheel nut": "Porca de roda", "Wheel": "Roda", "Turbo": "Turbo",
           "Undertray": "Assoalho", "Withdrew": "Retirou-se", "Disqualified": "Desclassificado"}
SESSOES = [("tl1", "freePractice1"), ("tl2", "freePractice2"), ("tl3", "freePractice3"),
           ("qsprint", "sprintQualifying"), ("sprint", "sprintRace"), ("quali", "qualifying")]


def clona():
    if os.environ.get("F1DB"):
        return os.environ["F1DB"]
    d = os.path.join(tempfile.mkdtemp(prefix="f1db_"), "f1db")
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse",
                    "https://github.com/f1db/f1db", d], check=True)
    anos = [f"src/data/seasons/{a}" for a in range(PRIMEIRA, datetime.now(BRT).year + 2)]
    subprocess.run(["git", "-C", d, "sparse-checkout", "set", *PASTAS, *anos], check=True)
    return d


class Texto(yaml.SafeLoader):
    """Lê tudo como texto (datas, horas e números de carro não viram outra coisa)."""


Texto.yaml_implicit_resolvers = {}


def le(caminho, padrao=None):
    if not os.path.exists(caminho):
        return padrao
    d = yaml.load(open(caminho, encoding="utf-8"), Texto)
    return padrao if d in (None, "") else d


def num(v):
    if v in (None, ""):
        return 0
    f = float(v)
    return int(f) if f == int(f) else f


def pos(v):
    return int(v) if str(v).isdigit() else (v or "")


def quando(r, campo):
    d, h = r.get(campo + "Date" if campo else "date"), r.get(campo + "Time" if campo else "time")
    if not d:
        return None
    return f"{d}T{h}:00Z" if h else d


def dif(g):
    if not g:
        return ""
    m = re.match(r"\+(\d+) laps?$", g)
    return f"+{m[1]} volta{'s' if m[1] != '1' else ''}" if m else g


def corrida(linhas):
    """[pos, piloto, equipe, número, voltas, tempo ou diferença, grid, pontos, motivo do abandono, punição]"""
    out = []
    for i, x in enumerate(linhas):
        t = x.get("time") if i == 0 else dif(x.get("gap")) or x.get("time")
        rz = x.get("reasonRetired") or ""
        out.append([pos(x["position"]), x["driverId"], x["constructorId"], x.get("driverNumber") or "",
                    num(x.get("laps")), t or "", pos(x.get("gridPosition")), num(x.get("points")),
                    MOTIVOS.get(rz, rz), num(x.get("timePenalty"))])
    return out


def quali(linhas):
    return [[pos(x["position"]), x["driverId"], x["constructorId"], x.get("driverNumber") or "",
             x.get("q1") or x.get("time") or "", x.get("q2") or "", x.get("q3") or "", num(x.get("laps"))] for x in linhas]


def treino(linhas):
    return [[pos(x["position"]), x["driverId"], x["constructorId"], x.get("driverNumber") or "",
             x.get("time") or "", x.get("gap") or "", num(x.get("laps"))] for x in linhas]


def nome_de(base, tipo, ident):
    for c in (f"{base}/src/data/{tipo}/{ident}.yml",):
        d = le(c)
        if d:
            return d.get("fullName") or d.get("name")
    return ident.replace("-", " ").title()


def temporada(base, ano, usa):
    p = f"{base}/src/data/seasons/{ano}"
    insc = le(f"{p}/entrants.yml", [])
    if not insc:
        return None
    corridas, tab_p, tab_e = [], [], []
    est = {}
    est_e = {}

    def e(mapa, k):
        return mapa.setdefault(k, dict(vit=0, pod=0, pole=0, vmr=0, sprint=0, dnf=0, largadas=0, melhor=99))

    antes_p = antes_e = []
    for pasta in sorted(glob.glob(f"{p}/races/*")):
        r = le(f"{pasta}/race.yml")
        gp = le(f"{base}/src/data/grands-prix/{r['grandPrixId']}.yml", {})
        circ = le(f"{base}/src/data/circuits/{r['circuitId']}.yml", {})
        usa["circuitos"].add(r["circuitLayoutId"])
        pais = usa["pais"](circ["countryId"])
        nome = GPS.get(r["grandPrixId"], gp.get("name") or r["grandPrixId"])
        if gp.get("countryId") and gp["countryId"] != circ["countryId"]:      # ex.: GP do Bahrein de 2026, em Sepang
            nome += f" (em {circ.get('placeName') or circ['name']})"
        c = {"r": int(r["round"]), "gp": r["grandPrixId"], "nome": nome, "sigla": gp.get("abbreviation") or nome[:3].upper(),
             "oficial": r.get("officialName") or "", "pais": pais, "circ": circ.get("fullName") or circ["name"],
             "cidade": circ.get("placeName") or "", "tracado": r["circuitLayoutId"], "km": num(r.get("courseLength")),
             "curvas": num(r.get("turns")), "voltas": num(r.get("scheduledLaps") or r.get("laps")), "dist": num(r.get("distance")),
             "rua": r.get("circuitType") == "STREET", "sprint": bool(r.get("sprintRaceDate")), "corrida": quando(r, ""),
             "sessoes": {k: quando(r, campo) for k, campo in SESSOES if quando(r, campo)}}
        lin = le(f"{pasta}/race-results.yml", [])
        res = {}
        if lin:
            res["corrida"] = corrida(lin)
        for k, arq, f in (("sprint", "sprint-race-results", corrida), ("quali", "qualifying-results", quali),
                          ("qsprint", "sprint-qualifying-results", quali), ("tl1", "free-practice-1-results", treino),
                          ("tl2", "free-practice-2-results", treino), ("tl3", "free-practice-3-results", treino)):
            x = le(f"{pasta}/{arq}.yml", [])
            if x:
                res[k] = f(x)
        if res:
            c["res"] = res
        grid = le(f"{pasta}/starting-grid-positions.yml", [])
        if lin:
            pole = next((x for x in grid if x["position"] == "1"), None) or next((x for x in lin if x.get("gridPosition") == "1"), None)
            if pole:
                c["pole"] = [pole["driverId"], pole["constructorId"], pole.get("time") or ""]
                e(est, pole["driverId"])["pole"] += 1; e(est_e, pole["constructorId"])["pole"] += 1
            v = le(f"{pasta}/fastest-laps.yml", [])
            if v:
                c["vmr"] = [v[0]["driverId"], v[0]["constructorId"], v[0].get("time") or "", num(v[0].get("lap"))]
                e(est, v[0]["driverId"])["vmr"] += 1; e(est_e, v[0]["constructorId"])["vmr"] += 1
            d = le(f"{pasta}/driver-of-the-day-results.yml", [])
            if d:
                c["dia"] = [d[0]["driverId"], num(d[0].get("percentage"))]
            for x in lin:
                for m, k in ((est, x["driverId"]), (est_e, x["constructorId"])):
                    s = e(m, k)
                    ps = pos(x["position"])
                    s["largadas"] += ps != "DNS"
                    s["dnf"] += ps in ("DNF", "NC")
                    if isinstance(ps, int):
                        s["vit"] += ps == 1; s["pod"] += ps <= 3; s["melhor"] = min(s["melhor"], ps)
            for x in le(f"{pasta}/sprint-race-results.yml", [])[:1]:
                e(est, x["driverId"])["sprint"] += 1; e(est_e, x["constructorId"])["sprint"] += 1
            antes_p, antes_e = tab_p, tab_e
        tp, te = le(f"{pasta}/driver-standings.yml", []), le(f"{pasta}/constructor-standings.yml", [])
        tab_p, tab_e = tp or tab_p, te or tab_e
        corridas.append(c)

    fim = bool(corridas) and all("corrida" in c.get("res", {}) for c in corridas)
    # a tabela da temporada já traz correções feitas depois da corrida
    tab_p, tab_e = le(f"{p}/driver-standings.yml", []) or tab_p, le(f"{p}/constructor-standings.yml", []) or tab_e

    ult = {}                                   # última equipe e último número de cada piloto
    for c in corridas:
        for x in c.get("res", {}).get("corrida", []):
            ult[x[1]] = (x[2], x[3])
    equipes, titulares = [], {}
    te = {x["constructorId"]: x for x in tab_e}
    ae = {x["constructorId"]: pos(x["position"]) for x in antes_e}
    n_fim = max((c["r"] for c in corridas if c.get("res", {}).get("corrida")), default=0)

    def correu_por_ultimo(rounds):
        fins = [int(n) for n in re.findall(r"\d+", rounds or "")]
        return not n_fim or not fins or max(fins) >= n_fim

    for it in insc:
        k = it["constructorId"]
        usa["equipes"].add(k)
        tit = [d["driverId"] for d in it["drivers"] if d.get("testDriver") != "true" and correu_por_ultimo(d.get("rounds"))]
        for d in tit:
            titulares[d] = k
        t = te.get(k, {})
        x = est_e.get(k, {})
        eq = {"id": k, "nome": le(f"{base}/src/data/constructors/{k}.yml", {}).get("name") or k,
              "inscricao": nome_inscricao(base, it["entrantId"]), "pais": usa["pais"](it["countryId"]),
              "chassi": nome_de(base, "chassis", it["chassisId"]), "motor": nome_de(base, "engines", it["engineId"]),
              "fmotor": nome_de(base, "engine-manufacturers", it["engineManufacturerId"]),
              "pilotos": tit, "pos": pos(t.get("position")), "pts": num(t.get("points")), **x}
        if ae.get(k) and isinstance(eq["pos"], int):
            eq["mov"] = ae[k] - eq["pos"]
        equipes.append(eq)
    ordem = {k: i for i, k in enumerate(te)}
    equipes.sort(key=lambda q: (ordem.get(q["id"], 99), q["nome"]))

    ap = {x["driverId"]: pos(x["position"]) for x in antes_p}
    pilotos = []
    vistos = []
    for x in tab_p:
        vistos.append(x["driverId"])
    vistos += [d for q in equipes for d in q["pilotos"] if d not in vistos]
    tp = {x["driverId"]: x for x in tab_p}
    for d in vistos:
        usa["pilotos"].add(d)
        info = le(f"{base}/src/data/drivers/{d}.yml", {})
        eqp, n = ult.get(d, (titulares.get(d), None))
        if d in titulares:
            eqp = titulares[d]
        t = tp.get(d, {})
        pl = {"id": d, "eq": eqp, "num": n or info.get("permanentNumber") or "", "titular": d in titulares,
              "pos": pos(t.get("position")), "pts": num(t.get("points")), **est.get(d, {})}
        if isinstance(ap.get(d), int) and isinstance(pl["pos"], int):
            pl["mov"] = ap[d] - pl["pos"]
        pilotos.append(pl)
    return {"ano": ano, "encerrada": fim, "feitas": n_fim, "pilotos": pilotos, "equipes": equipes, "corridas": corridas}


def nome_inscricao(base, ident):
    d = le(f"{base}/src/data/entrants/{ident}.yml")
    if d:
        return d["name"]
    fixo = {"f1": "F1", "amg": "AMG", "hp": "HP", "tgr": "TGR", "bwt": "BWT"}
    return " ".join(fixo.get(p, p.capitalize()) for p in ident.split("-")).replace("Mclaren", "McLaren")


def confere(ts):
    """Compara a tabela de pilotos e equipes com a Jolpica. Devolve o resultado para o rodapé da página."""
    t = next((x for x in reversed(ts) if x["feitas"]), None)
    if not t:
        return None
    try:
        out = []
        for tipo, lista, chave in (("driverstandings", "DriverStandings", "pilotos"), ("constructorstandings", "ConstructorStandings", "equipes")):
            req = urllib.request.Request(f"https://api.jolpi.ca/ergast/f1/{t['ano']}/{tipo}.json?limit=100",
                                         headers={"User-Agent": "pcg-juninho-simuladores/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                l = json.load(r)["MRData"]["StandingsTable"]["StandingsLists"][0]
            if int(l["round"]) != t["feitas"]:
                return {"fonte": "Jolpica", "ano": t["ano"], "etapa": t["feitas"], "ok": None}
            deles = sorted((float(x["points"]) for x in l[lista]), reverse=True)
            nossos = sorted((float(x["pts"]) for x in t[chave] if x["pos"] != ""), reverse=True)
            corte = min(len(deles), len(nossos))
            out.append(deles[:corte] == nossos[:corte])
            if not out[-1]:
                print(f"conferência {chave}: Jolpica {deles[:12]} x f1db {nossos[:12]}")
        return {"fonte": "Jolpica", "ano": t["ano"], "etapa": t["feitas"], "ok": all(out)}
    except Exception as ex:  # noqa: BLE001 - a segunda fonte é só conferência
        print(f"conferência indisponível: {ex}")
        return None


def main():
    base = clona()
    paises = {}

    def pais(ident):
        if ident not in paises:
            paises[ident] = le(f"{base}/src/data/countries/{ident}.yml")["alpha2Code"].lower()
        return paises[ident]

    usa = {"circuitos": set(), "pilotos": set(), "equipes": set(), "pais": pais}
    ts = []
    for ano in range(PRIMEIRA, datetime.now(BRT).year + 2):
        if os.path.isdir(f"{base}/src/data/seasons/{ano}"):
            t = temporada(base, ano, usa)
            if t:
                ts.append(t)
    if not ts or not ts[0]["corridas"]:
        raise SystemExit("f1db sem temporadas: nada foi gravado")

    fotos = {os.path.splitext(f)[0]: f for f in sorted(os.listdir(os.path.join(DEST, "fotos")))
             if f.lower().endswith((".png", ".webp", ".jpg", ".jpeg"))} if os.path.isdir(os.path.join(DEST, "fotos")) else {}
    pil = {}
    for d in sorted(usa["pilotos"]):
        x = le(f"{base}/src/data/drivers/{d}.yml")
        pil[d] = {"nome": x["firstName"], "sobrenome": re.sub(r" Jr\.?$", "", x["lastName"]), "completo": x.get("fullName") or x["name"],
                  "sigla": x["abbreviation"], "pais": pais(x["nationalityCountryId"]), "nasc": x.get("dateOfBirth") or "",
                  "cidade": x.get("placeOfBirth") or ""}
        if d in fotos:
            pil[d]["foto"] = fotos[d]

    for pasta in ("circuitos", "bandeiras"):
        os.makedirs(os.path.join(DEST, pasta), exist_ok=True)
    for c in sorted(usa["circuitos"]):
        o, d = f"{base}/src/assets/circuits/white/{c}.svg", os.path.join(DEST, "circuitos", c + ".svg")
        if os.path.exists(o):
            svg = open(o, encoding="utf-8").read()
            if "viewBox" not in svg:
                svg = svg.replace("<svg ", '<svg viewBox="0 0 500 500" ', 1)
            if not os.path.exists(d) or open(d, encoding="utf-8").read() != svg:
                open(d, "w", encoding="utf-8").write(svg)
        else:
            print(f"sem traçado: {c}")
    for a in sorted(set(paises.values())):
        d = os.path.join(DEST, "bandeiras", a + ".svg")
        if not os.path.exists(d):
            with urllib.request.urlopen(f"https://raw.githubusercontent.com/lipis/flag-icons/main/flags/4x3/{a}.svg", timeout=60) as r:
                b = r.read()
            open(d, "wb").write(b)

    dados = {"fonte": "f1db", "conferencia": confere(ts), "pilotos": pil, "temporadas": {str(t["ano"]): t for t in ts}}
    arq = os.path.join(DEST, "dados.json")
    velho = json.load(open(arq, encoding="utf-8")) if os.path.exists(arq) else {}
    if dados["conferencia"] is None and velho.get("conferencia"):
        c = velho["conferencia"]
        t = next((x for x in reversed(ts) if x["feitas"]), None)
        if t and (c["ano"], c["etapa"]) == (t["ano"], t["feitas"]):
            dados["conferencia"] = c              # a segunda fonte falhou agora, mas esta etapa já tinha sido conferida
    if {k: v for k, v in velho.items() if k != "gerado"} == json.loads(json.dumps(dados)):
        print("Sem mudanças nos dados.")
        return
    dados = {"gerado": datetime.now(BRT).strftime("%d/%m/%Y %Hh%M"), **dados}
    json.dump(dados, open(arq, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

    ult = next((t for t in reversed(ts) if t["feitas"]), None)
    resumo = {"gerado": dados["gerado"], "corridas": [{"ano": t["ano"], "nome": c["nome"], "corrida": c["corrida"], "sprint": c["sprint"]}
                                                       for t in ts for c in t["corridas"] if "corrida" not in c.get("res", {})]}
    if ult:
        l, q = ult["pilotos"][0], ult["equipes"][0]
        g = next(c for c in reversed(ult["corridas"]) if c.get("res", {}).get("corrida"))
        v = g["res"]["corrida"][0]
        resumo.update(ano=ult["ano"], encerrada=ult["encerrada"],
                      lider=[f"{pil[l['id']]['nome']} {pil[l['id']]['sobrenome']}", l["pts"]], equipe=[q["nome"], q["pts"]],
                      ultima=[g["nome"], f"{pil[v[1]]['nome']} {pil[v[1]]['sobrenome']}"])
    json.dump(resumo, open(os.path.join(DEST, "resumo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"f1: {', '.join(str(t['ano']) + ' (' + str(t['feitas']) + ' de ' + str(len(t['corridas'])) + ' etapas)' for t in ts)}")


if __name__ == "__main__":
    main()
