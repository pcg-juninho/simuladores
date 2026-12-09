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

- **Champions** (desde 09/12/2026): `.github/workflows/atualiza-champions.yml` roda todo dia às 00h05 e às 08h05 de Brasília. O script `scripts/atualiza_champions.py` busca os resultados na API do football-data.org (chave no segredo `FOOTBALL_DATA_TOKEN`) e as cotações 1X2 dos jogos dos próximos 7 dias (DraftKings, via placar público da ESPN), atualiza o `dados.json`, roda a simulação e publica. Modelo v7: nos jogos com cotação, o gol esperado é 50% modelo + 50% mercado. Se a fonte usar um nome de time diferente, acrescente em `scripts/apelidos_champions.json`.
- **NFL** (desde 09/12/2026): `.github/workflows/atualiza-nfl.yml` roda todo dia às 08h20 e às 14h20 de Brasília. O script `scripts/atualiza_nfl.py` busca placares e linhas de aposta (spread da DraftKings) no placar público da ESPN, atualiza o `dados.json` (campanha, divisão, conferência, sequência, histórico de previsões), roda a simulação e publica. Nos jogos com linha, a margem esperada é 50% modelo + 50% linha.

Para rodar na hora: aba **Actions**, escolha o simulador e clique em **Run workflow**. Se uma execução falhar, o GitHub avisa por e-mail.
