#!/usr/bin/env bash
set -euo pipefail

SALIDA=${1:-$HOME/wsm-build}
FULLSTACK=WorkSpaceManager_FullStack

export PATH=$HOME/bin:$HOME/.dotnet:$PATH
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1

cd "$(git rev-parse --show-toplevel)"
mkdir -p "$SALIDA"

for herramienta in syft gitleaks; do
  if ! command -v "$herramienta" > /dev/null; then
    echo "Falta $herramienta en $HOME/bin" >&2
    exit 1
  fi
done

paso() { printf '\n== %s ==\n' "$1"; }

paso "Secretos"
gitleaks git --no-banner --redact --config .gitleaks.toml --report-path "$SALIDA/gitleaks.json"

paso "Pruebas unitarias"
for proyecto in "$FULLSTACK"/tests/*.UnitTests; do dotnet test "$proyecto" -c Release -v quiet -p:NoWarn=NETSDK1188; done

paso "Pruebas de integración"
for proyecto in "$FULLSTACK"/tests/*.IntegrationTests; do dotnet test "$proyecto" -c Release -v quiet -p:NoWarn=NETSDK1188; done

paso "SBOM"
for servicio in "$FULLSTACK"/src/Services/*/; do
  nombre=$(basename "$servicio")
  dotnet publish "$servicio" -c Release -v quiet -o "$SALIDA/$nombre"
  syft scan "dir:$SALIDA/$nombre" -q -o "spdx-json=$SALIDA/$nombre.spdx.json"
  echo "$nombre: $(PYTHONPATH=ops python3 -c 'import json, sys, sbom_diff; print(len(sbom_diff.paquetes(json.load(sys.stdin))))' < "$SALIDA/$nombre.spdx.json") paquetes"
done

paso "Code churn"
bash ops/churn.sh 30 | tee "$SALIDA/churn.md"

paso "Build privado correcto"
