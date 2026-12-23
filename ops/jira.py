import base64
import json
import os
import urllib.request

URL = os.environ["JIRA_URL"].rstrip("/")
PROYECTO = os.environ.get("JIRA_PROJECT", "WSM")
_CREDENCIALES = base64.b64encode(f'{os.environ["JIRA_EMAIL"]}:{os.environ["JIRA_TOKEN"]}'.encode()).decode()


def llamar(metodo, ruta, cuerpo=None):
    peticion = urllib.request.Request(
        URL + ruta,
        method=metodo,
        data=json.dumps(cuerpo).encode() if cuerpo is not None else None,
        headers={
            "Authorization": f"Basic {_CREDENCIALES}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(peticion, timeout=20) as respuesta:
        contenido = respuesta.read()
        return json.loads(contenido) if contenido else None


def texto(parrafo):
    return {"type": "doc", "version": 1, "content": [{"type": "paragraph", "content": [{"type": "text", "text": parrafo}]}]}


def buscar(jql, campos):
    incidencias, token = [], None
    while True:
        cuerpo = {"jql": jql, "fields": campos, "maxResults": 100}
        if token:
            cuerpo["nextPageToken"] = token
        pagina = llamar("POST", "/rest/api/3/search/jql", cuerpo)
        incidencias += pagina["issues"]
        token = pagina.get("nextPageToken")
        if not token:
            return incidencias
