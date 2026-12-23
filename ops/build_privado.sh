#!/usr/bin/env bash
set -euo pipefail

GITLEAKS_VERSION=8.21.2
GITLEAKS_SHA256=5bc41815076e6ed6ef8fbecc9d9b75bcae31f39029ceb55da08086315316e3ba
SALIDA=${1:-$HOME/wsm-build}
FULLSTACK=WorkSpaceManager_FullStack

export PATH=$HOME/bin:$HOME/.dotnet:$PATH
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1

cd "$(git rev-parse --show-toplevel)"
mkdir -p "$SALIDA"

if ! command -v syft > /dev/null; then
  echo "Falta syft en $HOME/bin" >&2
  exit 1
fi

paso() { printf '\n== %s ==\n' "$1"; }

instalar_gitleaks() {
  local paquete=$SALIDA/gitleaks.tar.gz
  curl -fsSL --proto "=https" -o "$paquete" "https://github.com/gitleaks/gitleaks/releases/download/v$GITLEAKS_VERSION/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz"
  echo "$GITLEAKS_SHA256  $paquete" | sha256sum --check --quiet
  mkdir -p "$HOME/bin"
  tar xzf "$paquete" -C "$HOME/bin" gitleaks
}

paso "Secretos"
command -v gitleaks > /dev/null || instalar_gitleaks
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
