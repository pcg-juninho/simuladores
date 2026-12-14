# NFL

Leia também `comum.md` e `logos.md`. Só temporada regular, playoffs e Super Bowl (pré-temporada não entra).

## Tipos de estudo
- `nfl` (prime time): jogos de terça, quarta, quinta, sexta, sábado e os de domingo e segunda à noite. Um estudo por jogo.
- `nfl` (internacional, ou playoffs e Super Bowl): um estudo por jogo, em qualquer dia e horário.
- `nfl_faixa` (resumão da faixa de domingo à tarde): um por faixa (13h ET e 16h ET), cobrindo os jogos da faixa que não são internacionais nem de prime time.

## Pesquisa
- Campanhas (V-D-E) e posição na divisão e conferência, últimos resultados, lesões (out, doubtful, questionable), quarterbacks e jogadores-chave com números da temporada, confronto direto recente, linha de aposta (spread e over/under), probabilidade de vitória (`mcp__widgets__fetch_sports_data`, league "nfl", ou odds convertidas com fonte), estádio, clima se for ao ar livre, horário e onde assistir, chave tática.

## Conteúdo principal (layout padrão de comum.md)
- Jogo individual: duelo de quarterbacks, comparação da temporada em barras (pontos feitos e sofridos, jardas, turnovers), spread e over/under. Etiqueta do tipo: THURSDAY NIGHT, SUNDAY NIGHT, MONDAY NIGHT, JOGO INTERNACIONAL, PLAYOFFS ou SUPER BOWL.
- Resumão de faixa: grade de cartões, um por jogo, com logos, campanhas, favorito e spread, uma linha de destaque ou lesão e o palpite. No fim, "Jogo da faixa".
- Cores: NFL conforme a tabela de comum.md, com os logos das franquias.
- Jogo individual: use sempre o layout de jogo de comum.md (campo `times`), seguindo `estudos/exemplos/nfl_exemplo.json`. Logos em `nfl/escudos/` (índice `nfl/escudos/escudos.json`) e `logo_competicao` "logos/nfl.png". Preencha `qbs` com os quarterbacks titulares, `comparacao` com pontos feitos e sofridos por jogo, jardas feitas e sofridas por jogo e saldo de turnovers, e `linhas` com spread, over/under, moneyline e clima.
- Nome: `NFL_<AAAA-MM-DD>_<HHhMM>_<VIS>-at-<MAN>.png`, ou `NFL_<AAAA-MM-DD>_<HHhMM>_faixa.png` no resumão de faixa.
