# Regras comuns a todos os estudos

Usuário: Juninho, fala português. Todos os estudos são imagens PNG para postar. Este arquivo define o padrão visual e de entrega; os arquivos de cada tipo definem só o conteúdo.

## Pesquisa e horários
- Faça as buscas necessárias sobre o evento (escalações, desfalques, forma, tabela, árbitro, estádio, onde assistir no Brasil, palpites da imprensa).
- Todo horário vai para Brasília (UTC-3). Agregadores às vezes mostram UTC ou CET: converta. Só aceite um horário quando duas fontes confiáveis o confirmarem, ou quando a fonte for oficial. Se houver remarcação, vale o horário novo.
- Probabilidades: use um modelo publicado ou odds convertidas em probabilidades implícitas, com a fonte indicada. Se não houver nada, rotule "Estimativa do comentarista".

## Layout padrão (vale para todos os estudos)
- Página A4 em retrato, uma página só, sem sobreposição e sem grande espaço vazio.
- Visual de cada liga (desde 25/12/2026): NFL, Champions, NBA, Brasileirão e Premier League saem com as cores e fontes da liga, iguais às dos simuladores do site; F1 em preto e vermelho; Seleção nas cores da CBF (Eliminatórias/Copa América e Copa do Mundo com o visual da competição); Corinthians e Barcelona com o visual da competição do jogo (LaLiga, Copa do Rei, Supercopa da Espanha, Paulistão, Copa do Brasil, Supercopa do Brasil, Libertadores, Sul-Americana, Recopa, Mundial de Clubes). Amistoso de Corinthians ou Barcelona (ou competição sem tema) sai nas cores do clube. Os demais casos ficam no visual padrão abaixo, com Helvetica. O script escolhe sozinho pela competição (`tipo`/`competicao`), sem campo novo no JSON (detalhes em `scripts/tema_estudo.py`). Sem caracteres sobrescritos Unicode. Títulos de 20 pt ou mais, texto de 9 a 10 pt. Nenhum texto menor que 7 pt.
- Blocos sempre nesta ordem:
  1. **Cabeçalho** em fundo #111827: linha 1 com a competição ou fase em dourado (#F2B705); linha 2 com o título grande (ex.: "MANDANTE x VISITANTE") e os escudos ou logos ao lado; linha 3 com local, data e a competição; selo à direita com o horário de Brasília e os canais.
  2. **Faixa fina** com as cores da competição (tabela abaixo).
  3. **Panorama**: barra de probabilidade e situação (tabela, ranking, campanha ou forma nos últimos cinco jogos, em bolinhas V/E/D).
  4. **Conteúdo principal**: o que muda por tipo (campinho, grade de cartões, grade de resultados, barras, grid).
  5. **Departamento médico** (desfalques e suspensões, quando houver) e **A chave** (parágrafo curto).
  6. **De olho neles**: três cartões com jogadores-chave.
  7. **Veredito do comentarista**: caixa escura com análise curta e o placar ou palpite em dois blocos coloridos.
  8. **Rodapé obrigatório**: "Informações apuradas em DD/MM/AAAA, às HHh (Brasília), antes do início" + lista de fontes.

## Cores por competição (faixa e destaques)
| Competição | Cor principal | Cor de destaque |
|---|---|---|
| Corinthians | #000000 | #D9D9D9 |
| Barcelona | #A50044 | #004D98 |
| Seleção Brasileira | #009C3B | #FFDF00 |
| UEFA Champions League | #0A1A4A | #3FA9F5 |
| NFL | #0B1B3F | #D50A0A |
| NBA | #0F172A | #C2410C |
| Fórmula 1 | #15151E | #E10600 |
| Premier League | #3D195B | #00FF85 |
| Resumão | #111827 | #16A34A |

Quando o time tiver cor própria no jogo, use as cores reais do clube ou da seleção.

## Nome do arquivo e legenda (padrão)
- Arquivo: `<COMPETICAO>_<AAAA-MM-DD>_<HHhMM>_<titulo-resumido>.png`, em que COMPETICAO é uma sigla: `COR`, `BAR`, `SEL`, `UCL`, `PL`, `NFL`, `NBA`, `F1` ou `RESUMAO`. Use sem acentos e sem espaços.
- Legenda: `<Competição> • <Partida> • <HHhMM> (Brasília) • Palpite: <X a Y>` (nos resumões, troque o palpite pelo destaque), seguida de três hashtags da competição (ex.: #NFL #Steelers #Jaguars). Inclua também, no campo `legenda` do JSON, um texto alternativo curto da imagem (uma frase com o título e o palpite).

## Como gerar o PNG (padrão atual)
1. Monte um JSON com os campos do estudo (modelo em `estudos/exemplos/nfl_exemplo.json`). Textos curtos, sem código de desenho.
2. Gere o PNG com `python3 scripts/render_estudo.py entrada.json saida.png`. O script recusa o JSON se faltar campo obrigatório ou se ainda houver placeholder entre colchetes, e devolve o motivo.

## Campos do JSON (obrigatórios marcados com *)
- `tipo`*: nfl, nba, f1, ucl, cor, bar, sel ou resumao (só para registro).
- `competicao`*, `subtitulo`, `titulo`*, `local`, `canais`.
- `horario_brt`*: hora do envio, no formato "22h15". `data`*: "DD/MM/AAAA".
- `cor`* e `cor_destaque`*: cores em hexadecimal, da tabela acima.
- `panorama`: `prob` (lista de números, ex.: [55, 25, 20]), `rotulos` (mesma ordem), `situacao` (texto curto).
- `conteudo`: `titulo`, `texto` e `itens` (lista de frases curtas).
- `departamento_medico`: lista de linhas. `chave`: parágrafo curto.
- `de_olho`: lista de até três itens com `nome`, `time` e `texto`.
- `veredito`: `texto`, `placar` (`A` e `B`) e `rotulos` (ex.: ["PIT", "JAX"]).
- `rodape`*: `data_apuracao`, `hora` e `fontes` (lista). Cada fonte deve trazer o nome do site e o endereço, por exemplo "ESPN (espn.com/nfl/...)".
- `legenda`*: a legenda padrão, em uma linha.

### Layout de jogo (dois times, com logos)
Se o JSON tiver `times`, o script usa o layout de jogo: logos no cabeçalho, barra de probabilidade nas cores dos times, forma em bolinhas, cartões, barras lado a lado e placar com logos. Use esse layout sempre que o estudo for um jogo entre dois times. Campos (todos opcionais; o bloco some se faltar):
- `times`: dois itens, visitante primeiro, cada um com `sigla`, `nome` (em maiúsculas), `cor` e `cor2` (cores reais do time), `logo` (caminho relativo à raiz do repositório, tirado dos índices de `logos.md`), `campanha`, `posicao` (curta, até uns 25 caracteres) e `forma` (lista "V", "E" ou "D", do mais antigo ao mais recente).
- `logo_competicao`: ex.: "logos/nfl.png".
- `panorama.fonte_prob`: fonte da probabilidade (aparece embaixo da barra).
- `qbs`: dois cartões na ordem de `times`, com `nome`, `linha` (números da temporada) e `detalhe` (uma linha curta). O título vem de `conteudo.titulo`.
- `comparacao`: lista com `rotulo`, `a`, `b` (números), `fmt` (ex.: "{:.1f}") e `maior_melhor` (false quando menor é melhor, como pontos sofridos).
- `linhas`: até quatro caixas com `rotulo` e `valor` (ex.: spread, over/under, moneyline, clima).
- `veredito.extra`: linha curta embaixo de "PALPITE" (ex.: "Under 37,5").
- `panorama.prob` aceita dois valores (vitória A, vitória B) ou três (vitória A, empate, vitória B, no futebol).
- `duelo`: igual a `qbs`, para outros esportes (ex.: duelo de estrelas na NBA).
- `serie`: placar de série em bolinhas, com `titulo`, `a`, `b` e `para_vencer` (ex.: 4 na melhor de 7).
- `titulares`: `titulo`, `a` e `b` (listas de até cinco nomes, ex.: "Jalen Brunson (PG)").
- `campinho` (futebol): campo desenhado com as prováveis escalações por formação. Campos: `titulo` (padrão "Prováveis escalações"), `principal` (sigla do time principal, que fica à esquerda e ataca para a direita; sem ele, vale a sigla igual a `tipo`), `nota` (rodapé do campo dizendo que são projeções, com as fontes) e `escalacoes`, dois itens na mesma ordem de `times`, cada um com `formacao` (ex.: "4-2-3-1"), `tecnico` e `jogadores` (11 nomes curtos: goleiro primeiro, depois cada linha da defesa para o ataque, e dentro de cada linha da direita para a esquerda do time, lateral-direito primeiro). A soma da formação mais o goleiro tem de dar 11. Opcional: `altura` do campo em pontos (padrão 178; use 150 a 160 se faltar espaço). Com `campinho`, o bloco `titulares` é ignorado. Use nomes curtos (ex.: "Diego González", "Pinilla"); se um nome sobrepuser outro, o script usa só o sobrenome e, se ainda assim não couber, recusa o JSON.
- `comparacao_titulo`: título das barras (padrão "TEMPORADA LADO A LADO").
- `separador`: o que vai entre os nomes no cabeçalho ("@" por padrão).
Textos curtos: se o script disser que algo não cabe, encurte os textos (veredito em uma linha, médico em duas linhas por time) ou tire o bloco menos importante.

### Layout de grade (vários jogos, com escudos)
Se o JSON tiver `jogos`, o script desenha uma grade de cartões, um por jogo, com escudos, siglas, placar ou palpite, linha de informação, barra de probabilidade e nota. O jogo com `destaque: true` sai em cartão largo com o selo "JOGO DO DIA", e o veredito usa os escudos dele.
- `jogos`: lista com `a` e `b` (mandante primeiro, no futebol; cada um com `sigla`, `nome`, `cor`, `cor2`, `logo` e, opcional, `forma` com os últimos 5 em V/E/D, que sai em bolinhas embaixo da sigla), `info` (ex.: "17h • Emirates"), `prob` (2 ou 3 valores), `palpite` ou `placar` (ex.: "2 x 1"), `nota` (uma linha curta, ex.: autores dos gols) e `destaque`.
- `veredito.titulo` troca o título da caixa escura (ex.: "Análise do comentarista"); sem `placar`, a caixa traz só o texto. `veredito.rotulo_placar` troca a palavra "PALPITE".
- `rodape.texto` substitui a frase padrão do rodapé (ex.: no resumão da rodada).
- Sem `departamento_medico`, "A chave" ocupa a largura toda (e vice-versa).
Cabem até nove jogos (um destaque e oito na grade) com os outros blocos curtos.

Use somente texto. Se um dado não foi confirmado, não o invente e não o publique: escreva o valor entre colchetes, como "[dado a confirmar]". O script recusa o JSON enquanto houver colchetes, então o estudo não sai até o dado ser confirmado.

## Entrega
1. O PNG já sai em alta resolução (200 dpi) pelo script.
2. Envie SOMENTE o PNG com `SendUserFile` (status "proactive"), com a legenda padrão. Nunca envie o PDF.
3. Logo depois, envie um aviso com `PushNotification` (status "proactive"), em português, com menos de 200 caracteres. Esse é o único canal de notificação. Não use Telegram, e-mail nem mensagem a terceiros.
4. A resposta final é uma linha curta em português, seguida de `<routine_summary>...</routine_summary>` com o resumo (menos de 200 caracteres).
5. Se o PNG não puder ser gerado (o script recusou o JSON ou faltou algum dado), envie um `PushNotification` (status "proactive") no formato "Estudo NÃO gerado: <evento>. Motivo: <motivo curto>." e não envie nada mais.
