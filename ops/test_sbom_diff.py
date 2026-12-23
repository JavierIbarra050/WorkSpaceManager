import contextlib
import io
import json
import unittest
from unittest.mock import patch

import sbom_diff


def sbom(**versiones):
    paquetes = [
        {"name": nombre, "versionInfo": version, "externalRefs": [{"referenceType": "purl"}]}
        for nombre, version in versiones.items()
    ]
    return {"packages": [{"name": "directorio-analizado"}, *paquetes]}


def comparar(anterior, nuevo):
    salida = io.StringIO()
    with (
        patch("sys.argv", ["sbom_diff.py", "audit"]),
        patch("sys.stdin", io.StringIO(json.dumps([anterior, nuevo]))),
        contextlib.redirect_stdout(salida),
    ):
        sbom_diff.main()
    return salida.getvalue()


class SbomDiff(unittest.TestCase):
    def test_lista_los_paquetes_nuevos_actualizados_y_retirados(self):
        informe = comparar(sbom(Serilog="3.0.0", Dapper="2.0.0"), sbom(Serilog="3.1.0", Newtonsoft="13.0.3"))

        self.assertIn("| Serilog | 3.0.0 | 3.1.0 |", informe)
        self.assertIn("| Newtonsoft | - | 13.0.3 |", informe)
        self.assertIn("| Dapper | 2.0.0 | - |", informe)

    def test_avisa_cuando_no_hay_cambios(self):
        informe = comparar(sbom(Serilog="3.0.0"), sbom(Serilog="3.0.0"))

        self.assertIn("1 paquetes antes, 1 ahora.", informe)
        self.assertIn("Sin cambios en las dependencias.", informe)


if __name__ == "__main__":
    unittest.main()
