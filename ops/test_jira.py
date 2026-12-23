import io
import json
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("JIRA_URL", "https://jira.example")
os.environ.setdefault("JIRA_EMAIL", "pruebas")
os.environ.setdefault("JIRA_TOKEN", "pruebas")

import jira


class Buscar(unittest.TestCase):
    def test_recorre_todas_las_paginas(self):
        paginas = [{"issues": [{"key": "WSM-1"}], "nextPageToken": "p2"}, {"issues": [{"key": "WSM-2"}]}]
        respuestas = [io.BytesIO(json.dumps(pagina).encode()) for pagina in paginas]

        with patch("urllib.request.urlopen", side_effect=respuestas) as abrir:
            incidencias = jira.buscar("project = WSM", ["labels"])

        self.assertEqual(["WSM-1", "WSM-2"], [i["key"] for i in incidencias])
        self.assertEqual("p2", json.loads(abrir.call_args.args[0].data)["nextPageToken"])

    def test_una_respuesta_vacia_no_es_un_error(self):
        with patch("urllib.request.urlopen", return_value=io.BytesIO(b"")):
            self.assertIsNone(jira.llamar("POST", "/rest/api/3/issue/WSM-1/transitions", {}))


if __name__ == "__main__":
    unittest.main()
