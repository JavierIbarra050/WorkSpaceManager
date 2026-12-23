import contextlib
import io
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

os.environ.setdefault("JIRA_URL", "https://jira.example")
os.environ.setdefault("JIRA_EMAIL", "pruebas")
os.environ.setdefault("JIRA_TOKEN", "pruebas")

import dora

INICIO = datetime(2026, 12, 7, 10, tzinfo=timezone.utc)


def despliegue(version, hora, exito=True, rollback=False):
    return {
        "tag": f"audit/v{version}", "componente": "audit", "version": version,
        "exito": exito, "rollback": rollback, "fin": INICIO + timedelta(hours=hora),
    }


def generar_informe(lista, incidentes=()):
    salida = io.StringIO()
    with contextlib.redirect_stdout(salida):
        dora.informe(lista, list(incidentes))
    return salida.getvalue()


class ChangeFailureRate(unittest.TestCase):
    def test_un_rollback_no_cuenta_como_despliegue_pero_marca_el_anterior(self):
        lista = [despliegue("1.0.0", 0), despliegue("1.0.1", 1), despliegue("1.0.0", 2, rollback=True)]

        dora.marcar_fallos(lista, [])
        informe = generar_informe(lista)

        self.assertIn("| Change failure rate | 1/2 = 50.0 % |", informe)
        self.assertIn("2 despliegues correctos", informe)

    def test_un_smoke_test_fallido_cuenta_una_vez_aunque_haya_incidente(self):
        lista = [despliegue("1.0.0", 0), despliegue("1.0.1", 1, exito=False)]

        dora.marcar_fallos(lista, [{"fields": {"labels": ["causa-cambio", "audit-v1.0.1"]}}])

        self.assertIn("| Change failure rate | 1/2 = 50.0 % |", generar_informe(lista))

    def test_un_rollback_marca_la_version_activa_y_no_la_que_ya_habia_fallado(self):
        lista = [
            despliegue("1.0.0", 0), despliegue("1.0.1", 1), despliegue("1.0.2", 2, exito=False),
            despliegue("1.0.0", 3, rollback=True),
        ]

        dora.marcar_fallos(lista, [])

        self.assertEqual([False, True, True, False], [bool(d["fallo"]) for d in lista])

    def test_volver_a_desplegar_la_misma_version_no_es_un_fallo(self):
        lista = [despliegue("1.0.0", 0), despliegue("1.0.0", 1, rollback=True)]

        dora.marcar_fallos(lista, [])

        self.assertIn("| Change failure rate | 0/1 = 0.0 % |", generar_informe(lista))


class LeadTime(unittest.TestCase):
    def test_va_del_primer_commit_no_desplegado_al_fin_del_despliegue(self):
        commits = {
            "audit/v1.0.0": {"a": INICIO - timedelta(hours=5)},
            "audit/v1.0.1": {
                "a": INICIO - timedelta(hours=5),
                "b": INICIO + timedelta(hours=1),
                "c": INICIO + timedelta(hours=2),
            },
        }
        lista = [despliegue("1.0.0", 0), despliegue("1.0.1", 4)]

        with patch.object(dora, "shas_con_cambios", lambda repo, tag, carpetas, **filtros: dict(commits[tag])):
            dora.calcular_lead_time("repo", lista, INICIO)

        self.assertEqual([5.0, 3.0], [d["lead_time_h"] for d in lista])

    def test_la_mediana_se_redondea(self):
        lista = [despliegue("1.0.0", 0), despliegue("1.0.1", 1)]
        for d, lead_time in zip(lista, (410.42, 410.48)):
            d.update(lead_time_h=lead_time, fallo=[])

        self.assertIn("| Lead time for changes (mediana) | 410.45 h |", generar_informe(lista))


class Mttr(unittest.TestCase):
    def test_va_de_la_alerta_a_la_restauracion_y_omite_los_abiertos(self):
        def incidente(clave, estado, resuelto):
            return {"key": clave, "fields": {
                "summary": "Caída", "created": "2026-12-07T10:00:00.000+0000", "resolutiondate": resuelto,
                "status": {"statusCategory": {"key": estado}},
            }}

        filas = dora.calcular_mttr([
            incidente("WSM-20", "done", "2026-12-07T10:06:00.000+0000"),
            incidente("WSM-21", "indeterminate", None),
        ])

        self.assertEqual([6.0, None], [f["minutos"] for f in filas])


class InformeCompleto(unittest.TestCase):
    def test_junta_los_datos_de_github_y_de_jira(self):
        def github(ruta, **parametros):
            if ruta.endswith("/deployments"):
                return [
                    {"id": 1, "created_at": "2026-12-07T12:00:00Z", "ref": "audit/v1.0.0",
                     "payload": {"componente": "audit", "version": "1.0.0"}},
                    {"id": 2, "created_at": "2026-12-01T12:00:00Z"},
                    {"id": 3, "created_at": "2026-12-07T13:00:00Z"},
                ]
            if ruta.endswith("/1/statuses"):
                return [{"state": "success", "created_at": "2026-12-07T12:30:00Z"}, {"state": "in_progress"}]
            if ruta.endswith("/3/statuses"):
                return [{"state": "in_progress"}]
            return [{"sha": "a", "commit": {"author": {"date": "2026-12-07T10:00:00Z"}}}]

        def buscar(jql, campos):
            if "labels = incidente" not in jql:
                return []
            return [{"key": "WSM-20", "fields": {
                "summary": "Caída", "created": "2026-12-07T11:00:00.000+0100",
                "resolutiondate": "2026-12-07T11:06:00.000+0100", "status": {"statusCategory": {"key": "done"}},
            }}]

        salida = io.StringIO()
        with (
            patch("sys.argv", ["dora.py", "--repo", "usuario/repo", "--desde", "2026-12-06"]),
            patch.object(dora, "github", github),
            patch.object(dora.jira, "buscar", buscar),
            contextlib.redirect_stdout(salida),
        ):
            dora.main()

        informe = salida.getvalue()
        self.assertIn("1 despliegues correctos", informe)
        self.assertIn("| Lead time for changes (mediana) | 2.5 h |", informe)
        self.assertIn("| MTTR (media) | 6.0 min (1 incidentes resueltos) |", informe)
        self.assertIn("| WSM-20 | Caída | 07/12 10:00 | 07/12 10:06 | 6.0 |", informe)


if __name__ == "__main__":
    unittest.main()
