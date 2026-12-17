"""Projeção em números inteiros (17/12/2026), usada pelos simuladores da NFL, NBA, Champions e Brasileirão.

As simulações dão a MÉDIA de vitórias (ou de pontos) de cada time em 50.000 temporadas, um número quebrado (ex.: 12,1).
Arredondar time a time pode não fechar: a soma das vitórias projetadas deixaria de bater com o número de jogos.
Aqui a projeção é montada jogo a jogo: cada jogo restante ganha um vencedor (ou empate, no futebol), então toda vitória
de um time é a derrota do adversário, e entre todos os resultados possíveis escolhe-se o que deixa cada time o mais perto
possível da sua média (menor soma dos quadrados das diferenças). Assim a campanha projetada é inteira e consistente.
"""
from math import log


def vitorias_inteiras(n, jogos, alvo):
    """Jogos sem empate (NFL, NBA). jogos = [(mandante, visitante, p_mandante)] dos jogos restantes (índices dos times);
    alvo[t] = vitórias médias de t nesses jogos. Devolve (extras, vencedor): vitórias inteiras de cada time nos jogos
    restantes e o vencedor projetado de cada jogo.

    Começa com o favorito vencendo cada jogo e troca resultados enquanto melhora: inverter uma cadeia de jogos
    (A venceu C, C venceu D, ..., Y venceu B) tira uma vitória de A e dá uma a B sem mexer nos outros. Como a soma dos
    quadrados é convexa, quando nenhuma troca melhora, a projeção é a melhor possível."""
    venc = [h if p >= 0.5 else a for h, a, p in jogos]
    cnt = [0] * n
    for v in venc:
        cnt[v] += 1
    for _ in range(10 * len(jogos) + 10):
        d = [cnt[t] - alvo[t] for t in range(n)]
        adj = [[] for _ in range(n)]
        for g, (h, a, _p) in enumerate(jogos):
            w = venc[g]
            adj[w].append((a if w == h else h, g))
        menor = min(d)
        achou = None
        for A in sorted(range(n), key=lambda t: -d[t]):
            if d[A] - menor <= 1 + 1e-9:
                break
            prev = {A: None}
            fila = [A]
            for u in fila:
                for v, g in adj[u]:
                    if v not in prev:
                        prev[v] = (u, g)
                        fila.append(v)
            B = min((t for t in prev if t != A), key=lambda t: d[t], default=None)
            if B is not None and d[A] - d[B] > 1 + 1e-9:
                achou = (A, B, prev)
                break
        if not achou:
            break
        A, B, prev = achou
        v = B
        while v != A:                        # inverte a cadeia de A até B
            u, g = prev[v]
            venc[g] = v
            v = u
        cnt[A] -= 1
        cnt[B] += 1
    return cnt, venc


def pontos_inteiros(n, jogos, alvo, pts=(3, 1, 0)):
    """Futebol (vitória 3, empate 1). jogos = [(mandante, visitante, (p_mandante, p_empate, p_visitante))];
    alvo[t] = pontos médios de t nos jogos restantes. Devolve (pontos, vitorias, empates, resultado): pontos, vitórias
    e empates inteiros de cada time nos jogos restantes e o resultado projetado de cada jogo (0 mandante, 1 empate,
    2 visitante). Começa com o resultado mais provável de cada jogo e muda um jogo (ou dois do mesmo time) de cada vez
    enquanto a soma dos quadrados das diferenças cai; no empate dessa soma, fica o resultado mais provável."""
    W, E = pts[0], pts[1]
    ganho = ((W, 0), (E, E), (0, W))         # pontos do mandante e do visitante para cada resultado
    lp = [[log(max(p, 1e-6)) for p in ps] for _h, _a, ps in jogos]
    res = [max(range(3), key=lambda k: ps[k]) for _h, _a, ps in jogos]
    P = [0.0] * n
    for g, (h, a, _ps) in enumerate(jogos):
        P[h] += ganho[res[g]][0]
        P[a] += ganho[res[g]][1]
    LAMB = 1e-4                               # desempate pela probabilidade, sem pesar na distância

    def custo_troca(mud):                    # mud = [(g, novo)]; variação do custo
        delta = {}
        dl = 0.0
        for g, k in mud:
            h, a, _ = jogos[g]
            o = res[g]
            delta[h] = delta.get(h, 0) + ganho[k][0] - ganho[o][0]
            delta[a] = delta.get(a, 0) + ganho[k][1] - ganho[o][1]
            dl += lp[g][o] - lp[g][k]
        dq = sum((P[t] + x - alvo[t]) ** 2 - (P[t] - alvo[t]) ** 2 for t, x in delta.items())
        return dq + LAMB * dl, delta

    por_time = [[] for _ in range(n)]
    for g, (h, a, _ps) in enumerate(jogos):
        por_time[h].append(g)
        por_time[a].append(g)

    def aplica(mud, dt):
        for g, k in mud:
            res[g] = k
        for t, x in dt.items():
            P[t] += x

    for _ in range(1000):
        mudou = False
        for g in range(len(jogos)):           # um jogo por vez: aplica cada mudança que melhora
            for k in range(3):
                if k != res[g]:
                    c, dt = custo_troca([(g, k)])
                    if c < -1e-9:
                        aplica([(g, k)], dt)
                        mudou = True
        if mudou:
            continue
        melhor = (-1e-9, None, None)          # nenhuma mudança simples melhora: tenta dois jogos de um mesmo time
        for t in range(n):
            gs = por_time[t]
            for i in range(len(gs)):
                for j in range(i + 1, len(gs)):
                    for k1 in range(3):
                        for k2 in range(3):
                            if k1 == res[gs[i]] or k2 == res[gs[j]]:
                                continue
                            c, dt = custo_troca([(gs[i], k1), (gs[j], k2)])
                            if c < melhor[0]:
                                melhor = (c, [(gs[i], k1), (gs[j], k2)], dt)
        if melhor[1] is None:
            break
        aplica(melhor[1], melhor[2])
    V = [0] * n
    Em = [0] * n
    for g, (h, a, _ps) in enumerate(jogos):
        if res[g] == 0:
            V[h] += 1
        elif res[g] == 2:
            V[a] += 1
        else:
            Em[h] += 1
            Em[a] += 1
    return [int(round(x)) for x in P], V, Em, res
