# Champions League

Leia também `comum.md` e `logos.md`. Vale a Champions masculina na fase de liga em diante (não entram as qualificatórias).

## Estudo do dia (`champions_dia`)
- Panorama dos jogos do dia com horário de Brasília e estádio, situação na tabela ou placar agregado.
- Conteúdo principal: grade de cartões, um por jogo, com escudos e siglas nas cores reais, barra de probabilidade e palpite. Destaque maior para o "Jogo do dia".
- Cores: UCL conforme a tabela de comum.md.
- Nome: `UCL_<AAAA-MM-DD>_<HHhMM>_estudo-do-dia.png`. Legenda padrão, com o "Jogo do dia" no lugar do palpite.

## Resumão da rodada (`champions_resumao`)
- Conteúdo principal: grade de resultados com escudos (placar em negrito, autores dos gols), tabela da fase de liga compacta com faixas das zonas (ou chaveamento do mata-mata com quem avançou), e "Destaques da rodada" (craque, zebra, decepção).
- No lugar do veredito, "Análise do comentarista" com três frases.
- Rodapé: "Rodada de DD a DD/MM/AAAA • Informações apuradas em DD/MM/AAAA, às HHh (Brasília)" + fontes.
- Nome: `UCL_<AAAA-MM-DD>_<HHhMM>_resumao-rodada-<n>.png`.

## Layout
Os dois estudos usam o layout de grade de comum.md (campo `jogos`), com escudos de `champions/escudos/` (índice `champions/escudos/escudos.json`) e `logo_competicao` "logos/champions.png":
- Estudo do dia: `estudos/exemplos/champions_dia_exemplo.json`. Cada jogo com `info` (horário de Brasília e estádio), `prob` em três valores, `palpite` e, no jogo do dia, `destaque: true` e uma `nota`. O veredito traz o palpite do jogo do dia.
- Resumão: `estudos/exemplos/champions_resumao_exemplo.json`. Cada jogo com `placar` e `nota` com os autores dos gols; a tabela compacta vai em `conteudo.texto`; craque, zebra e decepção em `de_olho`; `veredito.titulo` "Análise do comentarista", sem placar; o rodapé especial em `rodape.texto`.

Os jogos do Barcelona na Champions têm estudo próprio (ver `futebol.md`), além do estudo do dia.
