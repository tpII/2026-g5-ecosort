"""Renderiza las plantillas del modo Access Point (infra/ansible/templates/ecosort-ap-*) con
Jinja2 puro (sin Ansible) y valida el resultado.

No reemplaza correrlo contra una Pi real (la sección 11 de docs/guia-instalacion-raspberry.md ya
se probó a mano de punta a punta; esto solo prueba que las plantillas no tienen errores de sintaxis
y arman bien el .conf y las units) — ver tasks/modo_ap.yml.

    pip install jinja2
    python -m unittest discover -s infra/ansible/tests -v
"""

import unittest
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

AQUI = Path(__file__).resolve().parent
PLANTILLAS = AQUI.parent / "templates"
_env = Environment(loader=FileSystemLoader(str(PLANTILLAS)))

VARS_BASE = {
    "ecosort_ap_ssid": "EcoSort",
    "ecosort_ap_channel": 11,
    "ecosort_ap_country": "AR",
    "ecosort_ap_network": "192.168.20.1/28",
    "ecosort_ap_dhcp_range": "192.168.20.2,192.168.20.14,255.255.255.240,24h",
    "ecosort_ap_passphrase": "clave-de-prueba",
}


def renderizar(nombre, **variables):
    return _env.get_template(nombre).render(**{**VARS_BASE, **variables})


class HostapdConf(unittest.TestCase):
    def test_no_quedan_placeholders_sin_resolver(self):
        salida = renderizar("ecosort-ap-hostapd.conf.j2")
        self.assertNotIn("{{", salida)
        self.assertNotIn("}}", salida)

    def test_trae_ssid_canal_pais_y_passphrase(self):
        salida = renderizar("ecosort-ap-hostapd.conf.j2")
        self.assertIn("interface=wlan0", salida)
        self.assertIn("ssid=EcoSort", salida)
        self.assertIn("channel=11", salida)
        self.assertIn("country_code=AR", salida)
        self.assertIn("wpa_passphrase=clave-de-prueba", salida)
        self.assertIn("wpa=2", salida)


class NetifService(unittest.TestCase):
    def test_fija_la_ip_antes_de_levantar_el_ap(self):
        salida = renderizar("ecosort-ap-netif.service.j2")
        self.assertIn("ExecStart=ip addr add 192.168.20.1/28 dev wlan0", salida)
        self.assertIn("RemainAfterExit=yes", salida)

    def test_corre_antes_que_hostapd(self):
        salida = renderizar("ecosort-ap-netif.service.j2")
        self.assertIn("Before=ecosort-ap-hostapd.service", salida)


class HostapdService(unittest.TestCase):
    def test_depende_de_la_unidad_de_red(self):
        salida = renderizar("ecosort-ap-hostapd.service.j2")
        self.assertIn("After=ecosort-ap-netif.service", salida)
        self.assertIn("Requires=ecosort-ap-netif.service", salida)

    def test_usa_el_conf_propio_no_el_de_fabrica(self):
        salida = renderizar("ecosort-ap-hostapd.service.j2")
        self.assertIn("ExecStart=/usr/sbin/hostapd /etc/hostapd/ecosort-ap.conf", salida)


class DnsmasqService(unittest.TestCase):
    def test_depende_de_hostapd(self):
        salida = renderizar("ecosort-ap-dnsmasq.service.j2")
        self.assertIn("After=ecosort-ap-hostapd.service", salida)
        self.assertIn("Requires=ecosort-ap-hostapd.service", salida)

    def test_solo_escucha_en_wlan0_no_en_todas_las_interfaces(self):
        # --interface + --bind-interfaces, y --conf-file=/dev/null para no heredar el
        # /etc/dnsmasq.conf de fábrica (que no está scopeado a wlan0).
        salida = renderizar("ecosort-ap-dnsmasq.service.j2")
        self.assertIn("--interface=wlan0", salida)
        self.assertIn("--bind-interfaces", salida)
        self.assertIn("--conf-file=/dev/null", salida)

    def test_trae_el_rango_dhcp(self):
        salida = renderizar("ecosort-ap-dnsmasq.service.j2")
        self.assertIn("--dhcp-range=192.168.20.2,192.168.20.14,255.255.255.240,24h", salida)


if __name__ == "__main__":
    unittest.main()
