"""Conferência de placares em duas fontes (usado pelos scripts de atualização).

Regras (pedido do Juninho em 09/12/2026):
- as duas fontes têm o placar e concordam            -> entra no simulador;
- só uma fonte tem o placar                            -> entra como PROVISÓRIO (14/12/2026): aparece na página e na
  simulação marcado "aguardando a 2ª fonte", mas não é gravado como definitivo; se depois de 6 horas (mudou de 24 para
  6 em 09/12/2026) a outra fonte ainda não publicou, entra de vez marcado como "conferido em uma fonte só";
- as fontes discordam                                  -> não entra e a execução falha no fim
  (o GitHub manda e-mail e a automação abre uma "issue" de alerta no repositório).

O estado de espera fica em dados["conferencia"]["aguardando"].
"""
import os
from datetime import datetime, timedelta

ESPERA = timedelta(hours=6)
ARQ_ALERTAS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "alertas.txt")


def decide(d, chave, placares, agora):
    """placares: {nome_da_fonte: (gols_mandante, gols_visitante) ou None}.

    Devolve (situacao, placar, observacao), situacao em: "ok", "uma_fonte", "espera", "conflito", "nada".
    Em "espera" o placar da fonte que já publicou também vem (para o placar provisório).
    """
    aguardando = d.setdefault("conferencia", {}).setdefault("aguardando", {})
    tem = {f: tuple(p) for f, p in placares.items() if p is not None}
    if not tem:
        return "nada", None, ""
    if len(set(tem.values())) > 1:
        txt = "; ".join(f"{f}: {p[0]} x {p[1]}" for f, p in tem.items())
        return "conflito", None, txt
    placar = next(iter(tem.values()))
    if len(tem) >= 2:
        aguardando.pop(chave, None)
        return "ok", placar, " + ".join(tem)
    fonte = next(iter(tem))
    reg = aguardando.get(chave)
    if reg and tuple(reg["placar"]) == placar and reg["fonte"] == fonte:
        desde = datetime.fromisoformat(reg["desde"])
        if agora - desde >= ESPERA:
            aguardando.pop(chave, None)
            return "uma_fonte", placar, fonte
        return "espera", placar, f"só {fonte} desde {desde:%d/%m %H:%M}"
    aguardando[chave] = dict(placar=list(placar), fonte=fonte, desde=agora.isoformat(timespec="minutes"))
    return "espera", placar, f"só {fonte} por enquanto"


def alerta(texto):
    """Registra um problema: o workflow falha no fim (depois de publicar o que estiver certo)."""
    print("ALERTA:", texto)
    with open(ARQ_ALERTAS, "a", encoding="utf-8") as f:
        f.write(texto + "\n")
