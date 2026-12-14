# NFL

Leia também `comum.md` e `logos.md`. Só temporada regular, playoffs e Super Bowl (pré-temporada não entra).

## Tipos de estudo
- `nfl` (prime time): jogos de terça, quarta, quinta, sexta, sábado e os de domingo e segunda à noite. Um estudo por jogo.
- `nfl` (internacional, ou playoffs e Super Bowl): um estudo por jogo, em qualquer dia e horário.
- `nfl_faixa` (resumão da faixa de domingo à tarde): um por faixa (13h ET e 16h ET), cobrindo os jogos da faixa que não são internacionais nem de prime time.

## Pesquisa
- Campanhas (V-D-E) e posição na divisão e conferência, últimos resultados, lesões (out, doubtful, questionable), quarterbacks e jogadores-chave com números da temporada, confronto direto recente, linha de aposta (spread e over/under), probabilidade de vitória (`mcp__widgets__fetch_sports_data`, league "nfl", ou odds convertidas com fonte), estádio, clima se for ao ar livre, horário e onde assistir, chave tática.

## Página — jogo individual
- Cabeçalho escuro (#0B1B3F) com detalhe vermelho (#D50A0A) e o logo da NFL. Etiqueta do tipo (THURSDAY NIGHT, SUNDAY NIGHT, MONDAY NIGHT, JOGO INTERNACIONAL, PLAYOFFS, SUPER BOWL etc.), "VISITANTE @ MANDANTE" com logos e cores reais, campanhas, estádio e selo com horário de Brasília.
- Barra de probabilidade, spread e over/under; cartões "Duelo de quarterbacks" e "De olho neles"; "Departamento médico"; "A chave do jogo"; comparação de números da temporada em barras (pontos feitos e sofridos, jardas, turnovers); "Veredito do comentarista" com o placar do palpite.
- Nome: `NFL_<VIS>_at_<MAN>_AAAA-MM-DD.png`. Legenda: "NFL: X @ Y — hoje às HHh • Palpite: ...".

## Página — resumão de faixa
- Cabeçalho com o logo da NFL e "NFL • DOMINGO • FAIXA DAS HHhMM (Brasília) • SEMANA X".
- Grade de cartões, um por jogo, com logos, campanhas, favorito e spread, uma linha de destaque ou lesão e o palpite. No fim, "Jogo da faixa" e "Veredito do comentarista" com duas ou três frases.
- Nome: `NFL_Domingo_<HHhMM>_AAAA-MM-DD.png`. Legenda: "NFL: faixa das HHh — N jogos • Jogo da faixa: ...".
