# Resumão de segunda-feira

Leia também `comum.md` e `logos.md`. Resumo de resultados do último fim de semana (sexta a domingo), não de prévias.

## Pesquisa
1. NFL: todos os jogos já disputados (Thursday Night, sexta e sábado se houver, domingo e Sunday Night). Placar final, campanhas, dois ou três destaques e seeds 1 a 7 de cada conferência. Monday Night só como aviso.
2. F1: só se houve corrida no fim de semana (GP, vencedor, pódio, pole, volta mais rápida, Sprint se houve, brasileiros, top 5 de pilotos e top 3 de construtores).
3. Futebol brasileiro: só os 12 grandes (Flamengo, Fluminense, Vasco, Botafogo, Corinthians, Palmeiras, São Paulo, Santos, Grêmio, Internacional, Atlético-MG e Cruzeiro). Competição, adversário, placar, autores dos gols e posição na tabela. Quem não jogou aparece como "não jogou".
4. Futebol europeu: Manchester City, Manchester United, Liverpool, Arsenal, Chelsea, Tottenham, Barcelona, Real Madrid, Atlético de Madrid, PSG, Inter, Juventus, Milan, Como, Borussia Dortmund e Bayern de Munique. Mesmo formato do item 3, agrupado por país.
5. NBA: só se houve All-Star, play-in ou playoffs. Na temporada regular, não entra.
6. Data FIFA (jogos oficiais de seleções na janela de quinta a domingo): bloco "Destaques das seleções", com o Brasil primeiro e depois as demais campeãs do mundo e resultados marcantes. Esse bloco substitui o futebol europeu e o brasileiro quando os clubes não jogaram. Se as ligas europeias estiverem paradas, deixe só uma faixa "Ligas europeias voltam DD/MM".

## Página (layout do resumão, desde 25/12/2026)
- Monte o JSON no formato de `estudos/exemplos/resumao_exemplo.json` (resumão real de 18 a 20/12/2026) e gere com `python3 scripts/render_estudo.py entrada.json saida.png`. O JSON com `blocos` usa `scripts/render_resumao.py`; não desenhe o PNG por conta própria.
- Título "RESUMÃO DO FIM DE SEMANA", `periodo` "DD a DD/MM/AAAA" e `destaque` (destaque da semana) no cabeçalho.
- Um bloco por categoria, na ordem da pesquisa. `comp` dá a cor e a fonte da faixa (as mesmas dos simuladores e dos estudos): "nfl", "f1", "nba", "europa", "brasileirao" (ou "brasil"), "selecoes". NFL e NBA usam `jogos` (grade de placares com campanhas); futebol usa `grupos`, um por país ou campeonato, cada um com o `comp` da liga ("premier", "laliga", "seriea", "bundesliga", "ligue1", "champions", "brasileirao", "paulistao", "copadobrasil", "libertadores", "sulamericana") e o logo de `estudos/logos/competicoes/`. Escudos sempre com `scripts/acha_logo.py`. Seeds, destaques e tabelas vão em `caixas`; aviso curto em `texto`.
- Notas dos jogos de futebol em até duas linhas curtas (autores dos gols e posição). Se o script disser que algo não cabe, encurte notas e destaques antes de tirar um bloco.
- `analise`: "Análise do comentarista" em três frases (melhor do fim de semana, decepção, o que vem pela frente).
- `rodape.texto`: "Resultados do fim de semana de DD a DD/MM/AAAA • Informações apuradas em DD/MM/AAAA, às HHh (Brasília)"; `rodape.fontes`: lista de fontes.
- Nome: `RESUMAO_<AAAA-MM-DD>_<HHhMM>_fim-de-semana.png`.
- Se não houve nada no período, encerre sem enviar nada.
- Destaque da semana por critério fixo: o resultado com a maior zebra, isto é, a maior diferença entre a probabilidade pré-jogo do vencedor e o resultado previsto. Se não houver probabilidade pré-jogo confirmada, use o jogo mais decidido em cima da hora e diga o critério no rodapé.
