import json
import os
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import jira

SERVICIOS = {
    "identity": "http://127.0.0.1:5004/api/health/live",
    "audit": "http://127.0.0.1:5005/api/health/live",
    "apigateway": "http://127.0.0.1:5000/health",
}
INTERVALO_SEGUNDOS = 15
FALLOS_PARA_ALERTA = 2
TIPO_INCIDENCIA = os.environ.get("JIRA_TIPO", "Bug")

PRODUCCION = Path.home() / "wsm-prod"
ABIERTOS = PRODUCCION / "incidentes-abiertos.json"


def log(mensaje):
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {mensaje}", flush=True)


def responde(url):
    try:
        return urllib.request.urlopen(url, timeout=3).status == 200
    except Exception:
        return False


def fichero_version(servicio):
    return PRODUCCION / servicio / "actual" / "VERSION"


def version_desplegada(servicio):
    fichero = fichero_version(servicio)
    return fichero.read_text().strip() if fichero.exists() else "desconocida"


def abrir_incidente(servicio):
    version = version_desplegada(servicio)
    incidencia = jira.llamar("POST", "/rest/api/3/issue", {
        "fields": {
            "project": {"key": jira.PROYECTO},
            "issuetype": {"name": TIPO_INCIDENCIA},
            "summary": f"Caída en producción de {servicio} {version}",
            "labels": ["incidente", servicio, f"{servicio}-v{version}"],
            "description": jira.texto(
                f"Alerta del monitor: {SERVICIOS[servicio]} no responde desde {datetime.now():%d/%m/%Y %H:%M:%S}."
            ),
        }
    })
    return incidencia["key"]


def cerrar_incidente(clave, servicio):
    jira.llamar("POST", f"/rest/api/3/issue/{clave}/comment", {
        "body": jira.texto(f"Servicio restaurado a las {datetime.now():%H:%M:%S} con la versión {version_desplegada(servicio)}.")
    })
    transiciones = jira.llamar("GET", f"/rest/api/3/issue/{clave}/transitions")["transitions"]
    hecha = next(t for t in transiciones if t["to"]["statusCategory"]["key"] == "done")
    jira.llamar("POST", f"/rest/api/3/issue/{clave}/transitions", {"transition": {"id": hecha["id"]}})


def revisar(servicio, url, fallos, abiertos):
    if responde(url):
        fallos[servicio] = 0
        if servicio in abiertos:
            cerrar_incidente(abiertos[servicio], servicio)
            log(f"{servicio} restaurado: {abiertos.pop(servicio)} cerrado")
    elif servicio in abiertos or fichero_version(servicio).exists():
        fallos[servicio] += 1
        if fallos[servicio] >= FALLOS_PARA_ALERTA and servicio not in abiertos:
            abiertos[servicio] = abrir_incidente(servicio)
            log(f"{servicio} caído: abierto {abiertos[servicio]}")


def main():
    PRODUCCION.mkdir(exist_ok=True)
    abiertos = json.loads(ABIERTOS.read_text()) if ABIERTOS.exists() else {}
    fallos = dict.fromkeys(SERVICIOS, 0)
    log(f"Vigilando {', '.join(SERVICIOS)} cada {INTERVALO_SEGUNDOS} s")
    while True:
        for servicio, url in SERVICIOS.items():
            try:
                revisar(servicio, url, fallos, abiertos)
            except OSError as error:
                log(f"Jira no responde ({error}); se reintenta en {INTERVALO_SEGUNDOS} s")
            ABIERTOS.write_text(json.dumps(abiertos))
        time.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    main()
