"""Compuertas de EcoSort simuladas con 4 LED, uno por categoría.

Fallback para la entrega: los 4 servos SG90 tienen un problema de torque/tensión sin resolver
(ver BITACORA.md, Semana 12, y la sección 4.7 del Informe de Avance 3) y no llegan a completar el
giro de 90°. Para poder mostrar el recorrido end-to-end con una reacción real de salida, se
reemplaza temporalmente cada servo por un LED (ADR 0008 ya preveía esto: "en octubre las cinco
salidas se simulan con LEDs"). No usa los mismos pines GPIO que servos.py — se cableó con lo que
ya estaba armado en la protoboard al momento de la demo (ver tabla PINES) — pero sí la misma
interfaz de software, así que no hace falta tocar nada del lado de la detección ni del contrato
de eventos.

Pruebas sueltas (sin cámara ni modelo), en la Pi y con el entorno activado:
    python leds.py --test              # prende cada LED, uno por uno
    python leds.py --abrir 2           # prende y apaga solo el LED 2

Desde el detector:
    python ecosort_pi.py --modelo ecosort_int8.tflite --leds

Compuertas:  1 = plástico | 2 = papel/cartón | 3 = vidrio | 4 = orgánico

Conexión de cada LED (2 cables, con una resistencia de 220-330 ohm en serie):
    cátodo (pata corta) -> GND (cualquier pin GND de la Pi, todos son el mismo nodo)
    ánodo (pata larga)  -> resistencia -> pin GPIO de la tabla PINES

A diferencia de los servos, un LED se alimenta directo del pin GPIO de la Pi (3,3 V, unos pocos
mA con la resistencia puesta): no hace falta la fuente externa ni pigpio. Por eso este módulo no
depende de gpiozero.pins.pigpio ni de PiGPIOFactory.
"""

import argparse
import threading
import time

from gpiozero import LED

# compuerta -> número de GPIO (numeración BCM). Pines reales del cableado de la demo del
# 2026-12-05/06 (protoboard sin fuente ATX) — no son los mismos que servos.py (17/27/22/23)
# porque se armaron con lo que ya estaba conectado en ese momento, ver BITACORA.md Semana 13.
PINES = {1: 18, 2: 23, 3: 24, 4: 25}
NOMBRES = {1: "plástico", 2: "papel/cartón", 3: "vidrio", 4: "orgánico"}

SEGUNDOS_PRENDIDO = 2.0   # cuánto tiempo queda prendido, igual que SEGUNDOS_ABIERTA en servos.py


class Compuertas:
    """Misma interfaz que servos.Compuertas (.pines, .abrir(n), .cerrar()) para que
    ecosort_pi.py no necesite distinguir si hay servos o LEDs conectados."""

    def __init__(self, pines=None):
        self.pines = pines or PINES
        self.leds = {}
        self._lock = threading.Lock()
        for n, pin in self.pines.items():
            self.leds[n] = LED(pin)
            time.sleep(0.1)
        print(f"[leds] listas las compuertas simuladas {sorted(self.leds)} (apagadas)")

    def abrir(self, n, segundos=SEGUNDOS_PRENDIDO):
        """Prende el LED n, lo deja `segundos` y lo apaga. No bloquea al detector."""
        if n not in self.leds:
            print(f"[leds] la compuerta {n} no existe")
            return
        threading.Thread(target=self._ciclo, args=(n, segundos), daemon=True).start()

    def _ciclo(self, n, segundos):
        with self._lock:
            led = self.leds[n]
            print(f"[leds] compuerta {n} ({NOMBRES.get(n, '')}): ON")
            led.on()
            time.sleep(segundos)
            led.off()

    def cerrar(self):
        for led in self.leds.values():
            try:
                led.off()
                led.close()
            except Exception:
                pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="prender cada LED, uno por uno")
    ap.add_argument("--abrir", type=int, metavar="N", help="prender y apagar el LED N")
    args = ap.parse_args()

    c = Compuertas()
    try:
        if args.test:
            for n in sorted(c.leds):
                print(f"Probando compuerta {n} ({NOMBRES[n]}), pin GPIO{PINES[n]}...")
                c._ciclo(n, 1.0)
        elif args.abrir:
            c._ciclo(args.abrir, SEGUNDOS_PRENDIDO)
        else:
            ap.print_help()
    finally:
        c.cerrar()
