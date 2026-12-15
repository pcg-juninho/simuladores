#!/usr/bin/env bash
# Abre (ou comenta) uma "issue" de alerta no repositório quando uma automação tem problema, e fecha a issue
# quando a mesma automação volta a rodar sem problema (14/12/2026). O GitHub avisa o dono do repositório
# de cada issue nova (e-mail e app, conforme as configurações de notificação).
#   uso: scripts/aviso_issue.sh "Nome da automação" STATUS_DO_JOB
# Precisa de GH_TOKEN (o token da própria execução) e permissão issues: write.
set -u
NOME="$1"; STATUS="${2:-success}"
TITULO="Alerta: $NOME"
DONO="${GITHUB_REPOSITORY_OWNER:-pcg-juninho}"   # a issue é atribuída ao dono e o menciona: assim o GitHub manda e-mail
LINK="${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY:-}/actions/runs/${GITHUB_RUN_ID:-}"
ABERTA=$(gh issue list --state open --search "\"$TITULO\" in:title" --json number,title -q ".[] | select(.title == \"$TITULO\") | .number" 2>/dev/null | head -1)
if [ -f alertas.txt ] || [ "$STATUS" != "success" ]; then
  if [ -f alertas.txt ]; then DET=$(sed 's/^/- /' alertas.txt); else DET="- A automação parou com erro (sem detalhe gravado)."; fi
  CORPO=$(printf "Execução de %s (Brasília):\n\n%s\n\nRegistro completo: %s\n\nEsta issue fecha sozinha quando a automação voltar a rodar sem problema." \
          "$(TZ=America/Sao_Paulo date '+%d/%m/%Y %H:%M')" "$DET" "$LINK" "$DONO")
  if [ -n "$ABERTA" ]; then
    gh issue comment "$ABERTA" --body "$CORPO" && echo "Comentário na issue #$ABERTA."
  else
    gh issue create --title "$TITULO" --body "$CORPO" --assignee "$DONO" && echo "Issue de alerta aberta."
  fi
elif [ -n "$ABERTA" ]; then
  gh issue close "$ABERTA" --comment "Resolvido: a automação rodou sem problema em $(TZ=America/Sao_Paulo date '+%d/%m/%Y %H:%M') ($LINK)." \
    && echo "Issue #$ABERTA fechada."
fi
exit 0
