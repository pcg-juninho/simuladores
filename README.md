# Tabelas e simuladores

Simulações Monte Carlo (50.000 sorteios desde 14/12/2026; antes 10.000) com página interativa para cada competição, e as tabelas da Fórmula 1.

| Página | Pasta | Site |
|---|---|---|
| Fórmula 1 (tabelas e simulador de palpites) | [`f1/`](f1/) | https://pcg-juninho.github.io/simuladores/f1/ |
| NFL 2026 (temporada regular e playoffs) | [`nfl/`](nfl/) | https://pcg-juninho.github.io/simuladores/nfl/ |
| College Football 2026 (playoff, bowls e conferências) | [`cfb/`](cfb/) | https://pcg-juninho.github.io/simuladores/cfb/ |
| Champions League 2026/27 (fase de liga e mata-mata) | [`champions/`](champions/) | https://pcg-juninho.github.io/simuladores/champions/ |
| NBA 2026-27 (temporada regular, play-in e playoffs) | [`nba/`](nba/) | https://pcg-juninho.github.io/simuladores/nba/ |
| Paulistão Série A1 2027 (1ª fase e mata-mata) | [`paulistao/`](paulistao/) | https://pcg-juninho.github.io/simuladores/paulistao/ |
| Copa do Brasil 2027 (sorteio fase a fase, 128 clubes) | [`copadobrasil/`](copadobrasil/) | https://pcg-juninho.github.io/simuladores/copadobrasil/ |
| Fórmula 2 2027 (palpites, calendário e equipes) | [`f2/`](f2/) | https://pcg-juninho.github.io/simuladores/f2/ |
| Brasileirão Série A 2027 (começa em 27/01/2027) | [`brasileirao/`](brasileirao/) | https://pcg-juninho.github.io/simuladores/brasileirao/ (aparece quando a tabela sair) |

Desde 09/12/2026 os simuladores ficam só aqui (as páginas no Claude foram excluídas).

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

Atualização automática (GitHub Actions, sem depender do Claude):

- **Champions** (desde 09/12/2026): `.github/workflows/atualiza-champions.yml` (agenda por jogo desde 14/12/2026, ver abaixo). O script `scripts/atualiza_champions.py` busca os resultados na API do football-data.org (chave no segredo `FOOTBALL_DATA_TOKEN`) e as cotações 1X2 dos jogos dos próximos 7 dias (DraftKings, via placar público da ESPN), atualiza o `dados.json`, roda a simulação e publica. Modelo v7: nos jogos com cotação, o gol esperado é 50% modelo + 50% mercado. Se a fonte usar um nome de time diferente, acrescente em `scripts/apelidos_champions.json`.
- **NFL** (desde 09/12/2026): `.github/workflows/atualiza-nfl.yml` (agenda por jogo desde 14/12/2026, ver abaixo). O script `scripts/atualiza_nfl.py` busca placares e linhas de aposta (spread da DraftKings) no placar público da ESPN, atualiza o `dados.json` (campanha, divisão, conferência, sequência, histórico de previsões), roda a simulação e publica. Nos jogos com linha, a margem esperada é 50% modelo + 50% linha.

Para rodar na hora: aba **Actions**, escolha o simulador e clique em **Run workflow**. Se uma execução falhar, o GitHub avisa por e-mail.

Conferência dos placares (desde 09/12/2026): cada placar só entra quando duas fontes concordam (Champions: football-data.org e ESPN; NFL: ESPN e TheSportsDB). Se só uma fonte publicou, o script espera; depois de 6 horas sem a segunda fonte, o placar entra marcado como "conferido em uma fonte só". Se as fontes discordam, o jogo fica de fora e o GitHub avisa por e-mail.

Simulador da NFL (desde 11/12/2026): na aba **Simulador** dá para escolher vencedor, **Empate** ou digitar o **placar** de cada jogo. Ao clicar num resultado, o placar é preenchido sozinho (placar projetado; zebra vence por 3; empate no meio-termo), como na Champions. Empate conta meia vitória (também na divisão e na conferência); com placar, o saldo de pontos usa a diferença digitada.

Melhorias de 11/12/2026:

- **NFL, desempate oficial**: seeds (nas 10.000 temporadas e no Simulador) pela regra da liga: confronto direto, divisão, jogos comuns, conferência, força das vitórias, força da tabela, saldo e sorteio. Usa `nfl/resultados.json` para os confrontos já disputados. Placar igual no tempo normal vira empate só em 1 de cada 10 jogos (nos outros, a prorrogação decide).
- **O que cada time precisa** e **Jogos que mais mexem** (NFL e Champions): chances condicionadas ao resultado de cada jogo da próxima semana/rodada.
- **Evolução das chances**: `historico_chances` no `dados.json` ganha uma entrada a cada atualização com resultado novo (com o histórico anterior recuperado do Git).
- **Compartilhar palpite**: "Copiar link do palpite" no Simulador gera um link `#p=...` que abre o palpite em outro aparelho.
- **Layout**: topo compacto, abas presas no topo, tabela enxuta no celular, cartões de jogo menores agrupados por horário, barra fixa com o resultado do Simulador no celular, página inicial com resumo dos dois simuladores.

Melhorias de 14/12/2026:

- **Champions, mata-mata pelo regulamento** (`champions/mata_mata.py`): pares de posições no playoff (9º/10º x 23º/24º, 11º/12º x 21º/22º, 13º/14º x 19º/20º, 15º/16º x 17º/18º), vencedores contra 7º/8º, 5º/6º, 3º/4º e 1º/2º nas oitavas, 1º e 2º em lados opostos e os outros pares sorteados um para cada lado; volta em casa para a melhor posição de chave (quem elimina um cabeça herda a posição). Quando a fase de liga acaba (27/01/2027), o simulador continua: lê os confrontos sorteados, as datas e os placares do mata-mata no football-data.org (conferidos na ESPN) e grava em `mata_mata` no `dados.json`. A página abre direto na aba Mata-mata. A ordem completa da chave depois do sorteio das oitavas pode ir em `mata_mata.chave` (8 cabeças na ordem da chave da UEFA); sem ela, os lados ainda não conhecidos são sorteados.
- **NFL, modo playoffs**: quando a temporada regular acaba, os seeds reais saem da classificação final (desempate oficial) e só a chave é simulada; jogos de playoff disputados entram com o resultado real (ESPN + TheSportsDB) e ficam em `playoffs` no `dados.json`. A página abre direto na aba Playoffs, com os jogos de cada rodada.
- **Peso do mercado automático**: cada previsão gravada guarda a chance só do modelo e só do mercado. Com os resultados, o peso do mercado vai para o lado de quem acerta mais (menor Brier), aos poucos (começa em 50%, limite 25% a 85%). A seção "Como a simulação funciona" mostra o Brier do modelo, do mercado e da mistura.
- **50.000 sorteios** (antes 10.000): margem de erro de cada porcentagem cai de cerca de ±1 para ±0,4 ponto.
- **NFL, quarterback**: para os jogos dos próximos 8 dias, o relatório de lesões da ESPN diz se o QB titular (líder de jardas passadas) está fora; o time perde 4 pontos de força (3 se dúvida), só naquele jogo ou até o fim se ele foi para a lista de lesionados. Fica em `qb` no `dados.json` e aparece no cartão do jogo.
- **Agenda por jogo** (`scripts/agenda.py`): as automações acordam de hora em hora, mas só buscam dados quando há jogo que já deve ter acabado e ainda está sem placar, placar esperando a 2ª fonte, jogos nos próximos 7 dias (uma vez por dia, às 09h, para linhas e lesões), mata-mata/playoffs esperando o sorteio (09h) ou a conferência geral de segunda (09h). Placar sai cerca de 2h30 depois do início do jogo, em vez de esperar o próximo horário fixo de 6 em 6 horas.
- **Placar provisório**: se só uma fonte publicou, o jogo já entra na página e na simulação como provisório ("aguardando a 2ª fonte"), sem ser gravado como definitivo (`provisorios` no `dados.json`); quando a segunda fonte confirma, vira definitivo. A regra das 6 horas continua: sem a segunda fonte depois de 6 horas, entra como "conferido em uma fonte só".
- **Issue de alerta**: se uma automação encontra problema (placares diferentes nas fontes, time não reconhecido, erro), ela abre uma issue "Alerta: ..." no repositório (o GitHub avisa por e-mail e no app) e fecha sozinha quando volta a rodar sem problema (`scripts/aviso_issue.sh`).
- **Logos mais leves** (`scripts/imagem.py`): todos os PNGs são gravados com paleta de até 256 cores (libimagequant) e recompressão sem perda (oxipng), só quando o resultado fica visualmente igual. Os 822 logos do repositório caíram de 17,0 MB para 6,5 MB. Os escudos da Champions menores que 160 px são trocados pela maior imagem disponível nas fontes e todos ficam num quadrado de 160 x 160 px.

Mais melhorias de 14/12/2026:

- **Champions, calibração** (`scripts/calibra_champions.py`): teste de volta com os 108 jogos das rodadas 1 a 6, cada um previsto só com o que se sabia antes da rodada. O modelo tinha Brier 0,539 (chutar 1/3 dá 0,667); com peso da fase J/(J+10) em vez de J/(J+6), média de gols de referência 1,6 em vez de 1,45 e mando 1,15 em vez de 1,12, ficou em 0,528. A mudança também melhora as rodadas 5 e 6 quando escolhida só com as rodadas 1 a 4. O Brier alto gravado nas rodadas 5 e 6 (0,684) veio principalmente da 6ª rodada, cheia de zebras. Modelo v9.
- **Brasileirão 2027** (`brasileirao/`, `scripts/atualiza_brasileirao.py`, `.github/workflows/atualiza-brasileirao.yml`): Série A de 27/01 a 01/12/2027, com os 16 que ficaram e Novorizontino, Juventude, Fortaleza e Vila Nova. Enquanto a tabela de 2027 não aparece no football-data.org (competição BSA), a automação confere uma vez por dia e não faz nada; quando aparecer, monta os 380 jogos, gera a página e passa a seguir a agenda por jogo, com placar conferido no football-data.org e na ESPN. Começo de temporada: a força de cada time usa 10 jogos de referência da campanha de 2026 (puxada 1/3 para a média; promovidos com perfil de quem briga contra o rebaixamento). Clássicos tratados como jogos mais equilibrados; mercado com peso automático; 50.000 temporadas. Faixas e desempate do regulamento de 2026 até a CBF publicar o de 2027.

Layout novo (14/12/2026, "estilo app esportivo"): as três páginas e a página inicial usam `comum/app.css` e `comum/app.js`. Abas fixas no topo (Tabela, Jogos, Chances, Playoffs/Mata-mata, Simulador), cartões sem borda, menos cores, escudos nas listas e explicações longas recolhidas em "Como ler". A aba Jogos mostra os jogos da próxima rodada com a chance de cada resultado (ou os próximos jogos do time escolhido no filtro). O Brasileirão ganhou escudos (`brasileirao/escudos/`, copiados de `estudos/logos`).

NBA (14/12/2026, `nba/`, `scripts/atualiza_nba.py`, `.github/workflows/atualiza-nba.yml`): calendário e placares de cada time na ESPN, conferidos no TheSportsDB; linhas de aposta da DraftKings via ESPN. Simula o resto da temporada regular (até 11/04/2027), o play-in (13 a 16/04/2027) e os playoffs (a partir de 17/04/2027), 50.000 vezes. Força = saldo de pontos por jogo puxado para zero no começo (saldo / (J + 8)), mando de 2,3 pontos, desvio de 12,5; mercado com peso automático; desempate simplificado (confronto direto, campanha na conferência, sorteio). Abas: Tabela, Jogos (próximos 3 dias), Chances, Playoffs (1ª rodada projetada) e Simulador (escolher vencedor ou placar de cada jogo, com a classificação, o play-in e a 1ª rodada mudando na hora; sortear, completar com a projeção e link do palpite).

Palpites com login (14/12/2026, `comum/palpites.js`): no lugar do "Copiar link do palpite", cada Simulador tem o campo "seu @". Entrando com um @ (3 a 30 letras, números, ponto ou _; sem e-mail e sem senha), os palpites do Simulador (e da chave dos playoffs/mata-mata) ficam salvos no Supabase (projeto "simuladores", região São Paulo, plano gratuito) e aparecem em qualquer aparelho com o mesmo @; cada mudança é salva sozinha. O site só acessa as funções `carregar_palpites` e `salvar_palpites` (a tabela `palpites` não fica aberta para listar ou apagar). Desde 14/12/2026 cada @ tem um PIN de 4 números, criado na primeira entrada (tabela `usuarios`, só o hash bcrypt); 5 erros seguidos bloqueiam o @ por 15 minutos. Esqueceu o PIN: apagar a linha do @ em `usuarios` no Supabase (os palpites continuam) e criar outro na próxima entrada. As chaves dos palpites no navegador agora são fixas por temporada, então o palpite não some a cada atualização. Desde 01/01/2027, sem entrar com um @ os palpites não ficam guardados: ao recarregar ou abrir a página de novo, ela começa em branco (limpeza antes do script principal de cada página e em `f1/f1.js`); a recarga automática de versão nova (`liga.js`) espera enquanto houver palpite não salvo.

NBA, modo playoffs (14/12/2026): a partir de 12/04/2027 o `scripts/atualiza_nba.py` também lê na ESPN os jogos do play-in (13 a 16/04/2027) e dos playoffs (desde 17/04/2027), com a mesma conferência de placar, e grava em `playoffs` no `dados.json`. Com a temporada regular encerrada, o `nba/simula.py` fixa os seeds reais, usa o vencedor real de cada jogo de play-in e simula cada série a partir do placar real (ex.: 2 a 1). A página abre na aba Playoffs com a chave real: placar de cada série, chance de cada time seguir e escolha de quem avança nos confrontos ainda abertos (salva no @ com PIN). O simulador de jogos da temporada regular sai de cena.


Gerenciar @ (14/12/2026): página `admin/` (noindex; link discreto "Gerenciar logins" no rodapé da página inicial desde 01/01/2027) protegida por senha de administrador guardada com bcrypt na tabela `admin_config` do Supabase (5 erros bloqueiam 30 min). Funções `admin_listar`, `admin_acao` (excluir, resetar_pin, desbloquear) e `admin_trocar_senha`. A senha nunca vai para o repositório.

Fórmula 1 (25/12/2026, `f1/`, `scripts/atualiza_f1.py`, `.github/workflows/atualiza-f1.yml`): calendário em horário de Brasília, resultados de todas as sessões, classificação de pilotos e construtores, corrida a corrida, perfil de cada piloto e de cada equipe, com as cores, os logos e uma letra de número por equipe. Não tem projeção por sorteio (o simulador é de palpites, abaixo). Dados e traçados do [f1db](https://github.com/f1db/f1db) (CC BY 4.0), conferidos a cada 2 horas; a pontuação é comparada com a API Jolpica e o resultado aparece no rodapé. Cada nova temporada entra sozinha quando o f1db publica o calendário e as inscrições (mostra de 2026 em diante). Logos em `f1/logos/` (renovados todo mês), símbolos recortados em `f1/simbolos/`, bandeiras do flag-icons (MIT), letras com licença OFL em `f1/fontes/`. As cores e a letra de cada equipe ficam no começo de `f1/f1.css`. Fotos dos pilotos são opcionais: um arquivo `f1/fotos/<id do piloto>.png` (por exemplo `kimi-antonelli.png`, fundo transparente) entra sozinho no cartão e no perfil.

Fluxo da corrida (25/12/2026): em Resultados, a aba "Fluxo da corrida" (`#resultados/<ano>/<etapa>/fluxo`) mostra a posição de cada piloto volta a volta, as paradas e os abandonos. Os dados ficam em `f1/voltas/<ano>-<etapa>.json`, gravados por `scripts/atualiza_f1_voltas.py` (API Jolpica) na mesma automação da F1. Desde 26/12/2026 há também o "Fluxo da Sprint" (`/fluxo-sprint`, `f1/voltas/<ano>-<etapa>-sprint.json`), com dados da OpenF1.

Logo dos Rams (25/12/2026): a ESPN ainda manda o "LA" azul; `PINTA`, em `scripts/baixa_logos_nfl.py`, deixa o logo amarelo como o oficial desde 16/04/2026, com contorno azul para aparecer no fundo branco. Quando a ESPN trocar, é só tirar o time de `PINTA`.

Visual por liga (25/12/2026, `comum/liga.css`, `comum/liga.js`, `comum/fontes/`): NFL, Champions, NBA e Brasileirão usam cabeçalho, faixa de próximos jogos, cores e letras inspirados no site de cada liga. É só uma camada visual por cima de `app.css`/`app.js`: as abas, os filtros, os palpites e a simulação são os mesmos. As cores de cada liga ficam nos blocos 2 a 5 de `liga.css`. NFL, NBA e Brasileirão seguem o claro ou escuro do sistema (cores do modo noturno em `data-theme=dark`, no fim dos blocos 2, 4 e 5); a Champions fica sempre em fundo escuro. Letras com licença OFL ou Apache 2.0.

Simulador da F1 (31/12/2026, `f1/conta.js` e `#simulador` em `f1/f1.js`): "Meus palpites" monta os 10 primeiros de cada corrida e os 8 primeiros de cada Sprint que faltam e recalcula pilotos e construtores na hora; fica salvo só no @ com PIN (`comum/palpites.js`, simulador `f1`). "Sortear resultados" (01/01/2027) preenche todas as provas que faltam com a mesma chance para todos os titulares, enquanto não existe a projeção; o login do @ fica no topo, como nos outros simuladores. "Quem pode ser campeão" é só matemática: pontos em jogo, quem ainda alcança o líder (com desempate por vitórias) e se o título pode sair na próxima etapa; em temporada encerrada, mostra quando cada um saiu da briga. Conferido com 2026: pontos e ordem iguais aos oficiais e título do Antonelli decidido no México (etapa 19). Próximo passo combinado: chances de título com 50 mil simulações, depois de 5 ou 6 corridas de 2027.

Paulistão 2027 (01/01/2027, `paulistao/`, `scripts/atualiza_paulistao.py`, `.github/workflows/atualiza-paulistao.yml`): mesmo modelo e layout do Brasileirão, com a aba Mata-mata da Champions e da NBA. Os 64 jogos da 1ª fase são os da tabela da FPF de 22/12/2026. O football-data.org não tem o Paulistão: horários, placares e mata-mata vêm da ESPN (`bra.camp.paulista`), e a segunda fonte é o TheSportsDB (liga 5767), com as mesmas regras de conferência dos outros. São 50.000 temporadas com 1ª fase, quartas, semifinal e final. Começo de temporada: 10 jogos de referência por clube (70% campanha nacional de 2026, com desconto por divisão; 30% Paulistão 2026). O desconto por divisão (B 0,78, C 0,68, D 0,60) é estimativa, sem teste de volta. A FPF ainda não confirmou o formato da final de 2027: `final_formato` no `dados.json` está em `ida_volta` (como em 2026); se for jogo único, trocar para `jogo_unico`. Nomes diferentes nas fontes: `scripts/apelidos_paulistao.json`.

Versão nova sozinha (01/01/2027, `comum/versao.js`): todas as páginas, inclusive a inicial e a da F1, conferem o servidor ao abrir e ao voltar para a tela e recarregam se os dados ou o código mudaram (importante no app da tela inicial do iPhone). Espera se houver campo em uso ou palpite não salvo. Ao mudar um arquivo de `f1/` ou `comum/`, troque o `?v=` na página para a mudança ser percebida.

College Football (01/01/2027, `cfb/`): playoff de 12 times com chave fixa, 50.000 sorteios, no padrão do simulador da NFL. Força = média de SP+, SRS e FPI (semana 16); jogos com linha de aposta usam 50% modelo + 50% linha; desvio de 16 pontos; mando de 2,5 só na 1ª rodada. Automação em `.github/workflows/atualiza-cfb.yml` (`scripts/atualiza_cfb.py`): placar, horário, campanha e linha na ESPN, placar conferido no TheSportsDB, agenda por jogo como nos outros. Logos em `cfb/escudos/` (`scripts/baixa_logos_cfb.py`), renovados todo mês. A força dos times é fixa (não é atualizada sozinha) e a temporada regular de 2027 não é simulada.

Copa do Brasil 2027 (01/01/2027, `copadobrasil/`): 128 clubes, 9 fases, 50.000 torneios com o sorteio de cada fase refeito em cada um, pelas regras do regulamento da CBF (proximidade até a 4ª fase, ranking na 5ª, livre depois). `simula.py` faz as contas e monta o `index.html` a partir de `modelo.html`; a tela e o simulador ficam em `copa.js` e `copa.css`. Força pelo Ranking Nacional de Clubes 2027 (estimativa, sem teste de volta). Resultados reais entram em `jogos` no `dados.json` e ficam travados; confrontos reais de cada fase substituem o sorteio. `scripts/atualiza_copadobrasil.py` busca horários, confrontos e placares (ESPN `bra.copa_do_brazil` e TheSportsDB). Clubes sem escudo no repositório aparecem com a sigla.

Fórmula 2 2027 (01/01/2027, `f2/`): no visual da página da F1 (usa `f1/f1.css`), com palpites de Sprint e corrida principal (pole e volta mais rápida incluídas), quem ainda pode ser campeão, calendário, equipes e a classificação final de 2026. Sem projeção por sorteio, como na F1. Resultados reais entram em `res` de cada etapa no `f2/dados.json` (formato no começo de `f2/f2.js`), pela automação `.github/workflows/atualiza-f2.yml` (`scripts/atualiza_f2.py`): PDFs da FIA conferidos com a tabela da Wikipedia, do sábado da etapa até 10 dias depois.

Login do @ nas duas páginas novas ligado em 01/01/2027 (`f2` e `copadobrasil` incluídos na regra `palpites_simulador_check` da tabela `palpites`). Automação da Copa do Brasil: `.github/workflows/atualiza-copadobrasil.yml`, desde 01/01/2027, com a agenda por jogo dos outros.

Identidade visual da F2 (01/01/2027): logos em `f2/logos/` (TheSportsDB, `scripts/baixa_logos_f2.py`, renovados todo mês) e versões para fundo escuro em `f2/simbolos/`. A cor e a letra do número de cada equipe ficam no começo de `f2/f2.css`. Corrida principal encurtada (pontos 19-14-12-10-8-6-4-3-2-1) é marcada com `red` no resultado.

Pilotos da F2 (01/01/2027): cartões e perfil em `#pilotos` e `#piloto/<id>`. Ficha, histórico na F2 e na F3 (2022 a 2026) e prova a prova de 2026 em `f2/pilotos.json`, gerado por `scripts/dados_pilotos_f2.py` (Wikipedia e Wikidata; `.github/workflows/pilotos-f2.yml`, só quando o script muda ou à mão). Equipe, número e país de 2026 em `anterior` no `f2/dados.json`. As abas são as da F1, com Início e Resultados (`#resultados/<ano>/<etapa>/<s|c|c2>`); em 2026, as trocas de equipe de Bilinski e Montoya ficam em `TROCA26`, no `f2/f2.js`.

Classificação e fluxo da F2 (01/01/2027): abas em `#resultados/<ano>/<etapa>/<q|fs|fc|fc2>`, como na F1. `scripts/atualiza_f2_voltas.py` lê os PDFs de cronometragem da FIA e grava `f2/quali.json` e `f2/voltas/`. A posição é a de corrida (voltas dadas e soma dos tempos), conferida com a diferença impressa em cada volta. As 29 provas de 2026 já estão gravadas; em 2027 roda junto com `atualiza-f2.yml`. O gráfico começa na volta 1, porque a FIA não publica o grid junto.
