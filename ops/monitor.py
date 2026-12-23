import json
import os
import time
import urllib.error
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
TIPO_INCIDENCIA = os.environ.get("JIRA_TIPO_ID", "10010")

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


def ahora():
    return f"{datetime.now():%d/%m/%Y %H:%M:%S}"


def crear_ticket(incidente):
    servicio, version = incidente["servicio"], incidente["version"]
    incidente["clave"] = jira.llamar("POST", "/rest/api/3/issue", {
        "fields": {
            "project": {"key": jira.PROYECTO},
            "issuetype": {"id": TIPO_INCIDENCIA},
            "summary": f"Caída en producción de {servicio} {version}",
            "labels": ["incidente", servicio, f"{servicio}-v{version}"],
            "description": jira.texto(f"Alerta del monitor: {SERVICIOS[servicio]} no responde desde {incidente['caida']}."),
        }
    })["key"]
    log(f"{servicio} caído: abierto {incidente['clave']}")


def cerrar_ticket(incidente):
    ruta = f"/rest/api/3/issue/{incidente['clave']}"
    transiciones = jira.llamar("GET", f"{ruta}/transitions")["transitions"]
    hecha = next((t for t in transiciones if t["to"]["statusCategory"]["key"] == "done"), None)
    if hecha is None:
        raise LookupError(f"{incidente['clave']} no tiene ninguna transición a un estado terminado")
    jira.llamar("POST", f"{ruta}/transitions", {"transition": {"id": hecha["id"]}})
    incidente["cerrado"] = True
    log(f"{incidente['servicio']} restaurado: {incidente['clave']} cerrado")
    jira.llamar("POST", f"{ruta}/comment", {
        "body": jira.texto(f"Servicio restaurado el {incidente['vuelta']} con la versión {version_desplegada(incidente['servicio'])}.")
    })


def vigilar(servicio, url, fallos, incidentes):
    abierto = next((i for i in incidentes if i["servicio"] == servicio and "vuelta" not in i), None)
    if responde(url):
        fallos[servicio] = 0
        if abierto:
            abierto["vuelta"] = ahora()
    elif not abierto and fichero_version(servicio).exists():
        fallos[servicio] += 1
        if fallos[servicio] >= FALLOS_PARA_ALERTA:
            incidentes.append({"servicio": servicio, "version": version_desplegada(servicio), "caida": ahora()})


def sincronizar(incidente):
    try:
        if "clave" not in incidente:
            crear_ticket(incidente)
        if "vuelta" in incidente:
            cerrar_ticket(incidente)
    except urllib.error.HTTPError as error:
        log(f"Jira rechaza la petición ({error.code}): {error.read().decode(errors='replace')[:200]}")
        if error.code == 404 and "clave" in incidente:
            incidente["cerrado"] = True
    except (OSError, LookupError) as error:
        log(f"Incidente de {incidente['servicio']} sin actualizar en Jira ({error}); se reintenta")


def main():
    PRODUCCION.mkdir(exist_ok=True)
    incidentes = json.loads(ABIERTOS.read_text()) if ABIERTOS.exists() else []
    fallos = dict.fromkeys(SERVICIOS, 0)
    log(f"Vigilando {', '.join(SERVICIOS)} cada {INTERVALO_SEGUNDOS} s")
    while True:
        for servicio, url in SERVICIOS.items():
            vigilar(servicio, url, fallos, incidentes)
        for incidente in incidentes:
            sincronizar(incidente)
        incidentes = [i for i in incidentes if "cerrado" not in i]
        ABIERTOS.write_text(json.dumps(incidentes))
        time.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    main()
