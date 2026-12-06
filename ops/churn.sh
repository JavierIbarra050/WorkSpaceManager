#!/usr/bin/env bash
set -euo pipefail

DIAS=${1:-30}
SRC=WorkSpaceManager_FullStack/src

declare -A COMPONENTES=(
  [identity]=$SRC/Services/Identity
  [audit]=$SRC/Services/Audit
  [apigateway]=$SRC/Services/ApiGateway
  [booking]=$SRC/Services/BookingService
  [space]=$SRC/Services/SpaceManagementService
  [shared]=$SRC/Shared
  [webapp]=$SRC/WebApp
  [mobile]=$SRC/MobileApp
)

lineas_cambiadas() {
  git log --numstat --format= "$@" | awk '$1 ~ /^[0-9]+$/ { a += $1; d += $2 } END { printf "%d|%d", a, d }'
}

echo "## Code churn por componente (últimos $DIAS días)"
echo
echo "| Componente | Commits | Líneas añadidas | Líneas borradas | Churn | Fichero más modificado |"
echo "|---|---|---|---|---|---|"
for c in $(printf '%s\n' "${!COMPONENTES[@]}" | sort); do
  ruta=${COMPONENTES[$c]}
  commits=$(git rev-list --count --since="$DIAS days ago" HEAD -- "$ruta")
  IFS='|' read -r anadidas borradas <<< "$(lineas_cambiadas --since="$DIAS days ago" -- "$ruta")"
  top=$(git log --since="$DIAS days ago" --name-only --format= -- "$ruta" | sort | uniq -c | sort -rn | awk 'NR==1 { print $2 " (" $1 ")" }')
  echo "| $c | $commits | $anadidas | $borradas | $((anadidas + borradas)) | ${top:--} |"
done
