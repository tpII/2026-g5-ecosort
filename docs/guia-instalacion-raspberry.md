# EcoSort — Guía de instalación en la Raspberry Pi

Guía paso a paso para dejar funcionando, en una Raspberry Pi 3, la detección de residuos con
cámara y la comunicación por MQTT (Mosquitto). El adapter y el dashboard **no corren acá** —
van en el host cliente/servidor, ver `host/README.md`. Incluye los problemas que aparecieron
durante la puesta en marcha y cómo se resolvieron.

**Los pasos 2, 4, 5, 7 y 10 ya están empaquetados en un playbook de Ansible**
(`infra/ansible/`, ver su `README.md`): para instalar o redesplegar una Pi de una, sin escribir
estos comandos a mano cada vez. Esta guía sigue siendo la referencia de **qué** hace falta y
**por qué** — los problemas reales y sus soluciones —, y el camino a mano si Ansible no es una
opción todavía.

## Arquitectura

```
Raspberry Pi                                    Host cliente/servidor
──────────────                                  ──────────────────────
Cámara USB → ecosort_pi.py ──MQTT (Mosquitto)──→ host/adapter/     → eventos.db (SQLite)
             detecta y cuenta                    host/dashboard/   → lee esa misma base, sirve el panel web
```

Antes había un `raspberry/dashboard.py` que hacía de adapter y de dashboard
a la vez, corriendo en la propia Pi — era una prueba de integración para
validar que las piezas encajaban (con MQTT viajando por `localhost`, sin
cruzar red). Esa separación real ahora vive en `host/`, ver su `README.md`.

| Archivo | Qué hace |
|---|---|
| `raspberry/ecosort_pi.py` | Lee la cámara, decide cuándo analizar un objeto (con `deteccion.py`), lo clasifica y publica **un evento por objeto aceptado** por MQTT. Con `--video` también transmite el video. |
| `raspberry/deteccion.py` | Máquina de estados que decide **cuándo y si** analizar: exige que el objeto quede quieto y tenga tamaño de residuo, y descarta lo que el modelo ve como `ninguno` (una mano, una cara). Ver `docs/adr/0009-deteccion-en-cascada-y-rechazo.md`. |
| `raspberry/clases.py` | Traduce lo que devuelve el modelo a la clase de producto y a su compuerta (lee `schema/clases.json`). |
| `raspberry/inferencia_pi.py` | Carga el modelo TFLite y clasifica una imagen. También sirve para medir rendimiento (`--bench`). |
| `raspberry/ecosort_mqtt.py` | Publica por MQTT (desde la Pi): eventos, estado en vivo y estado online/offline. |
| `raspberry/vista_en_vivo.py` | Herramienta de prueba: video en el navegador con indicador de nitidez para enfocar. |
| `raspberry/mosquitto/ecosort.conf` | Configuración del broker Mosquitto. |
| `host/adapter/` | Se suscribe a MQTT y guarda en SQLite — corre en el host, no en la Pi. |
| `host/dashboard/` | Lee esa misma base y sirve el panel web (conteo, vivo, CSV, reinicio) — corre en el host. |
| `vision/notebooks/entrenar_colab.ipynb` | Notebook de Google Colab que entrena el modelo y lo exporta a TFLite. |
| `vision/` | Código de entrenamiento versionado (el notebook lo llama, no reimplementa nada) — ver `vision/README.md`. |
| `schema/` | El contrato de eventos: `evento.schema.json` (payload, lo valida `host/adapter/`), `clases.json` (clases y compuertas, lo lee la Pi) y `eventos.sql` (tabla). Ver `docs/contrato-mqtt.md`. |

Tópicos MQTT (`<id>` = `ecosort-01`):

| Tópico | Contenido | QoS |
|---|---|---|
| `ecosort/<id>/eventos` | Un JSON por residuo contado (formato y campos: `docs/contrato-mqtt.md`) | 1 |
| `ecosort/<id>/vivo` | Lo que ve la cámara ahora, ~3 veces por segundo | 0 |
| `ecosort/<id>/estado` | `online` / `offline` (retenido, con Last Will) | 1 |

## Requisitos

- Raspberry Pi 3 con **Raspberry Pi OS de 64 bits** (se probó con Debian 13 "trixie", `aarch64`).
  Verificar con `uname -m` → tiene que decir `aarch64`.
- Fuente de 5 V y al menos 2,5 A.
- Cámara USB (se usó una "HD USB Camera" con lente M12).
- Notebook en la misma red que la Pi. En Windows alcanza con el `cmd` (trae `ssh` y `scp`).
- Cuenta de Google para entrenar el modelo en Colab.

> **Regla de oro:** los comandos `sudo`, `apt`, `python`, `mosquitto_sub`, etc. se ejecutan
> **en la Raspberry**, dentro de la sesión SSH (el prompt dice `usuario@rasberrypi:~ $`).
> En el `cmd` de Windows (`C:\...>`) solo van `ssh`, `scp`, `ping` y `arp`.

En esta guía, `<usuario>` es el usuario configurado al grabar la SD y `<ip-de-la-pi>` la IP de
la Pi en la red (por ejemplo `192.168.100.153`).

---

## 1. Conectarse a la Pi por SSH

Desde el `cmd` de la notebook:

```cmd
ssh <usuario>@<ip-de-la-pi>
```

La primera vez pregunta si confiás en el equipo: escribir `yes`. Después pide la contraseña
(no se ve mientras se escribe).

**Encontrar la IP de la Pi:**

```cmd
arp -a
```

La Raspberry se reconoce por la dirección física que empieza con `b8-27-eb`. También se puede
resolver por nombre forzando IPv4 (el hostname de nuestra Pi es `rasberrypi`):

```cmd
ping -4 rasberrypi.local
```

> En Linux, `ping` no termina solo: se corta con **Ctrl + C**.

---

## 2. Instalar Mosquitto

Hacerlo **mientras la Pi tiene internet** (antes de configurar el modo Access Point).

```bash
sudo apt update
sudo apt install -y mosquitto mosquitto-clients python3-paho-mqtt
```

Crear la configuración con el contenido de `raspberry/mosquitto/ecosort.conf`:

```bash
sudo nano /etc/mosquitto/conf.d/ecosort.conf
```

```
listener 1883
allow_anonymous true
```

Guardar con `Ctrl + O` → `Enter` y salir con `Ctrl + X`. Ese archivo lleva **solo** esas líneas,
nunca comandos de la terminal. Después:

```bash
sudo systemctl enable --now mosquitto
sudo systemctl restart mosquitto
sudo systemctl status mosquitto
```

Tiene que decir **`active (running)`**. Con `enable`, Mosquitto arranca solo al encender la Pi.

---

## 3. Probar la comunicación MQTT

En la Pi, dejar escuchando (la terminal queda en blanco esperando, es normal):

```bash
mosquitto_sub -h localhost -t "ecosort/prueba" -v
```

En la notebook, con la app gráfica **MQTTX** (https://mqttx.app):

1. Nueva conexión → Host `<ip-de-la-pi>`, Port `1883` → **Connect**.
2. Topic `ecosort/prueba` → escribir un mensaje → enviar.

El mensaje aparece en la terminal de la Pi. El topic tiene que coincidir **exactamente**
(un punto de más al final y no llega).

---

## 4. Cámara USB

```bash
lsusb                              # tiene que aparecer "HD USB Camera"
sudo apt install -y v4l-utils fswebcam
v4l2-ctl --list-devices            # la cámara figura con /dev/video0 y /dev/video1
```

Usar **`/dev/video0`**: el `video1` es de metadatos. Los `/dev/video1x` son del chip de la Pi.

Foto de prueba (en la Pi) y descarga a la notebook (en el `cmd`):

```bash
fswebcam -d /dev/video0 -r 640x480 -S 10 --no-banner prueba.jpg
```

```cmd
scp <usuario>@<ip-de-la-pi>:~/prueba.jpg .
```

---

## 5. Entorno de Python y TFLite en la Pi

```bash
sudo apt install -y python3-venv python3-opencv
python3 -m venv --system-site-packages ~/ecosort-venv
source ~/ecosort-venv/bin/activate
pip install ai-edge-litert
```

- `ai-edge-litert` es el intérprete de TensorFlow Lite (Google lo renombró "LiteRT"). Instala
  solo lo necesario para ejecutar el modelo, no TensorFlow completo.
- `--system-site-packages` permite que el entorno use OpenCV y paho-mqtt instalados con `apt`.

Verificar:

```bash
python -c "from ai_edge_litert.interpreter import Interpreter; print('TFLite OK')"
```

Para que el entorno se active solo en cada sesión SSH (una sola vez):

```bash
echo 'source ~/ecosort-venv/bin/activate' >> ~/.bashrc
```

---

## 6. Entrenar el modelo (Google Colab)

> **Si `raspberry/modelo/` ya tiene `ecosort_int8.tflite` y `labels.txt`, este paso se puede
> saltear:** el modelo entrenado viene en el repo. Solo hace falta reentrenar para mejorarlo
> (por ejemplo, con fotos propias del gabinete).

Se usa **transfer learning sobre MobileNetV2** preentrenada con ImageNet (ADR 0001), entrenada
con el dataset TrashNet (6 clases: cardboard, glass, metal, paper, plastic, trash).

1. Entrar a https://colab.research.google.com → *Subir* →
   `vision/notebooks/entrenar_colab.ipynb`.
2. *Entorno de ejecución → Cambiar tipo de entorno de ejecución → GPU (T4)*.
   Si no conecta, probar con **CPU** (tarda más, el resultado es el mismo).
3. *Entorno de ejecución → Ejecutar todas*. Al final se descarga `ecosort_modelo.zip`.

Copiar `ecosort_int8.tflite`, `ecosort_fp32.tflite` y `labels.txt` a `raspberry/modelo/`.

> El escalado de la imagen está **dentro** del modelo: se le pasa la imagen RGB 0–255 tal cual.

---

## 7. Copiar los archivos a la Pi

Desde el `cmd`, parado en la carpeta del repo:

```cmd
scp -r raspberry <usuario>@<ip-de-la-pi>:~/ecosort
scp -r schema <usuario>@<ip-de-la-pi>:~/ecosort
```

Queda todo en `~/ecosort` en la Pi (si esa carpeta ya existía, se crea `~/ecosort/raspberry`).
**El orden importa:** `raspberry` primero, `schema` después — si `~/ecosort` todavía no existe, el primer
`scp` la crea con lo que copia. La Pi necesita `schema/clases.json` junto a los scripts (o en la carpeta
de al lado): con eso traduce las etiquetas del modelo a la clase de producto y a la compuerta. Sin ese
archivo, `ecosort_pi.py` no arranca y dice qué falta.

---

## 8. Medir rendimiento

```bash
cd ~/ecosort
python inferencia_pi.py modelo/ecosort_int8.tflite --bench
python inferencia_pi.py modelo/ecosort_fp32.tflite --bench
vcgencmd measure_temp
vcgencmd get_throttled
```

Resultados en nuestra Raspberry Pi 3 (sin disipador):

| Modelo | Latencia media | p95 | Velocidad | RAM pico |
|---|---|---|---|---|
| **int8** | **31 ms** | 40 ms | ~32 fps | 155 MB |
| fp32 | 81 ms | 87 ms | ~12 fps | 171 MB |

Temperatura 43,5 °C, `throttled=0x0`. **Se usa el modelo int8.**

---

## 9. Enfocar la cámara (vista en vivo)

```bash
cd ~/ecosort
python vista_en_vivo.py
```

Abrir `http://<ip-de-la-pi>:8000`. La barra muestra la **nitidez**: aflojar el tornillo de la
lente M12, girarla buscando el valor más alto con un objeto donde van a caer los residuos, y
volver a ajustar el tornillo. El botón *Descargar foto* sirve para juntar imágenes para el dataset.

Con `--modelo modelo/ecosort_int8.tflite` también muestra la clase detectada.
Cortar con `Ctrl + C` antes de seguir: la cámara la puede usar un solo programa a la vez.

---

## 10. Sistema completo: detector (Pi) + adapter/dashboard (host)

El detector corre **en la Pi**, por SSH. El adapter y el dashboard corren
**en el host cliente/servidor** (tu propia notebook, no por SSH) — ver
`host/README.md` para el detalle de esos dos procesos.

**En la Pi**, por SSH:

```bash
cd ~/ecosort
source ~/ecosort-venv/bin/activate
nohup python ecosort_pi.py --modelo modelo/ecosort_int8.tflite --video > detector.log 2>&1 &
```

Si el broker o el `dispositivo_id` no son los de siempre (`localhost` / `ecosort-01`), se pasan
como `--broker` / `--dispositivo`, o con las variables `ECOSORT_BROKER` / `ECOSORT_DISPOSITIVO`
(el flag gana si se dan los dos) — cómodo para no tener que escribirlos cada vez en una sesión SSH.

Con Ansible (`infra/ansible/`, `tasks/servicio.yml`) esto queda como un servicio `systemd`
(`ecosort_pi.service`) en vez de un `nohup` a mano: arranca solo al encender la Pi y se reinicia
si el proceso se cae (ADR 0006). El broker y el `dispositivo_id` de esa Pi quedan en
`/etc/ecosort/ecosort_pi.env` (esas mismas variables), no hardcodeados en el `.service` — ver
`infra/ansible/README.md`. `sudo systemctl start ecosort_pi` en vez del `nohup`, y
`journalctl -u ecosort_pi -f` en vez de `cat detector.log`.

**En tu notebook** (directo, sin SSH — con Docker instalado, ver `host/README.md`):

```bash
cd host
ECOSORT_BROKER=<ip-de-la-pi> docker compose up -d --build
```

Levanta el adapter y el dashboard como dos contenedores (podés encenderlos antes que la Pi: reintentan
solos hasta que el broker aparece). Sin Docker, `host/README.md` explica cómo correr los scripts directo.

Durante los primeros 2 segundos la cámara tiene que ver la escena **vacía** (aprende el fondo).
Después, abrir **`http://localhost:8080`** en tu notebook (no en la IP de la Pi — el dashboard
corre en tu máquina):

- **En vivo:** residuo que ve la cámara, confianza y video.
- **Residuos detectados:** total y conteo por tipo.
- **Últimos registros:** hora, residuo y confianza.
- **Descargar datos (CSV):** todos los registros, listo para Excel.
- **Reiniciar datos:** borra los registros (pide confirmación).

Los datos quedan en un volumen de Docker (`eventos-data`) y sobreviven a reinicios y a `docker compose
down`; solo `docker compose down -v` los borra. Para sacarlos, el botón *Descargar datos (CSV)*.

```bash
pkill -f ecosort_pi.py        # en la Pi: detener el detector
cat detector.log              # en la Pi: ver mensajes / errores
docker compose logs -f        # en el host (carpeta host/): ver adapter y dashboard
docker compose down           # en el host: detener adapter y dashboard (los datos quedan)
```

Ajustes: los umbrales de la detección están en `Parametros` de `raspberry/deteccion.py`
(`umbral_cambio`, `frames_quietud`, `area_max`, `umbral_conf`, `umbral_descarte`...) y se usan desde
`PARAMETROS` en `ecosort_pi.py`. Son valores iniciales **sin calibrar** con la cámara del gabinete.
Con `--video` el texto de arriba de la imagen muestra qué está haciendo ("analizando...", la clase
aceptada, o "no reconocido" con el motivo).

---

## 11. Modo Access Point (red WiFi propia de la Pi)

Hasta acá, la Pi y la notebook comparten la misma red WiFi (la de tu casa o la del lugar), con
internet de por medio. El modo Access Point es distinto: **la Pi crea su propia red WiFi cerrada**
(sin salida a internet) y la notebook se conecta directo a ella — así el sistema no depende de que
haya una red externa disponible, ni de que los dos estén en la misma LAN de un tercero.

**Nada del resto del sistema cambia.** MQTT, `host/adapter/`, `host/dashboard/` y
Prometheus/`node_exporter` (sección 12) siguen funcionando exactamente igual — todo viaja por IP, y a ese nivel
da lo mismo si la red es la de tu casa o la que arma la propia Pi. Lo único que cambia es:

- la IP de la Pi pasa a ser **fija, `192.168.20.1`** (en vez de la que le asigne el router de turno), y
- la notebook tiene que estar conectada a la red WiFi **"EcoSort"**, no a la de internet.

Eso significa, en la práctica: `ECOSORT_BROKER=192.168.20.1 docker compose up -d --build` en vez de
la IP que tuviera la Pi ese día (paso 10), y lo mismo con el *target* de Prometheus en
`host/prometheus/prometheus.yml` (paso 12) — ningún otro cambio en `host/`.

### Probado el 2026-12-06 — advertencia importante antes de tocar esto

El chip WiFi de esta Raspberry Pi 3 (Broadcom, driver `brcmfmac`) **no soporta de forma confiable el
modo concurrente** (una interfaz `wlan0` conectada a una red mientras otra interfaz virtual hace de
Access Point al mismo tiempo). Se probó así (`iw dev wlan0 interface add uap0 type __ap` + `hostapd`
sobre `uap0`) y el firmware del chip se colgó por completo — se perdió la red (ping y SSH) tanto en
`uap0` como en `wlan0`, y la única forma de recuperarlo fue **desenchufar y volver a enchufar la Pi**
(pasó dos veces en la misma tarde). No es un problema de la SD ni de software: es una limitación real
de esta placa con ese driver. **No reintentar el modo concurrente** — ir directo por la opción de
abajo, que reemplaza `wlan0` por completo (sin concurrencia) y no mostró ese problema.

También se probó primero el hotspot integrado de NetworkManager (`nmcli connection add type wifi ...
802-11-wireless.mode ap ... ipv4.method shared`), más simple de armar, pero falló siempre con
`Hotspot network creation took too long, failing activation`. La causa: `iw reg get` mostraba el
dominio regulatorio global en `AR`, pero el `phy#0` de esta placa queda en `99: DFS-UNSET`
("self-managed": el driver no toma el dominio regulatorio global ni lo que fija `raspi-config
nonint do_wifi_country AR`). `hostapd` sí logra levantar la radio igual, seteando `country_code`
en su propio archivo de configuración — por eso el procedimiento de abajo usa `hostapd` directo,
no el hotspot de NetworkManager.

### Procedimiento que funcionó (manual, probado de punta a punta)

Usa `hostapd` (la radio y la seguridad WPA2) + `dnsmasq` (reparte IPs por DHCP) directo sobre
`wlan0` — sin interfaz virtual. Mientras está activo, `wlan0` deja la red de internet que tuviera
conectada (una sola placa WiFi no puede estar en dos redes a la vez); por eso conviene hacerlo con
teclado y monitor conectados directo a la Pi, no por SSH — si se corta la red a mitad de camino,
una sesión local no depende de ella para seguir escribiendo comandos.

**1. Instalar lo que falte** (con la Pi todavía en su red de siempre, con internet):
```bash
sudo apt update && sudo apt install -y hostapd dnsmasq
```

**2. Sacarle el control de `wlan0` a NetworkManager y asignarle la IP fija:**
```bash
sudo nmcli device set wlan0 managed no
sudo ip addr flush dev wlan0
sudo ip addr add 192.168.20.1/28 dev wlan0
sudo ip link set wlan0 up
```

**3. Configurar `hostapd`** (`/etc/hostapd/hostapd.conf` — cambiar `wpa_passphrase`):
```bash
sudo tee /etc/hostapd/hostapd.conf > /dev/null << 'EOF'
interface=wlan0
driver=nl80211
ssid=EcoSort
hw_mode=g
channel=11
country_code=AR
ieee80211d=1
wmm_enabled=1
auth_algs=1
wpa=2
wpa_passphrase=CAMBIAR-ESTA-CLAVE
wpa_key_mgmt=WPA-PSK
rsn_pairwise=CCMP
EOF
```

**4. Levantar `hostapd` y `dnsmasq`:**
```bash
sudo hostapd -B /etc/hostapd/hostapd.conf     # -B: en segundo plano
sudo dnsmasq --interface=wlan0 --bind-interfaces \
  --dhcp-range=192.168.20.2,192.168.20.14,255.255.255.240,24h
```

**5. Desde la notebook:** conectarse por WiFi a la red **"EcoSort"** con la clave elegida. Debería
asignar una IP tipo `192.168.20.x` por DHCP. Confirmar con `ssh ecosort@192.168.20.1`.

**Para volver a la red normal** (recupera internet en la Pi):
```bash
sudo pkill hostapd; sudo pkill dnsmasq
sudo nmcli device set wlan0 managed yes
sudo nmcli connection up Personal-540   # o el nombre de la red que corresponda
```
Un reinicio de la Pi también alcanza: nada de este procedimiento quedó persistido en disco salvo
`hostapd.conf` (que no se usa solo, no hay servicio habilitado) — al reiniciar, NetworkManager
retoma `wlan0` y reconecta solo a la red de siempre.

### Persistencia: empaquetada en Ansible, validada contra la Pi real

Lo de arriba es manual, pensado para probar que el diseño funciona (y funciona). La parte de
dejarlo persistente — unidades `systemd` propias (`ecosort-ap-netif.service`,
`ecosort-ap-hostapd.service`, `ecosort-ap-dnsmasq.service`) que le sacan `wlan0` a NetworkManager
desde el arranque y levantan `hostapd`/`dnsmasq` solas — ya está escrita en
`infra/ansible/tasks/modo_ap.yml` (ver `infra/ansible/README.md`, sección "Modo Access Point").
Queda detrás de `ecosort_ap_enabled: false` a propósito, porque implica más superficie de riesgo
(si algo queda mal escrito, la Pi puede arrancar sin red en absoluto) — se activa a mano con
`-e ecosort_ap_enabled=true` cuando se la quiera correr. Las plantillas tienen tests
(`infra/ansible/tests/test_modo_ap_templates.py`), y **ya se corrió contra la Pi real, sobreviviendo
un reinicio** (ver `BITACORA.md`, Semana 14) — con un detalle a tener en cuenta: esta Pi no soporta
AP+STA concurrente, así que si `wlan0` ya estaba conectado a otra red como estación antes de correr
la receta, hace falta un reinicio completo (no alcanza con reiniciar NetworkManager en caliente)
para que el AP levante limpio.

---

## 12. node_exporter + Prometheus (salud del dispositivo, opcional)

Separado del dato de negocio (`schema/eventos.sql`): CPU, RAM, temperatura, y si la Pi sigue viva.
CLAUDE.md, decisión 6, y ADR 0005/0006/0007 ya lo preveían; automatizado en
`infra/ansible/tasks/node_exporter.yml`.

**En la Pi** (vía Ansible, `--tags node_exporter` o en una corrida normal del playbook): instala
`node_exporter` como binario estático + unidad `systemd` propia (mismo criterio que Mosquitto y
`ecosort_pi.py` — nada de Docker en la Pi, ver ADR 0006), escuchando en `:9100`.

**En el host** (`host/docker-compose.yml`): un tercer servicio, `prom/prometheus`, que scrapea
`http://192.168.20.1:9100/metrics` cada 15s (config fija en `host/prometheus/prometheus.yml` — no
hay variable de entorno acá, Prometheus no la sustituye solo; si tu Pi no está en esa IP, editar el
archivo a mano). Abrir `http://localhost:9090` para la UI propia de Prometheus.

**Sin Grafana** (ADR 0005): es secundario al dashboard de negocio, la UI propia de Prometheus
alcanza para ver las métricas. Integrarlo como segundo datasource *dentro* del dashboard propio
(la visión completa de la ADR 0005) queda pendiente — hoy son dos paneles separados.

---

## Problemas frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `Could not resolve hostname raspberrypi.local` | El hostname es `rasberrypi` | Usar la IP o `rasberrypi.local` |
| `Permission denied (publickey,password)` | Usuario o contraseña incorrectos | Usar el usuario configurado en el Imager |
| `client_loop: send disconnect: Connection reset` | Se cortó el SSH (red o suspensión de la notebook) | Volver a conectar; usar `nohup` para lo que tiene que seguir corriendo |
| `"sudo" no se reconoce...` en Windows | Comando de Linux ejecutado en el `cmd` | Entrar primero por `ssh` |
| Mosquitto `status=3`, `Unknown configuration variable "sudo"` | Se pegaron comandos dentro de `ecosort.conf` | Dejar solo `listener 1883` y `allow_anonymous true` |
| `cat` se queda colgado | Se ejecutó sin archivo | `Ctrl + C` |
| El mensaje MQTT no llega | Topic distinto (espacio o punto de más) | Revisar que coincida exactamente |
| `ModuleNotFoundError: ai_edge_litert` | Entorno virtual sin activar | `source ~/ecosort-venv/bin/activate` |
| `No se pudo abrir /dev/video0` | Otro programa usa la cámara | `pkill -f vista_en_vivo.py` / `pkill -f ecosort_pi.py` |
| Colab: "no se ha podido conectar el entorno" | Sin GPU disponible o bloqueo del navegador/red | Cambiar a CPU, desactivar extensiones, probar otra red |
| La Pi se reinicia o anda lenta | Fuente floja o temperatura | `vcgencmd get_throttled` debe dar `0x0` |
| Hotspot de NetworkManager: `Hotspot network creation took too long` | Dominio regulatorio del chip WiFi (`phy#0`) no sincronizado (self-managed) | Usar `hostapd` directo en vez del hotspot de NetworkManager (sección 11) |
| Se corta toda la red (`wlan0` y la interfaz AP) al activar un AP concurrente | El chip de esta Pi no soporta modo AP+STA simultáneo (driver `brcmfmac`) | Desenchufar y reenchufar la Pi; no usar el modo concurrente (sección 11) |

---

## Limitaciones conocidas y próximos pasos

- **TrashNet no representa la cámara real:** sus fotos son objetos sobre fondo blanco con buena
  luz. Con la cámara del gabinete el modelo acierta menos. Solución: juntar fotos propias dentro
  del gabinete (50–100 por clase) y reentrenar con el mismo notebook.
- **Faltan las 4 clases finales** (plástico, papel, vidrio, orgánico): TrashNet no tiene orgánico.
  Se resuelve con el dataset propio.
- **Pendiente:** control de las 5 salidas por GPIO (LEDs en octubre, servos en noviembre; el contrato ya
  las prevé, ver `docs/adr/0008-contrato-de-eventos.md`).
- **Modo Access Point:** probado manualmente de punta a punta (sección 11) — funciona. La
  persistencia (`systemd` + Ansible, para que no haga falta rearmarlo a mano después de cada
  reinicio) ya está escrita (`infra/ansible/tasks/modo_ap.yml`), pero todavía no se corrió contra
  la Pi real. Hasta que se valide esa corrida, se sigue usando la red compartida con internet para
  el día a día.
