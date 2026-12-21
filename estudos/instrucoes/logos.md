# Logos dos estudos

Os escudos e logos ficam no próprio repositório `pcg-juninho/simuladores`, mantidos pelo GitHub Actions. Nenhuma tarefa deve pesquisar ou baixar logos de outros sites.

1. Clone o repositório público antes de montar a página: `git clone --depth 1 -q https://github.com/pcg-juninho/simuladores /tmp/sim`. Se falhar, tente mais uma vez. Se ainda falhar, siga sem logos.
2. Índices:
   - `/tmp/sim/estudos/logos/indice.json`: chaves "clubes", "selecoes", "nba", "f1", "competicoes" e "apelidos" (caminhos relativos a `/tmp/sim/estudos/logos/`).
   - `/tmp/sim/champions/escudos/escudos.json`: clubes da Champions (relativos a `/tmp/sim/champions/`).
   - `/tmp/sim/nfl/escudos/escudos.json`: 32 franquias da NFL (relativos a `/tmp/sim/nfl/`).
   - `/tmp/sim/logos/champions.png`, `/tmp/sim/logos/nfl.png`: logos das competições.
3. **Escudo de clube: use sempre `scripts/acha_logo.py` com a competição do jogo.** Há clubes diferentes com o mesmo nome (Liverpool da Inglaterra e do Uruguai, Guarani de Campinas e Guaraní do Paraguai, entre outros), então o escudo nunca é escolhido só pelo nome. Rode, para cada time:
   `python3 /tmp/sim/scripts/acha_logo.py "<nome do time>" --competicao "<competição do jogo>"`
   (ex.: `--competicao "Premier League"`, `"Libertadores"`, `"Brasileirão"`, `"Série B"`, `"Champions League"`). Se a competição não estiver no índice (ex.: FA Cup, amistoso), passe o país do clube: `--pais inglaterra`. O caminho impresso vai direto no campo `logo`. Saída 2 quer dizer nome ambíguo: o script lista as opções com país e competições; escolha pelo país do clube que está jogando, nunca no chute. Saída 1: sem escudo, use o selo com a sigla.
   - No índice, `por_competicao` lista os escudos de cada competição e `homonimos` lista os clubes de mesmo nome, cada um com país e arquivo próprio (ex.: `clubes/liverpool-inglaterra.png` e `clubes/liverpool-uruguai.png`). Nomes em `homonimos` não ficam em `clubes`.
   - Para seleções, NBA, F1 e NFL os nomes estão em inglês, como na ESPN. Compare sem acentos e sem maiúsculas, por apelido e por nome parcial, e confirme que é o time certo.
   - Antes de gerar o PNG, olhe o escudo escolhido de cada clube e confirme que é o clube que está jogando.
4. Desenho com reportlab: `canvas.drawImage(ImageReader(caminho), x, y, w, h, mask='auto', preserveAspectRatio=True)`. Tamanhos típicos: escudo grande de 1,6 cm no cabeçalho; pequeno de 0,6 cm nas barras e no veredito. Sem borda e sem fundo; se um logo escuro cair sobre fundo escuro, use um círculo branco discreto atrás.
5. Se algum logo não existir, use um selo com a sigla nas cores do time (ou uma bandeira desenhada de forma simples, para seleções).
