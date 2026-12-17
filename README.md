# 2026-g5-ecosort — EcoSort

![EcoSort — Clasificador de Residuos Inteligente](docs/banner.png)


**Taller de Proyecto II 2026 — Grupo G5**

Clasificador automático de residuos en 5 categorías (plástico, papel, vidrio,
orgánico y metal) basado en visión por computadora sobre Raspberry Pi 3, con un
mecanismo físico de 5 compuertas y un pipeline de datos hacia un dashboard de
monitoreo propio.

> **Estado del repositorio:** Semana 15 — **presentación final entregada** (17/12), con el sistema
> probado en vivo frente al docente: pipeline completo (modelo → Raspberry Pi en modo Access Point
> propio `192.168.20.1`, validado contra la Pi real incluyendo que sobrevive un reinicio → MQTT →
> host cliente/servidor → dashboard) funcionando de punta a punta. El actuador real de esta entrega
> es **LED por compuerta** (`raspberry/leds.py`, 4 GPIO; la compuerta de metal todavía sin
> actuador físico) — `servos.py` sigue en el repo pero sin resolver (sospecha: caída de tensión de
> la fuente ATX bajo carga). La clase `ninguno` (ADR 0009, rechaza lo que no es un residuo) se
> pobló con fotos propias y **se probó en vivo durante la demo**: una mano frente a cámara no abrió
> ninguna compuerta. De paso se corrigió ruido de etiquetado real en el dataset público TrashNet
> (35 imágenes de `trash/` eran en los hechos papel) y se reentrenó: **82,7% → 87,2% de exactitud**.
> Ya pasada la presentación, y fuera del alcance obligatorio de la materia, se sumaron
> `node_exporter` + Prometheus para la salud del dispositivo (CLAUDE.md, decisión 6) — **implementados
> y probados contra la Pi real**, como panel propio en `:9090`, todavía sin integrar como datasource
> dentro del dashboard de negocio. Roles del equipo repartidos por área (ver tabla de Equipo).

---

## Equipo

| Integrante | usuario | área |
|---|---|---|
| Francisco Estrada | `festradax07` | Diseño, backend, frontend y comunicación (MQTT, adaptador, schema, CI, dashboard) |
| Micaela Taini | `mikitalinda` | Modelo (`vision/`, datos, entrenamiento) |
| David Alvarez | `davidalvarezok` | Firmware (servos/GPIO) |

Docente/cátedra: Gastón Maron, seguimiento de decisiones vía los ADR de `docs/adr/`.

---

## Visión general del sistema


```mermaid
---
config:
  theme: redux
---
flowchart LR
     subgraph PI["🍓 Raspberry Pi 3 — modo Access Point · 192.168.20.1 (validado contra la Pi real)"]
        CAM["📷 <br/> Cámara USB"]
        LEDS["💡 <br/>LEDs x4<br/>GPIO 18/23/24/25 · compuerta 5 (metal) sin actuador"]
        SERVOS["⚙️ <br/>Servos x4 (SG90)<br/>código presente, sin resolver (fuente ATX bajo carga)"]
        INF["🐍 <br/> INFERENCIA<br/>TFLite int8 · detección en cascada · GPIO"]
        MOSQ["📡 <br/>MOSQUITTO<br/>Broker MQTT"]
        NODEEXP["📈 <br/>NODE_EXPORTER<br/>cpu · ram · temp (systemd)"]

        CAM --> INF
        INF -->|GPIO x4| LEDS
        INF -.->|sin usar| SERVOS
        INF -->|event!| MOSQ
    end

    subgraph HOST["💻 Host cliente / servidor · 192.168.20.2 (misma red AP)"]
        ADAPTER["🐍 <br/>ADAPTER MQTT<br/>paho-mqtt · valida contrato · INSERT"]
        SQLITE["🗄️ <br/> SQLITE DB<br/>eventos.db (WAL) · eventos_rechazados"]
        BACKEND["🖥️ <br/>DASHBOARD BACKEND<br/>API HTTP + SSE (/api/estadisticas/*)"]
        FRONTEND["📊 <br/>DASHBOARD FRONTEND<br/>panel + Chart.js"]
        PROM["🔥 <br/>PROMETHEUS<br/>scrapea node_exporter · panel propio :9090, separado del dashboard"]
        ADAPTER -->|Insert| SQLITE
        SQLITE -->|lee| BACKEND
        BACKEND -->|API/SSE| FRONTEND
    end

    MOSQ -->|"MQTT · WiFi (AP)"| ADAPTER
    NODEEXP -->|"Scrape · WiFi (AP)"| PROM
```

Versión renderizada: [`docs/arquitectura-mmd.png`](docs/arquitectura-mmd.png) — **pendiente de
regenerar** tras este último cambio del diagrama (no hay `mermaid-cli`/`npm` instalado en este
entorno; el bloque de arriba y `docs/diagramas/arquitectura.mmd` ya están al día, el PNG no).
El diagrama original en drawio queda como referencia histórica en
[`docs/diagramas/`](docs/diagramas/).

### Componentes

- **Producto (dispositivo):** gabinete con cámara, tolva, plataforma fija de
  **5 compuertas** (una por clase, ADR 0008) y la Raspberry Pi 3 en el
  interior. El actuador real de esta entrega es un **LED por compuerta**
  (`raspberry/leds.py`, 4 GPIO — la compuerta de metal todavía no tiene
  actuador físico); los servos reales (`raspberry/servos.py`) están
  conectados al mismo contrato de detección pero sin resolver (sospecha:
  caída de tensión de la fuente ATX bajo carga, ver `BITACORA.md`).
- **Inferencia:** *fine-tuning* de MobileNetV2 (código propio en
  [`vision/`](vision/), no una herramienta drag-and-drop, ver ADR 0001),
  exportado a **TFLite int8**. Antes de publicar un evento, una máquina de
  estados (`raspberry/deteccion.py`, ADR 0009) exige que el objeto quede
  quieto y tenga tamaño de residuo, y descarta lo que el modelo ve como
  `ninguno` (una mano, una cara, un animal).
- **Transporte:** **MQTT** con **Mosquitto** como broker corriendo en la
  propia Pi.
- **Persistencia:** **SQLite** (`eventos.db`), poblada por un script
  adaptador (Python + `paho-mqtt`) suscripto al tópico de eventos.
- **Visualización:** **dashboard propio (Front End)**, leyendo el dato de
  negocio desde SQLite — reemplaza a Grafana a pedido del docente (ver
  [ADR 0005](docs/adr/0005-dashboard-propio-reemplaza-grafana.md)).
- **Observabilidad del dispositivo (extra, fuera del alcance obligatorio de
  la materia — sumado por el equipo para uso propio):** `node_exporter` en
  la Pi (`infra/ansible/tasks/node_exporter.yml`, systemd, sin Docker) +
  **Prometheus** como tercer servicio de `host/docker-compose.yml`,
  scrapeando `192.168.20.1:9100` cada 15 s — **implementado y probado
  contra la Pi real**. Hoy es un panel propio separado (`:9090`), todavía
  sin integrar como datasource dentro del dashboard de negocio ni con
  reglas de alerting.

### Red

**Diseño:** la Pi arma su propia red en modo Access Point, `192.168.20.0/28` (14 hosts usables),
Pi en `.1`, host cliente/servidor en `.2`. El tráfico MQTT nunca sale de esta red, por lo que se
acepta operar **sin TLS ni autenticación**.

**Hoy:** el modo Access Point está **validado contra la Pi real, incluyendo que sobrevive un
reinicio** (`hostapd` + `dnsmasq` propios por systemd, persistidos vía
[`infra/ansible/tasks/modo_ap.yml`](infra/ansible/tasks/modo_ap.yml) — esta placa no soporta AP+STA
concurrente en la misma radio, ver `docs/guia-instalacion-raspberry.md`, sección 11/12, y
`BITACORA.md` Semana 13/14 para el detalle de la investigación). El adapter y el dashboard ya
apuntan a `192.168.20.1` por defecto, sin necesidad de reconfigurarlos.

---

## Modelo — [`vision/`](vision/)

Transfer learning (ADR 0001) sobre el dataset público
[TrashNet](https://github.com/garythung/trashnet) (`vision/data/trashnet/`,
7 clases hoy: cardboard, glass, metal, `ninguno`, paper, plastic, trash),
mapeadas a las 5 clases de producto **en el borde** (`schema/clases.json`,
ADR 0008), no en el entrenamiento — ver `vision/classes.py`. Se corrigió
ruido de etiquetado real del dataset público (35 imágenes de `trash/` eran
en los hechos papel, reclasificadas a `paper/`) y se sumó la clase
`ninguno` (ADR 0009, rechaza lo que no es un residuo) con fotos propias —
todavía pocas (8), suficientes para el parche puntual de la entrega, lejos
de la recolección sistemática que señala `vision/README.md`. Sigue
faltando la clase `organico` propia (TrashNet no la tiene). Último
reentrenamiento (`--head-epochs 15 --finetune-epochs 15`, el default del
proyecto): **82,7% → 87,2% de exactitud** (metodología y matriz de
confusión en [`docs/validacion.md`](docs/validacion.md) — ojo, ese
documento todavía describe la vuelta anterior a este reentrenamiento,
pendiente de actualizar). Backbone por defecto: **MobileNetV2 224px**, el
mismo que está desplegado en `raspberry/modelo/`; `mobilenetv3small` queda
como alternativa para comparar en igualdad de condiciones. Se entrena en
Colab
([`vision/notebooks/entrenar_colab.ipynb`](vision/notebooks/entrenar_colab.ipynb))
o local/Docker — ver [`vision/README.md`](vision/README.md).

## Raspberry Pi — [`raspberry/`](raspberry/)

Lo que corre **en la Pi**: captura por cámara USB, inferencia TFLite,
conteo de objetos por diferencia de fondo y publicación MQTT (Mosquitto).
Ya no incluye el dashboard — ver la sección siguiente. Guía completa de
puesta en marcha:
[`docs/guia-instalacion-raspberry.md`](docs/guia-instalacion-raspberry.md).

## Host cliente/servidor — [`host/`](host/)

Lo que corre **fuera de la Pi**, en la misma LAN: el adapter (MQTT → SQLite,
único INSERT real, ADR 0003) y el dashboard (backend + frontend, lee esa
misma base). Dos procesos independientes, no un monolito — ver
[`host/README.md`](host/README.md) para el porqué y cómo correrlos.

---

## Documentos y entregas

| Documento | Contenido |
|---|---|
| [`docs/Plan de Proyecto-G5.pdf`](<docs/Plan de Proyecto-G5.pdf>) | Plan de Proyecto entregado (requerimientos, objetivos, alcance) |
| [`docs/entregas/entrega-2.pdf`](docs/entregas/entrega-2.pdf) | Informe de Avance 2 (11/10) — módulo de la Raspberry Pi. **No pasa el chequeo de formato de [`prolijito`](https://github.com/festradax07/prolijito) todavía** (ver `docs/entregas/README.md`). |
| [`docs/presentaciones/EcoSort_Presentacion.pdf`](docs/presentaciones/EcoSort_Presentacion.pdf) | PowerPoint de la presentación del proyecto |
| [`docs/circuito-de-alimentacion/Circuito de alimentación.pdf`](<docs/circuito-de-alimentacion/Circuito de alimentación.pdf>) | Circuito de alimentación de Raspberry Pi, servos y demás componentes |
| [`docs/modelo-ideas/varios-prototipos-propuestos.pdf`](docs/modelo-ideas/varios-prototipos-propuestos.pdf) | Prototipos de maqueta evaluados para el gabinete |

---

## Estructura del repositorio

```
.
├── README.md
├── BITACORA.md                              # Bitácora semanal del equipo
├── docs/
│   ├── Plan de Proyecto-G5.pdf              # Entrega del Plan de Proyecto
│   ├── arquitectura-mmd.png                 # Render del diagrama Mermaid
│   ├── arquitectura-software.png            # Diagrama de arquitectura (versión anterior)
│   ├── entregas/entrega-2.pdf               # Informe de Avance 2 (ver docs/entregas/README.md)
│   ├── adr/                                 # Architecture Decision Records
│   │   ├── 0001-modelo-preentrenado-vs-finetune.md
│   │   ├── 0002-plataforma-4-compuertas-collar.md
│   │   ├── 0003-mqtt-sqlite-como-contrato.md
│   │   ├── 0004-grafana-vs-dashboard-propio.md
│   │   ├── 0005-dashboard-propio-reemplaza-grafana.md
│   │   ├── 0006-systemd-vs-docker-en-la-pi.md
│   │   ├── 0007-docker-compose-en-el-host.md
│   │   ├── 0008-contrato-de-eventos.md
│   │   └── 0009-deteccion-en-cascada-y-rechazo.md
│   ├── circuito-de-alimentacion/
│   │   └── Circuito de alimentación.pdf
│   ├── diagramas/
│   │   ├── arquitectura.mmd                 # Fuente Mermaid (canónica)
│   │   └── TDP2 - ECOSORT-SYSTEM-DIAGRAM(4).drawio   # Fuente drawio (histórica)
│   ├── modelo-ideas/
│   │   ├── prototipo-vista-general-1.png
│   │   └── varios-prototipos-propuestos.pdf
│   └── presentaciones/
│       └── EcoSort_Presentacion.pdf
├── vision/                                   # entrenamiento del modelo (ver vision/README.md)
│   ├── data/trashnet/                       # dataset TrashNet versionado
│   ├── notebooks/entrenar_colab.ipynb       # entrena en Colab, llama a estos scripts
│   ├── models.py, train.py, evaluate.py, export_tflite.py, webcam_test.py
│   └── Dockerfile, docker-compose.yml       # entrenar/evaluar/exportar reproducible
├── raspberry/                                # corre EN la Pi
│   ├── modelo/                              # ecosort_int8.tflite, ecosort_fp32.tflite, labels.txt
│   ├── ecosort_pi.py, inferencia_pi.py, ecosort_mqtt.py, vista_en_vivo.py
│   ├── deteccion.py, clases.py             # cuándo y si analizar (ADR 0009); vocabulario de clases
│   ├── leds.py                              # actuador real de esta entrega (--leds, 4 GPIO)
│   ├── servos.py                            # actuador con servos reales — sin resolver (--servos)
│   ├── tests/test_deteccion.py
│   └── mosquitto/ecosort.conf
├── host/                                     # corre en el host cliente/servidor, no en la Pi
│   ├── docker-compose.yml                   # adapter + dashboard + prometheus (docker-compose.dev.yml: broker local)
│   ├── adapter/adapter.py                   # MQTT -> SQLite, único INSERT real
│   ├── prometheus/prometheus.yml            # scrape estático a node_exporter en 192.168.20.1:9100
│   └── dashboard/
│       ├── backend/backend.py, estadisticas.py  # API + panel; agregaciones para graficar
│       └── frontend/index.html
├── schema/                                   # el contrato de eventos (docs/contrato-mqtt.md)
│   ├── evento.schema.json, clases.json, eventos.sql
│   └── tests/test_contrato.py
├── infra/ansible/                            # instalar/desplegar la Pi (ver su README.md)
│   ├── pi.yml, tasks/*.yml                   # Mosquitto, cámara, entorno Python, despliegue, servicio,
│   │                                          # modo_ap (AP persistente), node_exporter
│   └── templates/                            # ecosort_pi.service.j2 (ADR 0006), unidades del modo AP,
│                                              # node_exporter.service.j2
└── .github/prolijito/ecosort-entrega.yaml    # perfil de formato para docs/entregas/ (job "entrega" del CI)
```

`docs/validacion.md` (metodología de validación del modelo + matriz de confusión) ya está
versionado, aunque describe la vuelta de entrenamiento anterior a la de esta semana — pendiente de
actualizar con los números nuevos (82,7% → 87,2%). El dashboard propio ya existe, sin framework
todavía (ver [ADR 0005](docs/adr/0005-dashboard-propio-reemplaza-grafana.md)).

---

## Decisiones de arquitectura (ADRs)

| # | Decisión | Estado |
|---|---|---|
| [0001](docs/adr/0001-modelo-preentrenado-vs-finetune.md) | Fine-tuning de MobileNetV2 con código propio (export TFLite int8), no una herramienta drag-and-drop | Aceptado |
| [0002](docs/adr/0002-plataforma-4-compuertas-collar.md) | Plataforma fija de compuertas (una por clase), reemplaza 3 iteraciones previas — ampliada por la ADR 0008 a 5 | Aceptado |
| [0003](docs/adr/0003-mqtt-sqlite-como-contrato.md) | Transporte MQTT + Mosquitto; persistencia SQLite vía adaptador propio | Aceptado |
| [0004](docs/adr/0004-grafana-vs-dashboard-propio.md) | Grafana (+ Prometheus/node_exporter opcional) en vez de dashboard propio | Rechazada — reemplazada por ADR 0005 |
| [0005](docs/adr/0005-dashboard-propio-reemplaza-grafana.md) | Dashboard propio (Front End) leyendo SQLite, en vez de Grafana — a pedido del docente. Prometheus queda como panel separado, todavía sin integrar como datasource del dashboard | Aceptado |
| [0006](docs/adr/0006-systemd-vs-docker-en-la-pi.md) | Servicios en la Pi (Mosquitto, inferencia, node_exporter) corren con systemd, no Docker | Aceptado |
| [0007](docs/adr/0007-docker-compose-en-el-host.md) | Servicios del host (adapter, dashboard, luego Prometheus) se despliegan con Docker Compose | Aceptado |
| [0008](docs/adr/0008-contrato-de-eventos.md) | Contrato de eventos v1: 5 clases de producto y 5 compuertas (metal incluido; LEDs en octubre), validación en el adapter | Aceptado (26/9) |
| [0009](docs/adr/0009-deteccion-en-cascada-y-rechazo.md) | Detección en cascada (quietud, tamaño, modelo) y clase `ninguno` para rechazar lo que no es un residuo (manos, caras, animales) | Aceptado (26/9) |



## Estado actual y pendientes

Detalle semana a semana (hardware, despliegue, calibración, lo que falta) se lleva únicamente en
[`BITACORA.md`](BITACORA.md), para no mantener el mismo seguimiento duplicado en dos archivos.

Lo más urgente hoy: resolver los servos reales (`servos.py`, sospecha de caída de tensión de la
fuente ATX bajo carga — sigue sin confirmarse con multímetro); esta entrega quedó con LEDs como
actuador. En segundo lugar, `ninguno` sigue con muy pocas fotos (8) y hay 5 imágenes ambiguas de
`trash/` en TrashNet sin decidir — ninguno de los dos es bloqueante, quedan para cuando haya tiempo.

Cronograma general: entregas de octubre y noviembre cumplidas, presentación final entregada el
17/12. ML fue la ruta crítica de principio a fin; la observabilidad del dispositivo
(`node_exporter`/Prometheus) se sumó recién al final, ya sin presión de entrega y fuera del
alcance obligatorio de la materia — queda como mejora para el equipo, no como parte evaluada.
