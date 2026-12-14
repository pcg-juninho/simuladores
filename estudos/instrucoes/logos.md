# Logos dos estudos

Os escudos e logos ficam no próprio repositório `pcg-juninho/simuladores`, mantidos pelo GitHub Actions. Nenhuma tarefa deve pesquisar ou baixar logos de outros sites.

1. Clone o repositório público antes de montar a página: `git clone --depth 1 -q https://github.com/pcg-juninho/simuladores /tmp/sim`. Se falhar, tente mais uma vez. Se ainda falhar, siga sem logos.
2. Índices:
   - `/tmp/sim/estudos/logos/indice.json`: chaves "clubes", "selecoes", "nba", "f1", "competicoes" e "apelidos" (caminhos relativos a `/tmp/sim/estudos/logos/`).
   - `/tmp/sim/champions/escudos/escudos.json`: clubes da Champions (relativos a `/tmp/sim/champions/`).
   - `/tmp/sim/nfl/escudos/escudos.json`: 32 franquias da NFL (relativos a `/tmp/sim/nfl/`).
   - `/tmp/sim/logos/champions.png`, `/tmp/sim/logos/nfl.png`: logos das competições.
3. Os nomes estão em inglês, como na ESPN. Compare sem acentos e sem maiúsculas, por apelido e por nome parcial, e confirme que é o clube certo.
4. Desenho com reportlab: `canvas.drawImage(ImageReader(caminho), x, y, w, h, mask='auto', preserveAspectRatio=True)`. Tamanhos típicos: escudo grande de 1,6 cm no cabeçalho; pequeno de 0,6 cm nas barras e no veredito. Sem borda e sem fundo; se um logo escuro cair sobre fundo escuro, use um círculo branco discreto atrás.
5. Se algum logo não existir, use um selo com a sigla nas cores do time (ou uma bandeira desenhada de forma simples, para seleções).
