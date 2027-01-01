#!/usr/bin/env python3
"""Decide se a automação precisa rodar agora (agenda por jogo, 14/12/2026).

As automações acordam de hora em hora, mas só buscam dados e rodam a simulação quando faz sentido:
1. execução manual ou mudança no código -> sempre roda;
2. placar esperando a segunda fonte (ou provisório) -> roda a cada hora até conferir;
3. jogo que começou entre 2h30 e 72h atrás e ainda não entrou -> roda (pega o placar logo depois do fim);
4. jogo nos próximos 7 dias -> roda uma vez por dia (09h de Brasília) para atualizar linhas e lesões;
5. mata-mata/playoffs esperando o sorteio ou a próxima rodada ser marcada -> uma vez por dia (09h);
6. toda segunda às 09h -> roda de qualquer jeito (conferência geral).
Fora disso, não roda (sem gasto e sem commit à toa).

    python3 scripts/agenda.py champions|nfl|brasileirao|nba|paulistao|cfb|copadobrasil
Escreve rodar=true/false em $GITHUB_OUTPUT (no GitHub Actions) e explica o motivo.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRT = timezone(timedelta(hours=-3))
HORA_DIARIA = 9            # 09h de Brasília


def inicios_champions(d):
    """[(início, já tem placar?)] de todos os jogos conhecidos."""
    out = []
    for j in d.get("jogos_restantes", []):
        if j.get("inicio"):
            out.append((datetime.fromisoformat(j["inicio"]).replace(tzinfo=BRT), False))
            continue
        dia = datetime.strptime(j["data"], "%d/%m/%Y")
        out.append((dia.replace(hour=14, minute=45, tzinfo=BRT), False))        # 18h45 da Europa central
    for c in (d.get("mata_mata") or {}).get("confrontos", []):
        for j in c.get("jogos", []):
            if j.get("inicio"):
                out.append((datetime.fromisoformat(j["inicio"]).replace(tzinfo=BRT),
                            j.get("gm") is not None and not j.get("provisorio")))
    return out


def inicios_nfl(d):
    out = []
    for j in d.get("jogos_restantes", []):
        if j.get("inicio"):
            out.append((datetime.fromisoformat(j["inicio"]).replace(tzinfo=BRT), False))
    for j in (d.get("playoffs") or {}).get("jogos", []):
        if j.get("inicio"):
            out.append((datetime.fromisoformat(j["inicio"]).replace(tzinfo=BRT),
                        j.get("pm") is not None and not j.get("provisorio")))
    return out


def inicios_nba(d):
    js = d.get("jogos", []) + (d.get("playoffs") or {}).get("jogos", [])
    return [(datetime.fromisoformat(j["inicio"]).replace(tzinfo=BRT), j.get("pm") is not None and not j.get("provisorio"))
            for j in js if j.get("inicio")]


def inicios_brasileirao(d):
    out = [(datetime.fromisoformat(j["inicio"]).replace(tzinfo=BRT), False) for j in d.get("jogos_restantes", []) if j.get("inicio")]
    return out


def inicios_paulistao(d):
    out = inicios_brasileirao(d)
    return out + [(datetime.fromisoformat(j["inicio"]).replace(tzinfo=BRT), j.get("gm") is not None and not j.get("provisorio"))
                  for j in (d.get("mata_mata") or {}).get("jogos", []) if j.get("inicio")]


def inicios_cfb(d):
    return [(datetime.fromisoformat(j["inicio"]).replace(tzinfo=BRT), j.get("pm") is not None) for j in d["chave"] + d["bowls"]]


def inicios_copadobrasil(d):
    return [(datetime.fromisoformat(j["inicio"]).replace(tzinfo=BRT), j.get("gm") is not None and not j.get("provisorio")) for j in d["jogos"] if j.get("inicio")]


def esperando_rodada(sim, d):
    """Mata-mata/playoffs: fase de liga/temporada encerrada e nenhum jogo futuro marcado ainda."""
    if sim == "copadobrasil":                             # fase encerrada, esperando o sorteio da próxima
        return all(j.get("gm") is not None for j in d["jogos"])
    if sim == "cfb":                                      # datas de todas as rodadas já conhecidas
        return False
    if sim == "nba":                                      # sem jogos ou playoffs esperando a próxima rodada ser marcada
        if not d.get("jogos"):
            return True
        if any(j.get("pm") is None for j in d["jogos"]):
            return False
        po = (d.get("playoffs") or {}).get("jogos", [])
        return not any(j.get("pm") is None for j in po)
    if sim == "brasileirao":                              # tabela de 2027 ainda não publicada
        return not d.get("encerrado") and not d.get("jogos_restantes") and not d.get("resultados")
    if sim == "paulistao":                                # 1ª fase acabou e a próxima fase ainda não foi marcada
        return (not d.get("encerrado") and not d.get("jogos_restantes")
                and all(j.get("gm") is not None for j in (d.get("mata_mata") or {}).get("jogos", [])))
    if sim == "champions":
        if d.get("jogos_restantes"):
            return False
        cs = (d.get("mata_mata") or {}).get("confrontos", [])
        if any(c["fase"] == "final" and c.get("vencedor") for c in cs):
            return False                                  # Champions encerrada
        return all(c.get("vencedor") for c in cs)
    if d.get("jogos_restantes"):
        return False
    js = (d.get("playoffs") or {}).get("jogos", [])
    if any(j["semana"] == 22 and j.get("pm") is not None for j in js):
        return False                                      # Super Bowl já jogado
    return all(j.get("pm") is not None for j in js)


def decide(sim, agora, evento):
    if evento and evento != "schedule":
        return True, f"execução {evento}"
    arq = os.path.join(RAIZ, sim, "dados.json")
    if not os.path.exists(arq):
        return True, "primeira execução (sem dados ainda)"
    d = json.load(open(arq, encoding="utf-8"))
    if (d.get("conferencia") or {}).get("aguardando") or d.get("provisorios"):
        return True, "placar esperando a segunda fonte"
    if d.get("encerrado"):
        return False, "campeonato encerrado"
    ini = {"champions": inicios_champions, "nfl": inicios_nfl, "brasileirao": inicios_brasileirao, "nba": inicios_nba,
           "paulistao": inicios_paulistao, "cfb": inicios_cfb, "copadobrasil": inicios_copadobrasil}[sim](d)
    for t, feito in ini:
        if not feito and t + timedelta(hours=2, minutes=30) <= agora <= t + timedelta(hours=72):
            return True, f"jogo de {t:%d/%m %H:%M} provavelmente encerrado e ainda sem placar"
    diaria = agora.hour == HORA_DIARIA
    if diaria and any(agora <= t <= agora + timedelta(days=7) for t, feito in ini if not feito):
        return True, "atualização diária: jogos nos próximos 7 dias (linhas de aposta e lesões)"
    if diaria and esperando_rodada(sim, d):
        return True, "atualização diária: esperando o sorteio ou a próxima rodada ser marcada"
    if diaria and agora.weekday() == 0:
        return True, "conferência geral de segunda-feira"
    return False, "nenhum jogo para conferir agora"


def main():
    sim = sys.argv[1]
    agora = datetime.fromisoformat(os.environ["AGORA_TESTE"]) if os.environ.get("AGORA_TESTE") else datetime.now(BRT)
    rodar, motivo = decide(sim, agora.astimezone(BRT), os.environ.get("GITHUB_EVENT_NAME", ""))
    print(f"{sim}: {'roda' if rodar else 'não roda'} ({motivo})")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"rodar={'true' if rodar else 'false'}\n")


if __name__ == "__main__":
    main()
