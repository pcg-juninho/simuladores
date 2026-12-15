# Estudo pré-jogo: Corinthians, Barcelona e Seleção Brasileira

Leia também `comum.md` e `logos.md`. Sempre o time principal masculino. Seleção: não vale Sub-23, Sub-20, olímpica nem feminina.

## Pesquisa
- Várias buscas (português; inglês ou espanhol se o adversário for estrangeiro): prováveis escalações e técnicos, desfalques, lesões e suspensões (inclusive pendurados) dos dois lados, posição e pontos na tabela, últimos cinco resultados, árbitro e VAR, estádio, horário, onde assistir, destaques, chave tática e palpites.
- Seleção: também convocados, o que o técnico indicou nos treinos, ranking FIFA dos dois, confronto direto e contexto (amistoso, Eliminatórias com posição na tabela, fase da Copa).
- Barcelona: pode consultar `mcp__widgets__fetch_sports_data` (scores, team "Barcelona", ligas "la_liga" e "champions_league") para a probabilidade de vitória.

## Conteúdo principal (layout padrão de comum.md)
- Campinho desenhado com as prováveis escalações por formação. O time principal ataca para a direita. Técnicos no topo. Nota de rodapé dizendo que são projeções.
- Use o layout de jogo (campo `times`, com `separador` "x", mandante primeiro) e preencha `campinho` (ver comum.md), seguindo `estudos/exemplos/futebol_exemplo.json`. Confira as formações e os onze prováveis em pelo menos duas fontes; quando divergirem, siga a mais recente e cite as fontes na `nota`.
- Com o campinho, a página fica cheia: deixe de fora `duelo`, `titulares` e `linhas`, mantenha o veredito em uma linha e a situação do panorama em até duas linhas. Se o script disser que algo não cabe, reduza `campinho.altura` para 150.
- Seleção: nos amistosos, uma linha sobre o que o técnico quer testar.
- Cores: Corinthians, Barcelona e Seleção conforme a tabela de comum.md.
- Nome e legenda: COR, BAR ou SEL, conforme o padrão.
