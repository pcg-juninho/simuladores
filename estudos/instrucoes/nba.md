# NBA

Leia também `comum.md` e `logos.md`. Só entram o All-Star Game, os jogos do play-in, todos os jogos dos playoffs e as finais. A temporada regular não entra, nem os jogos entre o All-Star e o play-in. Jogos "se necessário" só entram quando confirmados.

## Pesquisa
- Situação da série (ou do play-in, com o que está em jogo), seeds, resultados anteriores da série, lesões e status, prováveis titulares, principais jogadores com médias, confronto tático, probabilidade (`mcp__widgets__fetch_sports_data`, league "nba", ou odds convertidas com fonte), spread, arena, horário e onde assistir.
- No All-Star Game: formato, elencos e capitães, titulares, brasileiros se houver, histórico recente e o MVP palpitado.

## Conteúdo principal (layout padrão de comum.md)
- Placar da série desenhado (bolinhas por jogo vencido), cinco titulares prováveis de cada lado e comparação de números em barras (pontos, rebotes, assistências, aproveitamento).
- Cores: NBA conforme a tabela de comum.md, com os logos das franquias.
- Use sempre o layout de jogo de comum.md (campo `times`), seguindo `estudos/exemplos/nba_exemplo.json`. Logos em `estudos/logos/nba/` (chave "nba" de `estudos/logos/indice.json`) e `logo_competicao` "estudos/logos/competicoes/nba.png". Preencha `serie` com o placar da série, `duelo` com as duas estrelas, `titulares` com os cinco prováveis de cada lado, `comparacao` (com `comparacao_titulo`) com pontos, rebotes, assistências e aproveitamento, e `linhas` com spread, total de pontos e moneyline. No play-in e no All-Star, deixe `serie` de fora.
- Etiqueta do tipo: ALL-STAR GAME, PLAY-IN, PLAYOFFS (rodada e conferência) ou FINAIS. Nome: `NBA_<AAAA-MM-DD>_<HHhMM>_<VIS>-at-<MAN>.png`.
