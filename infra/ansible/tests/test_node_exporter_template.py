"""Renderiza templates/node_exporter.service.j2 con Jinja2 puro (sin Ansible) y valida el
resultado — mismo criterio que test_ecosort_pi_service_template.py.

No reemplaza correr el playbook contra una Pi real (eso se hace a mano y se registra en
BITACORA.md) — prueba que la plantilla no tiene errores de sintaxis.

    pip install jinja2
    python -m unittest discover -s infra/ansible/tests -v
"""

import unittest
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

AQUI = Path(__file__).resolve().parent
PLANTILLAS = AQUI.parent / "templates"
_env = Environment(loader=FileSystemLoader(str(PLANTILLAS)))


class ServicioNodeExporter(unittest.TestCase):
    def setUp(self):
        self.salida = _env.get_template("node_exporter.service.j2").render()

    def test_las_secciones_systemd_estan_presentes(self):
        for seccion in ("[Unit]", "[Service]", "[Install]"):
            self.assertIn(seccion, self.salida)

    def test_no_quedan_placeholders_sin_resolver(self):
        self.assertNotIn("{{", self.salida)
        self.assertNotIn("}}", self.salida)

    def test_corre_como_usuario_dedicado_no_root(self):
        self.assertIn("User=node_exporter", self.salida)

    def test_reinicia_solo_si_falla(self):
        self.assertIn("Restart=on-failure", self.salida)


if __name__ == "__main__":
    unittest.main()
