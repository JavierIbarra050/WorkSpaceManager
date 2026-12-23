#!/usr/bin/env bash
set -euo pipefail

COMPONENTE=$1
VERSION=$2
PAQUETE=$(realpath "$3")
ENSAMBLADO=$4
PUERTO=$5
SALUD=$6

BASE=$HOME/wsm-prod/$COMPONENTE
DOTNET=$HOME/.dotnet/dotnet
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
mkdir -p "$BASE"

vivo() {
  [ -f "$BASE/pid" ] && kill -0 "$(cat "$BASE/pid")" 2> /dev/null
}

puerto_ocupado() {
  (exec 3<> "/dev/tcp/127.0.0.1/$PUERTO") 2> /dev/null
}

parar() {
  if vivo; then
    kill "$(cat "$BASE/pid")"
    for _ in {1..20}; do vivo || break; sleep 1; done
    if vivo; then kill -9 "$(cat "$BASE/pid")"; sleep 1; fi
  fi
  rm -f "$BASE/pid"
  if puerto_ocupado; then
    echo "::error::El puerto $PUERTO lo ocupa un proceso que no arrancó este script"
    exit 1
  fi
}

arrancar() {
  RUNNER_TRACKING_ID="" nohup "$DOTNET" "$BASE/actual/$ENSAMBLADO.dll" --urls "http://127.0.0.1:$PUERTO" \
    > "$BASE/servicio.log" 2>&1 &
  echo $! > "$BASE/pid"
}

responde() {
  python3 - "http://127.0.0.1:$PUERTO$SALUD" <<'EOF'
import sys, time, urllib.request
for _ in range(30):
    try:
        if urllib.request.urlopen(sys.argv[1], timeout=2).status == 200:
            sys.exit(0)
    except Exception:
        pass
    time.sleep(1)
sys.exit(1)
EOF
}

echo "Desplegando $COMPONENTE $VERSION en el puerto $PUERTO"
rm -rf "$BASE/nueva"
mkdir "$BASE/nueva"
tar xzf "$PAQUETE" -C "$BASE/nueva"
echo "$VERSION" > "$BASE/nueva/VERSION"

parar
rm -rf "$BASE/anterior"
[ -d "$BASE/actual" ] && mv "$BASE/actual" "$BASE/anterior"
mv "$BASE/nueva" "$BASE/actual"
(cd "$BASE/actual" && arrancar)

if responde && vivo; then
  echo "Smoke test correcto: $SALUD responde 200"
  exit 0
fi

echo "::error::Smoke test fallido en $COMPONENTE $VERSION"
parar
rm -rf "$BASE/fallida"
mv "$BASE/actual" "$BASE/fallida"
if [ -d "$BASE/anterior" ]; then
  mv "$BASE/anterior" "$BASE/actual"
  (cd "$BASE/actual" && arrancar)
  if responde && vivo; then
    echo "Rollback automático a $(cat "$BASE/actual/VERSION")"
  else
    echo "::error::El rollback a $(cat "$BASE/actual/VERSION") tampoco responde"
  fi
fi
exit 1
