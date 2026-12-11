# Simuladores esportivos

Simulações Monte Carlo (10.000 sorteios) de duas competições da temporada 2026, com página interativa para cada uma.

| Simulador | Pasta | Site |
|---|---|---|
| NFL 2026 (temporada regular e playoffs) | [`nfl/`](nfl/) | https://pcg-juninho.github.io/simuladores/nfl/ |
| Champions League 2026/27 (fase de liga) | [`champions/`](champions/) | https://pcg-juninho.github.io/simuladores/champions/ |

Desde 09/12/2026 os simuladores ficam só aqui (as páginas no Claude foram excluídas).

Cada pasta tem:

- `index.html`: a página pronta (abre direto no navegador)
- `dados.json`: classificação, jogos e resultados usados na simulação
- `simula.py`: o script que roda a simulação e gera a página

## Como rodar

```bash
python3 simula.py dados.json pasta_saida
```

Modelo: **Padrão dos Simuladores v6 (23/11/2026)**. A explicação completa das regras está no cabeçalho de cada `simula.py` e na seção "Como a simulação funciona" de cada página.

Os resultados são estimativas, não previsões.

Site: https://pcg-juninho.github.io/simuladores/

Atualização automática (GitHub Actions, sem depender do Claude):

- **Champions** (desde 09/12/2026): `.github/workflows/atualiza-champions.yml` roda a cada 6 horas (02h05, 08h05, 14h05 e 20h05 de Brasília). O script `scripts/atualiza_champions.py` busca os resultados na API do football-data.org (chave no segredo `FOOTBALL_DATA_TOKEN`) e as cotações 1X2 dos jogos dos próximos 7 dias (DraftKings, via placar público da ESPN), atualiza o `dados.json`, roda a simulação e publica. Modelo v7: nos jogos com cotação, o gol esperado é 50% modelo + 50% mercado. Se a fonte usar um nome de time diferente, acrescente em `scripts/apelidos_champions.json`.
- **NFL** (desde 09/12/2026): `.github/workflows/atualiza-nfl.yml` roda a cada 6 horas (02h20, 08h20, 14h20 e 20h20 de Brasília). O script `scripts/atualiza_nfl.py` busca placares e linhas de aposta (spread da DraftKings) no placar público da ESPN, atualiza o `dados.json` (campanha, divisão, conferência, sequência, histórico de previsões), roda a simulação e publica. Nos jogos com linha, a margem esperada é 50% modelo + 50% linha.

Para rodar na hora: aba **Actions**, escolha o simulador e clique em **Run workflow**. Se uma execução falhar, o GitHub avisa por e-mail.

Conferência dos placares (desde 09/12/2026): cada placar só entra quando duas fontes concordam (Champions: football-data.org e ESPN; NFL: ESPN e TheSportsDB). Se só uma fonte publicou, o script espera; depois de 6 horas sem a segunda fonte, o placar entra marcado como "conferido em uma fonte só". Se as fontes discordam, o jogo fica de fora e o GitHub avisa por e-mail.

Simulador da NFL (desde 11/12/2026): na aba **Simulador** dá para escolher vencedor, **Empate** ou digitar o **placar** de cada jogo. Ao clicar num resultado, o placar é preenchido sozinho (placar projetado; zebra vence por 3; empate no meio-termo), como na Champions. Empate conta meia vitória (também na divisão e na conferência); com placar, o saldo de pontos usa a diferença digitada.

Melhorias de 11/12/2026:

- **NFL, desempate oficial**: seeds (nas 10.000 temporadas e no Simulador) pela regra da liga: confronto direto, divisão, jogos comuns, conferência, força das vitórias, força da tabela, saldo e sorteio. Usa `nfl/resultados.json` para os confrontos já disputados. Placar igual no tempo normal vira empate só em 1 de cada 10 jogos (nos outros, a prorrogação decide).
- **O que cada time precisa** e **Jogos que mais mexem** (NFL e Champions): chances condicionadas ao resultado de cada jogo da próxima semana/rodada.
- **Evolução das chances**: `historico_chances` no `dados.json` ganha uma entrada a cada atualização com resultado novo (com o histórico anterior recuperado do Git).
- **Compartilhar palpite**: "Copiar link do palpite" no Simulador gera um link `#p=...` que abre o palpite em outro aparelho.
- **Layout**: topo compacto, abas presas no topo, tabela enxuta no celular, cartões de jogo menores agrupados por horário, barra fixa com o resultado do Simulador no celular, página inicial com resumo dos dois simuladores.
