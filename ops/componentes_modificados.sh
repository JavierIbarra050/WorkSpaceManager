#!/usr/bin/env bash
set -euo pipefail

BASE=$1
SRC=WorkSpaceManager_FullStack/src
TESTS=WorkSpaceManager_FullStack/tests
COMUN_DOTNET="$SRC/Shared/|\.github/workflows/servicio-dotnet\.yml"

declare -A RUTAS=(
  [identity]="$SRC/Services/Identity/|$TESTS/IdentityService|\.github/workflows/identity\.yml|$COMUN_DOTNET"
  [audit]="$SRC/Services/Audit/|$TESTS/AuditService|\.github/workflows/audit\.yml|$COMUN_DOTNET"
  [apigateway]="$SRC/Services/ApiGateway/|$TESTS/ApiGateway|\.github/workflows/apigateway\.yml|$COMUN_DOTNET"
  [booking]="$SRC/Services/BookingService/|$TESTS/BookingService|\.github/workflows/booking\.yml|$COMUN_DOTNET"
  [space]="$SRC/Services/SpaceManagementService/|$TESTS/SpaceManagementService|\.github/workflows/space\.yml|$COMUN_DOTNET"
  [webapp]="$SRC/WebApp/|\.github/workflows/webapp\.yml"
)

ficheros=$(git diff --name-only --no-renames "$BASE...HEAD")

for componente in "${!RUTAS[@]}"; do
  if grep -qE "^(${RUTAS[$componente]})" <<< "$ficheros"; then
    echo "$componente"
  fi
done | sort | jq -Rnc '[inputs]'
