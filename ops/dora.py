import argparse
import json
import os
import statistics
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone

import jira

SRC = "WorkSpaceManager_FullStack/src"
CARPETAS = {
    "identity": [f"{SRC}/Services/Identity", f"{SRC}/Shared"],
    "audit": [f"{SRC}/Services/Audit", f"{SRC}/Shared"],
    "apigateway": [f"{SRC}/Services/ApiGateway"],
}


def github(ruta, **parametros):
    url = f"https://api.github.com{ruta}?{urllib.parse.urlencode(parametros)}"
    peticion = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
        "Accept": "application/vnd.github+json",
    })
    with urllib.request.urlopen(peticion, timeout=20) as respuesta:
        return json.loads(respuesta.read())


def github_todas(ruta, **parametros):
    elementos, pagina = [], 1
    while True:
        tanda = github(ruta, per_page=100, page=pagina, **parametros)
        elementos += tanda
        if len(tanda) < 100:
            return elementos
        pagina += 1


def fecha(texto):
    return datetime.fromisoformat(texto.replace("Z", "+00:00")).astimezone(timezone.utc)


def horas(delta):
    return round(delta.total_seconds() / 3600, 2)


def despliegues(repo, desde):
    resultado = []
    for d in github_todas(f"/repos/{repo}/deployments", environment="production"):
        if fecha(d["created_at"]) < desde:
            continue
        estados = github(f"/repos/{repo}/deployments/{d['id']}/statuses", per_page=100)
        final = next((e for e in estados if e["state"] in ("success", "failure", "error")), None)
        if final is None:
            continue
        resultado.append({
            "id": d["id"],
            "tag": d["ref"],
            "componente": d["payload"]["componente"],
            "version": d["payload"]["version"],
            "rollback": d["payload"].get("rollback", False),
            "exito": final["state"] == "success",
            "inicio": fecha(d["created_at"]),
            "fin": fecha(final["created_at"]),
        })
    return sorted(resultado, key=lambda d: d["fin"])


def shas_con_cambios(repo, tag, carpetas, **filtros):
    return {
        c["sha"]: fecha(c["commit"]["author"]["date"])
        for carpeta in carpetas
        for c in github_todas(f"/repos/{repo}/commits", sha=tag, path=carpeta, **filtros)
    }


def calcular_lead_time(repo, lista, desde):
    anterior_por_componente = {}
    for d in lista:
        if not d["exito"] or d["rollback"]:
            continue
        carpetas = CARPETAS[d["componente"]]
        anterior = anterior_por_componente.get(d["componente"])
        if anterior:
            nuevos = shas_con_cambios(repo, d["tag"], carpetas)
            for sha in shas_con_cambios(repo, anterior, carpetas):
                nuevos.pop(sha, None)
        else:
            nuevos = shas_con_cambios(repo, d["tag"], carpetas, since=desde.isoformat())
        if nuevos:
            primero = min(nuevos.values())
            d["primer_commit"] = primero
            d["lead_time_h"] = horas(d["fin"] - primero)
        anterior_por_componente[d["componente"]] = d["tag"]


def marcar_fallos(lista, incidencias):
    etiquetas_con_fallo = {e for i in incidencias for e in i["fields"]["labels"]}
    activa_por_componente = {}
    for d in lista:
        motivos = d["fallo"] = []
        if not d["exito"]:
            motivos.append("despliegue fallido")
        if f"{d['componente']}-v{d['version']}" in etiquetas_con_fallo:
            motivos.append("ticket causa-cambio u hotfix en Jira")
        if not d["exito"]:
            continue
        activa = activa_por_componente.get(d["componente"])
        if d["rollback"] and activa and activa["version"] != d["version"]:
            activa["fallo"].append("rollback manual posterior")
        activa_por_componente[d["componente"]] = d


def calcular_mttr(incidentes):
    filas = []
    for i in incidentes:
        alerta = fecha(i["fields"]["created"])
        resuelto = i["fields"].get("resolutiondate") or i["fields"].get("statuscategorychangedate")
        cerrado = i["fields"]["status"]["statusCategory"]["key"] == "done"
        filas.append({
            "clave": i["key"],
            "resumen": i["fields"]["summary"],
            "alerta": alerta,
            "restaurado": fecha(resuelto) if cerrado else None,
            "minutos": round((fecha(resuelto) - alerta).total_seconds() / 60, 1) if cerrado else None,
        })
    return filas


def informe(lista, incidentes):
    versiones = [d for d in lista if not d["rollback"]]
    exitos = [d for d in versiones if d["exito"]]
    por_semana = Counter(d["fin"].strftime("%G-S%V") for d in exitos)
    por_mes = Counter(d["fin"].strftime("%Y-%m") for d in exitos)
    lead_times = [d["lead_time_h"] for d in exitos if "lead_time_h" in d]
    fallidos = [d for d in versiones if d["fallo"]]
    recuperados = [i["minutos"] for i in incidentes if i["minutos"] is not None]

    print("## Métricas DORA de producción\n")
    print("| Métrica | Valor |\n|---|---|")
    print(f"| Frecuencia de despliegue | {len(exitos)} despliegues correctos; "
          f"por semana: {dict(por_semana)}; por mes: {dict(por_mes)} |")
    print(f"| Lead time for changes (mediana) | {round(statistics.median(lead_times), 2) if lead_times else '-'} h |")
    print(f"| Change failure rate | {len(fallidos)}/{len(versiones)} = "
          f"{round(100 * len(fallidos) / len(versiones), 1) if versiones else 0} % |")
    print(f"| MTTR (media) | {round(statistics.mean(recuperados), 1) if recuperados else '-'} min "
          f"({len(recuperados)} incidentes resueltos) |")

    print("\n### Despliegues\n")
    print("| Fin (UTC) | Tag | Resultado | Rollback | Primer commit (UTC) | Lead time (h) | Fallo |\n|---|---|---|---|---|---|---|")
    for d in lista:
        primero = d.get("primer_commit")
        print(f"| {d['fin']:%d/%m %H:%M} | {d['tag']} | {'correcto' if d['exito'] else 'fallido'} | "
              f"{'sí' if d['rollback'] else 'no'} | {f'{primero:%d/%m %H:%M}' if primero else '-'} | "
              f"{d.get('lead_time_h', '-')} | {', '.join(d['fallo']) or '-'} |")

    print("\n### Incidentes (MTTR)\n")
    print("| Ticket | Resumen | Alerta (UTC) | Restaurado (UTC) | Minutos |\n|---|---|---|---|---|")
    for i in incidentes:
        restaurado = f"{i['restaurado']:%d/%m %H:%M}" if i["restaurado"] else "abierto"
        print(f"| {i['clave']} | {i['resumen']} | {i['alerta']:%d/%m %H:%M} | {restaurado} | {i['minutos'] or '-'} |")


def main():
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--repo", required=True)
    argumentos.add_argument("--desde", required=True, help="Fecha ISO de inicio de la medición, p. ej. 2026-12-06")
    opciones = argumentos.parse_args()
    desde = datetime.fromisoformat(opciones.desde).replace(tzinfo=timezone.utc)

    lista = despliegues(opciones.repo, desde)
    calcular_lead_time(opciones.repo, lista, desde)
    jql_fecha = f'created >= "{desde:%Y-%m-%d}"'
    con_fallo = jira.buscar(f"project = {jira.PROYECTO} AND labels in ('causa-cambio', hotfix) AND {jql_fecha}", ["labels"])
    marcar_fallos(lista, con_fallo)
    incidentes = calcular_mttr(jira.buscar(
        f"project = {jira.PROYECTO} AND labels = incidente AND {jql_fecha} ORDER BY created ASC",
        ["summary", "created", "resolutiondate", "statuscategorychangedate", "status"],
    ))
    informe(lista, incidentes)


if __name__ == "__main__":
    main()
