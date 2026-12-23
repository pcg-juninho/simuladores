# Premier League: estudo do dia (`premier_dia`)

Leia também `comum.md` e `logos.md`. Criado em 22/12/2026 para o Boxing Day (pedido do Juninho); serve para qualquer dia de Premier League que entrar na agenda por `agenda/extras.json`.

## Conteúdo
- Todos os jogos da Premier League do dia (até nove), com horário de Brasília, estádio no jogo do dia e posições na tabela (ex.: "9h30 • 7º x 5º"). Inglaterra no inverno = UTC+0, então Brasília = horário de Londres − 3h.
- Confira a lista de jogos e os horários em duas fontes antes de montar (jogos mudam por causa da TV). Se um jogo foi adiado, tire-o e ajuste o título ("6 JOGOS").
- Jogo do dia (`destaque: true`): o de maior peso na tabela; ele leva `nota` de uma linha e o veredito.
- Cada time leva `forma` (últimos 5 jogos na liga, V/E/D, do mais antigo ao mais recente). Atenção: sites mostram a forma em ordens diferentes (VAVEL do mais antigo ao mais recente; Goal do mais recente ao mais antigo). Confirme a ordem conferindo o último resultado de um time.
- `prob` em três valores (mandante, empate, visitante): cotações 1X2 convertidas em probabilidade (inverso da cotação, normalizado para 100), com a casa e a data no `conteudo.texto` e nas fontes.
- Sem `nota` nos cartões pequenos (não cabe); curiosidades vão em `chave`.
- `departamento_medico`: suspensos e desfalques confirmados (ex.: dados do FPL).
- Onde assistir no Brasil (temporada 2026/27): Disney+ tem todos os 380 jogos; a ESPN passa jogos escolhidos por rodada e a CazéTV um por rodada (YouTube). Só escreva ESPN ou CazéTV para um jogo se uma fonte brasileira confirmar para esta data; senão, "no Brasil, Disney+ (todos); ESPN e CazéTV a confirmar".

## Layout
Layout de grade de `comum.md` (campo `jogos`, mandante primeiro), modelo em `estudos/exemplos/premier_dia_exemplo.json` (dados reais da prévia de 22/12/2026: atualize tudo no dia). Escudos sempre com `python3 scripts/acha_logo.py "<time>" --competicao "Premier League"` (Liverpool = `liverpool-inglaterra.png`). `logo_competicao`: "estudos/logos/competicoes/premier-league.png". Cores: Premier League #3D195B e #00FF85. `horario_brt` = início do primeiro jogo.

## Nome e legenda
- Arquivo: `PL_<AAAA-MM-DD>_<HHhMM do primeiro jogo>_<resumo>.png` (ex.: `PL_2026-12-26_09h30_boxing-day.png`).
- Legenda: `Premier League • <resumo> (<n> jogos) • <HHhMM> (Brasília) • Jogo do dia: <Mandante X x Y Visitante>` + #PremierLeague e mais duas hashtags.
