import contextlib
import io
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("JIRA_URL", "https://jira.example")
os.environ.setdefault("JIRA_EMAIL", "pruebas")
os.environ.setdefault("JIRA_TOKEN", "pruebas")

import monitor

URL = monitor.SERVICIOS["audit"]


class JiraSimulado:
    def __init__(self, transiciones=("done",)):
        self.llamadas = []
        self.transiciones = [
            {"id": str(n), "to": {"statusCategory": {"key": clave}}} for n, clave in enumerate(transiciones)
        ]

    def llamar(self, metodo, ruta, cuerpo=None):
        self.llamadas.append((metodo, ruta, cuerpo))
        return {"key": "WSM-30", "transitions": self.transiciones}


class Monitor(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        produccion = Path(carpeta.name)
        version = produccion / "audit" / "actual" / "VERSION"
        version.parent.mkdir(parents=True)
        version.write_text("1.0.1\n")
        self.salida = io.StringIO()
        self.preparar(patch.object(monitor, "PRODUCCION", produccion))
        self.preparar(patch.object(monitor, "ABIERTOS", produccion / "abiertos.json"))
        self.preparar(contextlib.redirect_stdout(self.salida))
        self.fallos = dict.fromkeys(monitor.SERVICIOS, 0)
        self.incidentes = []

    def preparar(self, contexto):
        contexto.__enter__()
        self.addCleanup(contexto.__exit__, None, None, None)

    def vigilar(self, *respuestas):
        for respuesta in respuestas:
            with patch.object(monitor, "responde", return_value=respuesta):
                monitor.vigilar("audit", URL, self.fallos, self.incidentes)

    def test_un_fallo_aislado_no_abre_un_incidente(self):
        self.vigilar(False, True, False)

        self.assertEqual([], self.incidentes)

    def test_dos_fallos_seguidos_abren_un_solo_incidente_con_la_version(self):
        self.vigilar(False, False, False)

        self.assertEqual(["1.0.1"], [i["version"] for i in self.incidentes])

    def test_un_servicio_sin_desplegar_no_genera_alertas(self):
        with patch.object(monitor, "responde", return_value=False):
            for _ in range(3):
                monitor.vigilar("identity", monitor.SERVICIOS["identity"], self.fallos, self.incidentes)

        self.assertEqual([], self.incidentes)

    def test_al_recuperarse_crea_y_cierra_el_ticket(self):
        jira = JiraSimulado(("indeterminate", "done"))
        self.vigilar(False, False, True)

        with patch.object(monitor.jira, "llamar", jira.llamar):
            monitor.sincronizar(self.incidentes[0])

        self.assertTrue(self.incidentes[0]["cerrado"])
        self.assertEqual(["incidente", "audit", "audit-v1.0.1"], jira.llamadas[0][2]["fields"]["labels"])
        self.assertIn(("POST", "/rest/api/3/issue/WSM-30/transitions", {"transition": {"id": "1"}}), jira.llamadas)

    def test_si_jira_no_responde_el_incidente_queda_pendiente(self):
        self.vigilar(False, False)

        with patch.object(monitor.jira, "llamar", side_effect=OSError("sin red")):
            monitor.sincronizar(self.incidentes[0])

        self.assertNotIn("clave", self.incidentes[0])
        self.assertIn("se reintenta", self.salida.getvalue())

    def test_sin_transicion_a_terminado_no_se_da_por_cerrado(self):
        self.vigilar(False, False, True)

        with patch.object(monitor.jira, "llamar", JiraSimulado(("indeterminate",)).llamar):
            monitor.sincronizar(self.incidentes[0])

        self.assertNotIn("cerrado", self.incidentes[0])

    def test_un_ticket_borrado_en_jira_deja_de_seguirse(self):
        incidente = {"servicio": "audit", "clave": "WSM-30", "vuelta": "ahora"}
        borrado = urllib.error.HTTPError(URL, 404, "Not Found", {}, io.BytesIO(b"no existe"))

        with patch.object(monitor.jira, "llamar", side_effect=borrado):
            monitor.sincronizar(incidente)

        self.assertTrue(incidente["cerrado"])

    def test_solo_responde_un_servicio_con_estado_200(self):
        with patch("urllib.request.urlopen", side_effect=OSError):
            self.assertFalse(monitor.responde(URL))
        with patch("urllib.request.urlopen") as abrir:
            abrir.return_value.status = 200
            self.assertTrue(monitor.responde(URL))


if __name__ == "__main__":
    unittest.main()
