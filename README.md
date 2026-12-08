# Simuladores esportivos

Simulações Monte Carlo (10.000 sorteios) de três competições de 2026, com página interativa para cada uma.

| Simulador | Pasta | Página no Claude |
|---|---|---|
| NFL 2026 (temporada regular e playoffs) | [`nfl/`](nfl/) | https://claude.ai/artifact/QE1PmwXQbA7DPPtqNiuRN5 |
| Brasileirão Série A 2026 | [`brasileirao/`](brasileirao/) | https://claude.ai/artifact/8nuGWvjn5ydqebk11yx2jr |
| Champions League 2026/27 (fase de liga) | [`champions/`](champions/) | https://claude.ai/artifact/1RfgVt7oMWNgWwkpdNVPe9 |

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

Atualização automática (desde 08/12/2026): as tarefas agendadas que atualizam as páginas no Claude também enviam cada atualização para este repositório, e o site acompanha em 1 a 2 minutos.
