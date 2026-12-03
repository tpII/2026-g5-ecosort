**EcoSort: Clasificador de Residuos Inteligente**

Informe de Avance 3

Noviembre de 2026

Autores

Juan David Alvarez (03100/2)

Micaela Taini (03345/2)

Francisco Estrada (02999/3)

Ingeniería en Computación - Taller de Proyecto II (I1118)

2º Cuatrimestre de 2026 - **Docente Tutor:** Gastón Marón

Índice

*(Insertar índice automático antes de exportar a PDF — Insertar > Índice. Debe incluir número de página; ver nota de formato al final de este documento.)*

# 1. Descripción General del Proyecto

EcoSort es un punto de reciclaje inteligente que identifica, mediante visión artificial, la categoría de un residuo en el momento en que se deposita y lo deriva al contenedor correspondiente sin intervención humana en la clasificación. El Plan de Proyecto entregado el 13/09/2026 estableció como objetivo general clasificar el residuo en una de cuatro categorías (plástico, papel, vidrio y orgánico) y accionar una compuerta física, con la inferencia ejecutándose íntegramente en una Raspberry Pi 3, sin conexión a internet.

Este documento es el **tercer** informe de avance del grupo. El primero fue el Plan de Proyecto (13/09); el segundo, el Informe de Avance 2 (11/10, `docs/entregas/entrega-2.pdf`), documentó en profundidad el módulo de la Raspberry Pi pero dejó fuera el resto del sistema. La devolución del 15/10 señaló ese y otros problemas de fondo (sección 1.3 de esa devolución); este informe los atiende punto por punto (sección 4.2) y cubre el **proyecto completo**, con el trabajo de los tres integrantes.

## 1.1 Modificaciones a partir de evaluaciones de la cátedra

Acumulado de las dos devoluciones recibidas hasta hoy (Plan de Proyecto y Informe de Avance 2):

- **Plataforma física:** definida y cerrada con el docente una plataforma fija de compuertas, una por clase, todas cerradas en reposo (reemplaza torreta rotativa y rampa con aletas). La cátedra confirmó la disponibilidad de servomotores SG90.
- **Interfaz de monitoreo:** a pedido del docente, se reemplazó una herramienta de monitoreo preexistente (Grafana) por un *dashboard* propio, desarrollado por el grupo (ADR 0005, sección 1.2).
- **Documentación de la arquitectura:** el diagrama se mantiene como texto versionado en el repositorio (`docs/diagramas/arquitectura.mmd`), no solo como imagen.
- **Quinta clase y quinta compuerta (metal):** a partir de la devolución del Informe de Avance 2, que señaló que las cuatro categorías del Plan dejaban `metal` y `trash` (basura) "sin compuerta", el equipo decidió **sumar `metal` como clase y compuerta propias** (la cátedra confirmó la disponibilidad de un quinto servomotor SG90). El sistema pasa de 4 a **5 clases y 5 compuertas** (ADR 0008). `trash`/basura, que tampoco tiene equivalente en el producto, se sigue derivando a `organico` — ver la discusión del punto 3 de la devolución en la sección 4.2.
- **Fuente de los servos:** el Plan preveía una fuente dedicada de 5 V ≥ 2-3 A; en la práctica se usa una **fuente ATX de PC**, provista por la cátedra, con su riel de +5 V expuesto. Es un cambio respecto del Plan, señalado como pendiente de declarar en la devolución anterior (punto 2.1.3) y que se declara formalmente acá.

## 1.2 Decisiones adoptadas durante el desarrollo

Decisiones tomadas por el equipo desde el Plan de Proyecto, documentadas como *Architecture Decision Records* (**ADR**) en `docs/adr/` y referenciadas desde el código y la documentación:

- **Modelo** (ADR 0001): en lugar de un detector de objetos como *You Only Look Once* (YOLO), se adoptó un clasificador de imágenes basado en MobileNetV2 con *transfer learning*, entrenado en Google Colab y exportado a TensorFlow Lite con cuantización a enteros de 8 bits (int8). Código propio en `vision/`, no una herramienta de arrastrar y soltar.
- **Conjunto de datos:** se utilizó TrashNet como línea base, sumando fotos propias (sección 4.5) para cubrir las debilidades que TrashNet no resuelve (clase `organico`, variedad de objetos por clase).
- **Transporte de datos** (ADR 0003): protocolo *Message Queuing Telemetry Transport* (**MQTT**) con el *broker* Mosquitto ejecutándose en la propia Raspberry Pi.
- **Conteo por objeto:** mecanismo de detección de presencia por diferencia de fondo, de modo que cada residuo genere un único evento — superado luego por la detección en cascada (ver abajo).
- **Contrato de eventos versionado** (ADR 0008): el *schema* del evento MQTT, el vocabulario de clases y el *schema* SQL son fuentes únicas versionadas (`schema/`), con *tests* automáticos que verifican que no diverjan entre sí. Define las **5 clases y 5 compuertas** actuales.
- **Detección en cascada y rechazo** (ADR 0009, nueva desde el Informe de Avance 2): antes de clasificar, una máquina de estados (`raspberry/deteccion.py`) exige presencia, quietud (~1 s) y un tamaño plausible de residuo; solo entonces corre el modelo, sobre los cuadros más nítidos. Se agregó además la clase `ninguno` (una mano, una cara, un animal) para que lo que no es un residuo nunca abra una compuerta ni genere un evento.
- **Separación `raspberry/` / `host/`:** lo que antes corría todo en la Pi por `localhost` (prueba de integración temprana) se separó en dos procesos independientes: `raspberry/` (lo que necesita hardware de la Pi: cámara y, desde esta entrega, GPIO) y `host/` (adaptador MQTT→SQLite y *dashboard*, en un equipo externo de la misma red local, **LAN**).
- **Arranque de servicios en la Pi** (ADR 0006): `systemd`, no *Docker* — con reinicio automático si el proceso se cae, empaquetado con *Ansible* (`infra/ansible/`, sección 4.4.5).
- **Arranque de servicios en el host** (ADR 0007): *Docker Compose*, para el adaptador y el *dashboard*.
- **Dashboard propio** (ADR 0004 rechazada, ADR 0005 aceptada): a pedido del docente, reemplaza a Grafana. Corre sin *framework*, con la biblioteca estándar de Python y SQLite.

## 1.3 Cambios respecto del Informe de Avance 2

La devolución recibida el 15/10/2026 pidió explícitamente diez correcciones. La Tabla 3 (sección 4.2) las detalla una por una; en resumen, respecto del informe anterior:

- Este informe documenta el **sistema completo** (modelo, Raspberry Pi, *host*, firmware y despliegue), no solo el módulo de la Raspberry Pi.
- El diseño descrito coincide con el vigente en el repositorio a la fecha de esta entrega: 5 clases y 5 compuertas, detección en cascada, arranque por `systemd`/Ansible, materiales actualizados (sensor de distancia, *buzzer*, LED de estado, quinto servo).
- Se corrigieron los pines de los servos (ya no hay discrepancia entre el texto y la figura: ver Tabla 2 en la sección 4.4.1 y la Figura 2).
- Se aclara la persistencia: existe una única base `eventos.db`, en el *host*, con un único proceso que escribe (sección 4.4.3).
- `servos.py` ya está en el repositorio (`raspberry/servos.py`) y se documenta el *dashboard* vigente, no el panel de prueba anterior (sección 4.4.3).
- Se fija el objetivo de latencia de punta a punta (sección 4.3) y se documenta por qué todavía no se midió de punta a punta.
- Se declara el cambio de fuente de los servos (ATX) y se incorpora la observación de la devolución sobre la carga mínima del riel de +5 V (sección 4.7).

## 1.4 Alcance de este documento

El presente informe documenta el estado del proyecto completo a noviembre de 2026: el modelo de clasificación y su validación empírica (Micaela Taini), la captura, detección y comunicación en la Raspberry Pi (Francisco Estrada), el adaptador y el *dashboard* en el *host* externo (Francisco Estrada), el control de los servomotores por **GPIO** (*General Purpose Input/Output*, salidas de propósito general de la Raspberry Pi) (Juan David Alvarez), y el despliegue automatizado con Ansible (Francisco Estrada). Se declara explícitamente qué está probado contra hardware real y qué no, sin excepciones.

# 2. Materiales

La Tabla 1 lista los elementos de hardware del proyecto con su estado, actualizada respecto del Informe de Avance 2 (quinto servo, sensor de distancia, *buzzer* y LED de estado sumados por la ADR 0009; *breadboard* y *jumpers* sumados para el banco de pruebas de los servos).

| Ítem | Objetivo | Cant. | Estado | Costo aprox. |
|---|---|---|---|---|
| Raspberry Pi 3 | Procesador, inferencia y servidor local | 1 | Disponible, operativa | Sin costo |
| Fuente cargador micro-USB (5 V / 2,5 A) | Alimentación de la Raspberry Pi y la cámara | 1 | Disponible | — |
| MicroSD 64 GB clase A1/A2 | Almacenamiento y sistema de archivos | 1 | Disponible | Sin costo |
| Cámara USB con lente M12 de enfoque manual | Captura de imagen | 1 | Disponible, probada tras un cambio de puerto USB (sección 4.7) | Sin costo |
| Servo SG90 | Accionamiento de la compuerta de cada clase | 4 | Probados individualmente en banco de pruebas: señal correcta, movimiento con torque/rango insuficiente — diagnóstico en curso (sección 4.7) | Sin costo |
| Quinto servo SG90 (compuerta de metal) | Accionamiento de la compuerta 5 (`schema/clases.json` ya la reserva) | 1 | Pendiente de conseguir e integrar al código | A relevar |
| Fuente de computadora ATX (riel de +5 V) | Alimentación de los servos, separada de la Raspberry Pi | 1 | Provista por la cátedra; cable de alimentación original fallado y reemplazado; capacidad del riel bajo carga real de los servos aún sin confirmar (sección 4.7) | Sin costo |
| *Breadboard* de medio tamaño (30 columnas) y *jumpers* macho-macho | Banco de pruebas de los servos antes del montaje definitivo | 1 juego | Disponible, en uso | Costo bajo, a cargo del equipo |
| Sensor de distancia (*Time of Flight*, **ToF**) | Disparador de la detección, capa 0 de la ADR 0009 | 1 | A relevar | A relevar |
| *Buzzer* o parlante pequeño | Señales sonoras de la máquina de estados (ADR 0009) | 1 | A relevar | A relevar |
| LED de estado | Señales visuales de la máquina de estados (ADR 0009) | 2 a 4 | A relevar | A relevar |
| Plataforma de modelado (cartón corrugado o impresión 3D) | Mecanismo de clasificación | 1 | Pendiente | A relevar |

*Tabla 1. Materiales del proyecto, estado y costo aproximado.*

# 3. Esquema Gráfico del Proyecto

La Figura 1 presenta el esquema del sistema completo: captura y clasificación en la Raspberry Pi, publicación por MQTT, y persistencia más visualización en el *host* externo. Reemplaza al esquema parcial (solo Raspberry Pi) del Informe de Avance 2.

*(Insertar `docs/arquitectura-mmd.png`, ya versionado en el repositorio — render del diagrama fuente `docs/diagramas/arquitectura.mmd` — como Figura 1.)*

*Figura 1. Esquema del sistema EcoSort: Raspberry Pi 3 (captura, detección, inferencia, control de GPIO) y host cliente/servidor (adaptador MQTT→SQLite, dashboard).*

La cámara USB entrega imágenes a una máquina de estados de detección (presencia, quietud ~1 s, tamaño plausible, sección 4.4.1), basada en OpenCV, que decide si lo que apareció es un residuo. Cuando lo es, el clasificador TensorFlow Lite (int8) estima la clase y la confianza sobre los cuadros más nítidos. El publicador MQTT envía al *broker* Mosquitto, que se ejecuta en la propia Raspberry Pi, un mensaje por cada residuo contado y otro, más frecuente, con el estado en vivo. Del lado de la Raspberry Pi, si el resultado corresponde a una compuerta con servo instalado, se acciona el GPIO correspondiente. Del lado del *host* externo, un adaptador se suscribe al mismo *broker*, valida cada evento contra el contrato (`schema/evento.schema.json`) y lo persiste en una única base SQLite; el *dashboard*, un proceso separado, lee esa misma base y expone una **interfaz de programación de aplicaciones** (**API**, por sus siglas en inglés) HTTP con el estado en vivo y estadísticas agregadas.

La Figura 2 muestra las conexiones físicas vigentes. Se emplean dos ramas de alimentación independientes para impedir que los picos de corriente de los servos reinicien la Raspberry Pi: una fuente alimenta la placa y, a través de ella, la cámara USB; la fuente ATX alimenta únicamente los servos. Ambas ramas comparten tierra (*ground*, **GND**), condición necesaria para que la señal de control de modulación por ancho de pulso (**PWM**, *Pulse Width Modulation*) tenga una referencia común. Las señales de control salen de los pines **GPIO** 17, 27, 22 y 23 (numeración **BCM**, *Broadcom*), que corresponden a los pines físicos 11, 13, 15 y 16 del conector de 40 pines — ya corregidos respecto del Informe de Avance 2, donde el texto y la figura no coincidían (devolución, punto 2.2.1). La compuerta 5 (metal) está reservada en el contrato de eventos pero todavía no tiene servo físico asignado.

*(Actualizar o reemplazar la Figura 2 del Informe de Avance 2 con los pines vigentes de esta tabla antes de exportar — la imagen anterior mostraba GPIO 13, 18, 22 y 23.)*

*Figura 2. Esquema de conexiones y circuito de alimentación de la Raspberry Pi, la cámara y los servos.*

# 4. Grado de Avance

## 4.1 Grado de Avance por Parte

La Tabla 2 resume el grado de avance aproximado de cada parte del sistema completo. Los porcentajes son estimaciones del grupo respecto de lo previsto para la entrega final y no resultan de una medición.

| Parte | Avance | Estado |
|---|---|---|
| Preparación de la Raspberry Pi (sistema operativo, entorno de Python, Mosquitto) | 95 % | Automatizada con *Ansible* (`infra/ansible/`) y probada contra dos Raspberry Pi físicas distintas; falta el modo *Access Point*. |
| Captura de imágenes y ajuste de la cámara | 90 % | Estable a 640 × 480; recuperada tras un cambio de puerto USB (sección 4.7); falta exponer el índice de cámara como variable del servicio. |
| Modelo de clasificación (entrenamiento, validación y exportación) | 70 % | Validado empíricamente con metodología documentada (sección 4.5): 82,7 % de *accuracy* con datos propios sumados; faltan `organico` y los negativos de `ninguno`. |
| Detección en cascada y rechazo | 80 % | Máquina de estados con 19 *tests*, probada con cámara y modelo reales; umbrales calibrados una primera vez con la cámara real; falta la sesión de falsos positivos deliberados. |
| Inferencia en la Raspberry Pi | 90 % | 31 ms por imagen con el modelo int8 (sin cambios de arquitectura esta vuelta); falta la latencia de punta a punta (sección 4.3). |
| Publicación MQTT y *broker* Mosquitto | 95 % | Contrato v1 versionado y validado por el adaptador; probado de punta a punta contra hardware real. |
| Adaptador MQTT → SQLite | 90 % | Único proceso que escribe en `eventos.db`; valida cada evento y guarda los inválidos aparte; probado en CI y contra hardware real. |
| *Dashboard* (panel, API de estadísticas, gráficos) | 85 % | Panel en vivo y tres gráficos (`/api/estadisticas/*`) operativos; sin autenticación (aceptable dentro de la LAN cerrada del proyecto). |
| Control de servos (módulo GPIO) | 45 % | Código integrado al flujo de detección (`--servos`), probado de forma aislada contra un servo real: señal correcta, movimiento insuficiente — diagnóstico en curso (sección 4.7). Sin probar las 5 compuertas juntas ni contra un residuo real. |
| Circuito de alimentación | 80 % | Dimensionado y documentado (Tabla 4); fuente ATX provista y operativa para cargar la placa; capacidad del riel bajo la carga real de los servos sin confirmar. |
| Despliegue automatizado (*Ansible*, `systemd`) | 90 % | *Playbook* corrido con éxito contra dos Raspberry Pi físicas distintas; un *bug* de dependencias encontrado y corregido en esta vuelta (sección 4.7). |
| Documentación (guía de instalación, ADR, bitácora) | 90 % | Guía paso a paso, 9 ADR y bitácora actualizada a la fecha de esta entrega. |

*Tabla 2. Grado de avance aproximado de las partes del sistema EcoSort.*

## 4.2 Cumplimiento de los requerimientos de la devolución del Informe de Avance 2

La devolución recibida el 15/10/2026 fijó diez requerimientos explícitos para esta entrega. La Tabla 3 los contrasta con lo realizado.

| # | Requerimiento | Estado | Dónde se atiende |
|---|---|---|---|
| 1 | Presentar un informe del proyecto completo, con el trabajo de los tres integrantes | Cumplido | Todo el documento; sección 4.4 cubre modelo, Raspberry Pi, *host* y firmware por separado |
| 2 | Actualizar el diseño al vigente (clases, compuertas, detección, arranque, materiales) y declararlo como cambio | Cumplido | Secciones 1.1, 1.2 y 2 |
| 3 | Definir el destino de metal, basura y los objetos de baja confianza; considerar una compuerta de rechazo | Cumplido | ADR 0002, ADR 0008, `docs/contrato-mqtt.md`; discusión abajo |
| 4 | Corregir los pines de los servos para que coincidan el texto y la figura | Cumplido | Sección 3 (Figura 2) y Tabla en 4.4.1 |
| 5 | Aclarar la persistencia: cuántas bases existen, dónde y quién escribe | Cumplido | Sección 4.4.3 |
| 6 | Documentar el *dashboard* vigente y subir `servos.py` al repositorio | Cumplido | `raspberry/servos.py` en `main`; sección 4.4.3 documenta el *dashboard* vigente, no el panel de prueba anterior |
| 7 | Mostrar el recorrido completo, con un residuo real que accione la compuerta correcta | **No cumplido todavía** | Sección 4.6 y 4.7 — la cadena hasta MQTT/SQLite/*dashboard* está probada; el accionamiento físico del servo, no, por el problema descrito en 4.7 |
| 8 | Fijar el objetivo de latencia de punta a punta y medirlo | Parcial — objetivo fijado, medición pendiente | Sección 4.3 |
| 9 | Implementar el punto de acceso con contraseña | **No cumplido** | Sigue como limitación conocida, ver README y `docs/guia-instalacion-raspberry.md` |
| 10 | Agregar índices de figuras/tablas, numeración de página y completar la bitácora | Bitácora completada; índices y numeración a generar al exportar (ver nota de formato) | `BITACORA.md`, nota final de este documento |

*Tabla 3. Cumplimiento de los requerimientos de la devolución del Informe de Avance 2.*

Sobre el punto 3: el destino de las tres categorías pedidas por la devolución ya está definido y en producción, no es un pendiente. `metal` se resolvió sumando una clase y compuerta propias (de 4 a 5 compuertas), porque el modelo ya la distingue con buena precisión (sección 4.5) y la cátedra confirmó el quinto servo. `trash` (basura, sin equivalente en el producto) se mapea a `organico` por decisión de la ADR 0008. Los objetos de baja confianza (`incierto`, cuadros inconsistentes o por debajo del umbral) también se publican como `organico`, con un campo `motivo` que permite distinguirlos de un orgánico genuino y medir la pureza real del contenedor por separado (`/api/estadisticas/resumen`, sección 4.4.3) — así el propio modelo sigue "entendiendo" como orgánico tanto lo que es basura sin clase propia como lo que no pudo clasificar con confianza, exactamente lo que pide el requerimiento. El equipo también **consideró** la sugerencia de una compuerta de "rechazo" separada para no mezclar ambos casos con el contenedor de orgánico, y decidió **no sumarla** (ADR 0002): es un *trade-off* explícito, documentado, no un error — agregar una sexta compuerta mecánica tiene un costo de diseño físico que el equipo prefiere evitar mientras no haya volumen de eventos reales que muestre que la contaminación cruzada es un problema serio.

## 4.3 Hardware probado, requerimientos de alimentación y planificación

Se probaron con éxito, en la sesión de esta entrega: la Raspberry Pi 3 y la tarjeta microSD con Raspberry Pi OS de 64 bits (contra **dos** dispositivos físicos distintos, el propio del equipo y uno provisto por la cátedra en la Facultad), la cámara USB (incluso tras un cambio de puerto), la red local mediante *Wi-Fi* y *Ethernet*, y el *pipeline* completo de captura → detección → inferencia → MQTT → SQLite → *dashboard* contra hardware real.

La Tabla 4 presenta la tensión y la corriente de cada componente, sin cambios respecto del Informe de Avance 2 salvo la incorporación de la observación de la devolución sobre la fuente ATX (fila final).

| Componente | Tensión | Corriente típica | Corriente máxima de diseño | Fuente |
|---|---|---|---|---|
| Raspberry Pi 3 (placa) | 5 V | 0,40 A [1] | — | Fuente 1 |
| Cámara USB | 5 V | Sin medir | 0,50 A (aprox) | Fuente 1 (vía USB) |
| Servo SG90 (reposo) | 4,8–6 V [2] | 0,01 A (aprox) | — | Fuente 2 (ATX) |
| Servo SG90 (bloqueado) | 4,8–6 V [2] | — | 0,65 A (aprox) | Fuente 2 (ATX) |
| Rama 1: Raspberry Pi y cámara | 5 V | 0,90 A (estimada) | 2,5 A | Fuente 1: 5 V / 2,5 A |
| Rama 2: cuatro servos, uno activo por vez | 5 V | 0,68 A (estimada) | 0,65 + 3 × 0,01 = 0,68 A | Fuente 2 (ATX) |
| Rama 2: cuatro servos bloqueados a la vez (peor caso) | 5 V | — | 4 × 0,65 = 2,60 A | Fuente 2: riel de +5 V ≥ 3 A (margen de 15 %) |
| Rama 2 en reposo (los 4 servos sin moverse) | 5 V | ≈ 0,04 A (estimada) | — | Fuente 2 (ATX): carga mínima a confirmar — ver sección 4.7 |

*Tabla 4. Tensión y corriente por componente y dimensionamiento de las fuentes.*

La Fuente 1 coincide con la capacidad de 2,5 A que el fabricante recomienda para la Raspberry Pi 3. La Fuente 2, dimensionada para el peor caso (2,60 A) con un margen de 15 %, justifica el intervalo de 2 a 3 A del Plan; en operación normal se mueve una única compuerta por vez (≈ 0,68 A). La devolución anterior señaló que muchas fuentes ATX necesitan una **carga mínima** en el riel de +5 V para regular correctamente, y que con los servos en reposo (≈ 40 mA en total) la tensión podría quedar fuera de rango. Esa observación se incorpora como una de las hipótesis bajo diagnóstico del síntoma descrito en la sección 4.7 (el servo recibe señal pero no gira con el torque esperado), a confirmar con mediciones de tensión bajo carga.

**Objetivo de latencia de punta a punta.** El Plan dejaba abierto "un umbral que establezcamos como por ejemplo de 2-4 segundos" (requisito 4.1). Este informe lo fija en **3 segundos**, punto medio de ese rango, medido desde que el objeto queda quieto sobre la plataforma hasta que la compuerta terminó de abrirse. La única medición disponible hoy es la de inferencia pura (31 ms, Tabla 7), muy por debajo del objetivo; la detección en cascada agrega ~1 s de quietud exigida más el tiempo de las inferencias sobre los cuadros más nítidos (~155 ms), y el servo agrega su propio tiempo de movimiento (~0,6 s más el tiempo que queda abierta la compuerta). Medirlo de punta a punta sigue pendiente: depende de que el accionamiento físico de los servos quede validado (sección 4.7), condición que todavía no se cumple.

## 4.4 Documentación del Código

El código se incorporó al repositorio del proyecto [16] en las carpetas `vision/`, `raspberry/`, `host/`, `schema/` e `infra/ansible/`.

### 4.4.1 Código que controla el hardware (Raspberry Pi y firmware)

**Cámara.** `raspberry/ecosort_pi.py` abre la cámara con la interfaz *Video4Linux2* (**V4L2**) de Linux a través de OpenCV [7], con el formato de compresión MJPG (*Motion JPEG*), resolución 640 × 480, y un único cuadro de almacenamiento intermedio para procesar siempre la imagen más reciente. Admite un argumento `--cam` para elegir el índice de dispositivo de video, necesario cuando la cámara cambia de puerto USB y el sistema operativo le asigna un índice distinto (sección 4.7); la plantilla del servicio `systemd` todavía no expone ese argumento como variable, así que hoy requiere editar el servicio a mano en ese caso (pendiente, sección 4.8). `vista_en_vivo.py` transmite el video por HTTP en el puerto 8000 con un indicador de nitidez (varianza del operador Laplaciano) para ajustar el enfoque manual de la lente M12.

**Detección en cascada (ADR 0009).** `raspberry/deteccion.py` es una máquina de estados pura (sin cámara ni GPIO, con 19 *tests*): exige presencia (la escena cambió respecto del fondo vacío), quietud (~1 s sin movimiento), y un tamaño plausible de residuo antes de clasificar; solo entonces se analizan los cinco cuadros más nítidos y se decide por el promedio de sus probabilidades. Devuelve tres resultados posibles: `aceptado` (se publica el evento con la clase detectada), `incierto` (se publica igual, forzado a `organico`, ADR 0002) y `descartado` (no genera evento: el objeto no quedó quieto, no tiene tamaño plausible, o el modelo lo clasificó como `ninguno`, una mano, una cara o un animal). Los parámetros de la cascada (`PARAMETROS` en `ecosort_pi.py`) se calibraron una primera vez contra la cámara real, con cada cambio documentado inline junto a su motivo (por ejemplo, `umbral_conf` se bajó de 0,70 a 0,55 como *trade-off* explícito, no como una mejora real de confianza — ver sección 4.7).

**Servos.** `raspberry/servos.py` define la clase `Compuertas`, que controla un servo SG90 por compuerta con la biblioteca `gpiozero` [8], usando el demonio `pigpio` [9] para generar la señal PWM por hardware y evitar el temblor (*jitter*) de la generación por *software*. Las compuertas se abren de a una por vez mediante un cerrojo, para limitar el pico de corriente (sección 4.3), y se sueltan al cerrar para que el servo no consuma ni vibre en reposo. La Tabla 5 enumera la asignación de pines vigente, ya corregida respecto del Informe de Avance 2.

| Compuerta | GPIO (BCM) | Pin físico | Estado |
|---|---|---|---|
| 1 — Plástico | GPIO17 | 11 | Probado individualmente (torque insuficiente, sección 4.7) |
| 2 — Papel/cartón | GPIO27 | 13 | Probado individualmente (torque insuficiente, sección 4.7) |
| 3 — Vidrio | GPIO22 | 15 | Probado individualmente (torque insuficiente, sección 4.7) |
| 4 — Orgánico | GPIO23 | 16 | Probado individualmente (torque insuficiente, sección 4.7) |
| 5 — Metal | Sin asignar | Sin asignar | Sin servo físico; la compuerta ya está reservada en el contrato (`schema/clases.json`) |

*Tabla 5. Asignación de pines GPIO por compuerta (`raspberry/servos.py`).*

El módulo `ecosort_pi.py` resuelve la compuerta de cada decisión con la misma regla que usa el publicador MQTT para armar el evento (`clases.compuerta_de`/`producto_de`), no con un diccionario propio: así el servo que se abre es siempre el mismo contenedor donde cae el evento. El campo `accionado` del evento es `true` únicamente cuando el servo correspondiente existe y se movió de verdad; para la compuerta 5 (metal), al no tener servo asignado, siempre queda en `false`.

### 4.4.2 Código que controla las comunicaciones

**Broker.** Mosquitto 2.x acepta por defecto únicamente conexiones locales. `raspberry/mosquitto/ecosort.conf` habilita el puerto 1883 en todas las interfaces y las conexiones anónimas, decisión que se acepta porque el tráfico no sale de la red que crea la Raspberry Pi.

**Publicador.** La clase `EcoSortMQTT` (`raspberry/ecosort_mqtt.py`) usa la biblioteca `paho-mqtt` [10], con conexión asíncrona y reintentos si el *broker* todavía no arrancó, y un mensaje de última voluntad (*Last Will and Testament*, **LWT**) para publicar `offline` si el proceso termina sin despedirse. Los tópicos son `ecosort/<id>/eventos` (un mensaje por residuo contado o incierto, calidad de servicio — **QoS** — 1), `ecosort/<id>/vivo` (estado en vivo, QoS 0) y `ecosort/<id>/estado` (`online`/`offline`, retenido). El identificador único del evento (`evento_id`, un **UUID**) permite descartar duplicados que el protocolo puede reenviar con QoS 1; la marca de tiempo del dispositivo se registra junto con la de recepción porque la Raspberry Pi 3 no tiene reloj de tiempo real (**RTC**, *Real-Time Clock*) y su hora puede ser incorrecta al arrancar sin red.

**Contrato de eventos** (ADR 0008, `docs/contrato-mqtt.md`). El *payload* del evento se define en `schema/evento.schema.json` siguiendo la especificación *JSON Schema* [12]; el vocabulario de clases, en `schema/clases.json`; la persistencia, en `schema/eventos.sql`. Son fuentes únicas: cambiarlas requiere el *review* de los tres integrantes, y un *test* de contrato (`schema/tests/`) falla en integración continua (**CI**) si alguno de los tres archivos diverge de los otros. El vocabulario vigente son **5 clases de producto y 5 compuertas** (Tabla 6).

| Clase (producto) | Compuerta | Etiquetas del modelo actual (TrashNet) |
|---|---|---|
| `plastico` | 1 | `plastic` |
| `papel` | 2 | `paper`, `cardboard` |
| `vidrio` | 3 | `glass` |
| `organico` | 4 | `trash` (y cualquier evento `incierto`, ver 4.2) |
| `metal` | 5 | `metal` |

*Tabla 6. Vocabulario de clases del contrato de eventos (`schema/clases.json`, ADR 0008).*

Además existe una lista de **descartes** (hoy, `ninguno`): etiquetas que el modelo puede devolver y significan "esto no es un residuo". Un descarte no tiene clase de producto, no abre ninguna compuerta y nunca se publica como evento.

### 4.4.3 Código del Sistema y la interfaz web (host cliente/servidor)

A diferencia del Informe de Avance 2, que documentaba un panel de prueba corriendo dentro de la propia Raspberry Pi (`raspberry/dashboard.py`, ya retirado del repositorio), el sistema vigente separa el *host* cliente/servidor en **dos procesos independientes** (`host/`, ADR 0007, desplegados con *Docker Compose*), que no se conocen entre sí y solo comparten el *broker* MQTT y un archivo SQLite:

- **`host/adapter/adapter.py`** es el **único proceso que escribe** en `eventos.db` (ADR 0003): se suscribe a `ecosort/+/eventos`, valida cada mensaje contra el contrato y guarda lo válido en la tabla `eventos`; lo que no cumple el contrato se guarda aparte, en `eventos_rechazados`, con el motivo y el *payload* crudo, para diagnosticar un publicador desalineado sin perder datos en silencio.
- **`host/dashboard/backend/backend.py`** solo **lee** esa misma base (y escribe únicamente al reiniciar los datos desde el panel, con confirmación previa del usuario). Tiene su propia suscripción MQTT para lo que no se persiste (`vivo`, `estado`).

Existe entonces **una única base `eventos.db`**, que vive en un volumen nombrado de *Docker* en el *host* (no en la Raspberry Pi, y no hay una segunda copia en ningún otro lado) — queda así resuelta la inconsistencia que señaló la devolución anterior (punto 2.2.2): no son dos procesos en dos equipos compartiendo un archivo, sino dos procesos en el mismo equipo, coordinados por el modo *Write-Ahead Logging* (**WAL**) de SQLite, que soporta un escritor y lectores concurrentes sin coordinación adicional.

`backend.py` sirve la página del panel y una **API** HTTP. La Tabla 7 enumera sus rutas, ya actualizada respecto del Informe de Avance 2 (que documentaba el panel de prueba anterior, discontinuado).

| Ruta | Función |
|---|---|
| `GET /` | Entrega la página del panel. |
| `GET /api/resumen` | Total, conteo por clase y últimos registros — lo que usa el panel en vivo. |
| `GET /api/estadisticas/resumen` | Cantidad y confianza promedio por clase, latencia (promedio, p50, p95); separa en `organico` lo genuino de lo `incierto` (pureza real del contenedor). |
| `GET /api/estadisticas/serie?agrupar=dia\|hora\|hora_del_dia` | Series temporales para los gráficos: evolución diaria y patrón horario. |
| `GET /api/estadisticas/dispositivos` | Total y primer/último evento por dispositivo (para cuando haya más de una Raspberry Pi). |
| `GET /api/stream` | Canal de eventos enviados por el servidor (*Server-Sent Events*, **SSE**) con el estado en vivo y las altas de registros. |
| `GET /api/descargar.csv` | Descarga todos los eventos en formato de valores separados por comas (**CSV**), apto para planillas de cálculo en español. |
| `POST /api/reiniciar` | Borra los datos registrados; la página solicita confirmación previa. |

*Tabla 7. Rutas HTTP del dashboard vigente (host/dashboard/backend/backend.py).*

El navegador abre un único canal SSE y reacciona a tres tipos de mensaje (`vivo`, `evento`, `estado`). Sobre `/api/estadisticas/*` el *frontend* (`host/dashboard/frontend/index.html`) dibuja tres gráficos con la biblioteca *Chart.js*: cantidad por clase (con la pureza real de `organico`), evolución diaria y patrón horario, con actualización automática. El diseño se adapta a pantallas de distinto tamaño y respeta el esquema de colores claro u oscuro.

*(Insertar una captura de pantalla actual del dashboard, mostrando los tres gráficos de /api/estadisticas/* con datos reales de la demo de la Facultad, como Figura 3. La Figura 6 del Informe de Avance 2 — una fotografía borrosa de la pantalla — queda reemplazada, atendiendo el punto 11 de la devolución.)*

*Figura 3. Panel del dashboard vigente, con los gráficos de /api/estadisticas/*.*

### 4.4.4 Software para PC o dispositivo móvil

No se desarrolló *software* específico para PC o dispositivo móvil: la interfaz es la página web de la sección 4.4.3, accesible desde el navegador de cualquier equipo conectado a la red del proyecto en el puerto 8080. No se exponen credenciales ni se requiere autenticación, lo que es aceptable mientras el tráfico no salga de la LAN cerrada del proyecto, y deja de serlo si el *dashboard* se expusiera a internet.

### 4.4.5 Despliegue automatizado (`infra/ansible/`)

Novedad respecto del Informe de Avance 2: lo que antes era una guía de instalación manual (`docs/guia-instalacion-raspberry.md`) hoy también está empaquetado como un *playbook* de *Ansible* [15], probado contra hardware real en esta entrega. Automatiza: instalación y configuración de Mosquitto, detección de la cámara, creación del entorno virtual de Python con TensorFlow Lite, sincronización de `raspberry/` y `schema/` a la Pi, y un servicio `systemd` (`ecosort_pi.service`, con reinicio automático, ADR 0006) en reemplazo del proceso manual anterior (`nohup ... &`). Lo que sigue siendo manual, y por qué: el acceso SSH inicial (es justamente cómo *Ansible* llega a la Pi), las verificaciones interactivas (probar MQTT, enfocar la cámara mirando el video) y el entrenamiento del modelo (corre en Google Colab, fuera de la Pi).

## 4.5 Modelo de clasificación y validación

**Datos.** Se utilizó TrashNet [4], con 2527 imágenes de objetos sobre fondo claro en seis clases (cartón, vidrio, metal, papel, plástico y basura), más **170 fotos propias** sumadas en esta entrega (dos rondas, sacadas con la cámara real del detector): la primera ronda (100 fotos, un objeto por clase) mostró en pruebas en vivo un *shortcut learning* (el modelo asociaba color/brillo con la clase en vez del material); la segunda ronda (70 fotos, objetos deliberadamente distintos y "difíciles" por clase) se diseñó puntualmente para cortar ese atajo.

**Entrenamiento.** *Transfer learning* sobre MobileNetV2 [3] preentrenada con ImageNet, en dos fases (cabeza congelada, luego ajuste de las últimas 40 capas), con aumento de datos, pesos por clase y detención temprana — sin cambios respecto del Informe de Avance 2. Esta vuelta se corrió con 8+8 épocas (no el *default* 15+15 del proyecto) por una restricción real de tiempo; queda pendiente repetir con el *default* completo.

**Resultados** (test set, 404 imágenes, nunca vistas en entrenamiento, *split* 70/15/15 estratificado con semilla fija):

| Clase | Precisión | *Recall* | F1 | Soporte |
|---|---|---|---|---|
| cardboard | 0,945 | 0,825 | 0,881 | 63 |
| glass | 0,813 | 0,792 | 0,803 | 77 |
| metal | 0,828 | 0,803 | 0,815 | 66 |
| paper | 0,943 | 0,883 | 0,912 | 94 |
| plastic | 0,795 | 0,805 | 0,800 | 82 |
| trash | 0,487 | 0,864 | 0,623 | 22 |
| **Exactitud (*accuracy*) global** | | | **0,827** | 404 |

*Tabla 8. Resultados de la validación del modelo sobre el test set (docs/validacion.md).*

*(Insertar `docs/validacion/confusion_matrix.png`, ya versionado en el repositorio, como Figura 4.)*

*Figura 4. Matriz de confusión del modelo vigente (test set, ronda 2).*

**Comparación contra el baseline.** El modelo en producción antes de esta vuelta (solo TrashNet, sin fotos propias) medía ≈ 79 % de *accuracy* global, con `metal` como la clase más floja (precisión 0,675). Con las 170 fotos propias: *accuracy* global 79 % → **82,7 %**; precisión de `metal` 0,675 → **0,828** (la clase que más mejoró); `glass` tiene ejemplos reales por primera vez. `trash` sigue siendo la clase más floja (0,487 de precisión, el soporte más chico del dataset).

**Validación cualitativa dirigida.** Se corrió el modelo `.tflite` int8 contra una foto de cada objeto real, incluidos los tres casos elegidos a propósito por tener color o brillo engañoso (el mate enlozado rojo clasificado como metal, la taza y el frasco de terminación brillante clasificados como plástico): **10 de 10 aciertos**, evidencia directa de que sumar variedad por clase (no solo más fotos del mismo objeto) corrigió el atajo de aprendizaje de la primera ronda.

**Inferencia en la Raspberry Pi.** Sin cambios respecto del Informe de Avance 2 (la arquitectura del modelo no cambió, solo los datos de entrenamiento): 31 ms de latencia media con el modelo int8 (vs. 81 ms en fp32), medidos con cuatro hilos, el delegado XNNPACK y 50 inferencias tras un calentamiento.

| Variante | Latencia media | Percentil 95 | Cuadros por segundo | Memoria pico (RAM) |
|---|---|---|---|---|
| fp32 | 81 ms | 87 ms | ≈ 12 | 171 MB |
| int8 (elegida) | 31 ms | 40 ms | ≈ 32 | 155 MB |

*Tabla 9. Latencia y memoria de las variantes del modelo en la Raspberry Pi 3.*

**Limitaciones conocidas, sin esconder:**

- `ninguno` sigue sin fotos propias (negativos): sigue siendo la brecha real para la validación completa del sistema.
- `organico` no tiene fotos propias, y es a propósito, no un pendiente (decisión confirmada el 11/11/2026, ver la nota agregada a la ADR 0008): se mapea de forma **permanente** desde la etiqueta `trash` de TrashNet, la clase más floja del dataset (precisión 0,487) — la pureza del contenedor de orgánico sigue siendo la más floja del sistema por diseño, no por falta de datos, igual que un evento `incierto` (ADR 0002).
- Las 170 fotos nuevas se sacaron en una sola sesión de luz y fondo: mitigan el síntoma puntual observado en vivo, no reemplazan una recolección sistemática (50 a 100 fotos por clase, varios objetos, ángulos y condiciones).
- Entrenado con menos épocas que el *default* del proyecto (8+8 en vez de 15+15) por la restricción de tiempo de esta entrega.
- La "sesión del gracioso" (intentar engañar al sistema con manos, caras, objetos raros, midiendo falsos) sigue sin hacerse.

## 4.6 Pruebas realizadas

Se realizaron, desde el Informe de Avance 2, las siguientes pruebas funcionales:

- **Despliegue:** *playbook* de Ansible corrido de punta a punta contra dos Raspberry Pi físicas distintas (la del equipo y una provista por la cátedra), incluyendo la recuperación de un *bug* real de dependencias (sección 4.7).
- **Cadena completa sin accionamiento físico:** detección de presencia, quietud y tamaño, clasificación, conteo, publicación MQTT, persistencia en SQLite y visualización en el *dashboard* (panel en vivo y los tres gráficos de `/api/estadisticas/*`), contra hardware real, con eventos reales verificados en los registros del adaptador.
- **Validación del modelo:** metodología documentada, matriz de confusión y comparación contra el baseline (sección 4.5).
- **Servos, de forma aislada:** las cuatro compuertas probadas individualmente (`servos.py --abrir N`) contra un servo real en banco de pruebas, con resultado parcial — señal PWM correcta, movimiento insuficiente (sección 4.7).

**No se probó todavía** (y por eso el punto 7 de la devolución sigue sin cumplirse): el recorrido completo con un residuo real que accione la compuerta correcta con el torque y el rango esperados, ni las cinco compuertas funcionando a la vez.

## 4.7 Problemas encontrados y soluciones

La Tabla 10 agrega, a los problemas ya resueltos y documentados en el Informe de Avance 2 (la clase `organico` ausente en TrashNet, la menor confianza con la cámara real, el conteo múltiple de un mismo objeto, el *broker* que no aceptaba conexiones externas, la cámara ocupada, la hora incorrecta en los eventos), los encontrados en esta vuelta.

| Problema | Causa | Solución o estado |
|---|---|---|
| El módulo `ansible.builtin.pip` fallaba al aprovisionar una Pi nueva (`ModuleNotFoundError: No module named 'packaging'`) | Faltaba la librería `packaging` en el Python del sistema de la Pi, que ese módulo de Ansible necesita | Se agregó `python3-packaging` a la tarea de instalación de paquetes del sistema (`infra/ansible/tasks/entorno_python.yml`) — corregido para cualquier despliegue futuro, no solo esta demo |
| La cámara dejó de abrirse tras moverla a otro puerto USB | El dispositivo de captura cambió de `/dev/video0` a `/dev/video1`, el sistema operativo reasigna el índice según el puerto físico | `ecosort_pi.py` ya admite `--cam` para elegir el índice; corregido a mano para esta demo. Pendiente: exponerlo en la plantilla `systemd` para no editar el servicio a mano la próxima vez |
| El servo recibe la señal PWM y se mueve, pero con torque y rango insuficientes (no completa el giro de 90°) | En diagnóstico. Se descartó que faltara una tierra común entre el circuito del servo y la Raspberry Pi (se conectó explícitamente y el síntoma no cambió). Hipótesis abierta: la toma de +5 V de la fuente ATX modificada no sostiene la tensión bajo la carga real del servo (toma equivocada, empalme de baja sección, o falta de carga mínima en el riel — ver Tabla 4) | Sin resolver. Próximo paso: medir con multímetro la tensión en el riel con el servo en movimiento (no en reposo), y comparar contra el conector principal de la fuente ATX sin el empalme intervenido |
| Las cinco compuertas todavía no se probaron juntas contra un residuo real | Depende de que se resuelva el problema anterior | Pendiente — es la tarea de mayor prioridad para la próxima entrega (sección 4.8) |

*Tabla 10. Problemas encontrados en esta entrega y su estado.*

## 4.8 Planificación de las partes faltantes

La Tabla 11 presenta las tareas pendientes hasta la entrega final, actualizada respecto del Informe de Avance 2.

| Tarea | Hardware y consumo asociado |
|---|---|
| Confirmar con el multímetro la tensión del riel de +5 V de la fuente ATX bajo la carga real de un servo en movimiento, y resolver el problema de torque/rango insuficiente | Fuente ATX: riel de +5 V ≥ 3 A |
| Validar el accionamiento físico de las 5 compuertas (una vez resuelto lo anterior) con un residuo real cayendo en el contenedor correcto | 4 servos SG90 probados + quinto servo a conseguir |
| Medir la latencia de punta a punta (captura → compuerta) contra el objetivo de 3 segundos fijado en este informe | Raspberry Pi y cámara: 0,90 A estimados |
| Reentrenar el modelo con negativos para `ninguno` y repetir la validación con el *default* de 15+15 épocas (`organico` queda mapeado desde `trash` de forma permanente, no necesita fotos propias — ver ADR 0008) | — |
| Hacer la "sesión del gracioso" (medir falsos positivos con manos, caras y objetos no reconocidos) | — |
| Exponer `--cam` como variable de la plantilla `systemd`, para no editar el servicio a mano tras un cambio de puerto de la cámara | — |
| Implementar el modo *Access Point* de la Raspberry Pi (`192.168.20.0/28`) con contraseña, reemplazando la red compartida actual | — |
| Integrar el sensor de distancia (ToF), el *buzzer* y los LED de estado a las señales de la máquina de detección (ADR 0009) | Sensor ToF, *buzzer*, LED (a relevar) |
| Construir la plataforma física definitiva (cartón corrugado o impresión 3D) | A relevar |

*Tabla 11. Planificación de las tareas pendientes hasta la entrega final.*

# 5. Documentación Relacionada

## 5.1 Fotografías del hardware

*(Insertar fotografías actuales del banco de pruebas de los servos (breadboard, fuente ATX, Raspberry Pi) y, si ya está armada para entonces, de la plataforma física. Reemplaza/complementa la Figura 5 del Informe de Avance 2.)*

## 5.2 Capturas de la interfaz web

Ver Figura 3 (sección 4.4.3).

## 5.3 Video de las pruebas

*(Insertar el enlace al video de esta entrega, mostrando la cadena completa contra hardware real y, si ya está resuelto para la fecha de entrega, el accionamiento de al menos un servo con un residuo real.)*

Video de las pruebas del Informe de Avance 2 (referencia, cadena sin accionamiento físico de servos): https://drive.google.com/file/d/12eBN0zDp_0o9ujvR2kKs-BwtIZuZW06t/view?usp=drive_link

Video de presentación del proyecto, entregado con el Plan de Proyecto: https://www.youtube.com/watch?v=tk-f81f-kwM

## 5.4 Bitácora y repositorio

- Bitácora del proyecto: https://github.com/tpII/2026-g5-ecosort/blob/main/BITACORA.md
- Repositorio de código fuente: https://github.com/tpII/2026-g5-ecosort
- Guía de instalación de la Raspberry Pi: https://github.com/tpII/2026-g5-ecosort/blob/main/docs/guia-instalacion-raspberry.md
- Contrato de eventos MQTT: https://github.com/tpII/2026-g5-ecosort/blob/main/docs/contrato-mqtt.md
- Documentación de despliegue con Ansible: https://github.com/tpII/2026-g5-ecosort/blob/main/infra/ansible/README.md

La cátedra cuenta con acceso de edición a la bitácora y al repositorio.

# 6. Bibliografía

[1] Raspberry Pi Ltd. «Power supplies». *Raspberry Pi documentation*. https://github.com/raspberrypi/documentation/blob/master/documentation/asciidoc/computers/raspberry-pi/power-supplies.adoc (consultado el 11/11/2026).

[2] Waveshare. «SG90 Servo». https://www.waveshare.com/SG90-Servo.htm (consultado el 11/11/2026).

[3] Sandler, M.; Howard, A.; Zhu, M.; Zhmoginov, A.; Chen, L.-C. «MobileNetV2: Inverted Residuals and Linear Bottlenecks». arXiv:1801.04381, 2018. https://arxiv.org/abs/1801.04381 (consultado el 11/11/2026).

[4] Thung, G.; Yang, M. «Classification of Trash for Recyclability Status». Stanford CS229, 2016. Conjunto de datos TrashNet: https://github.com/garythung/trashnet (consultado el 11/11/2026).

[5] Eclipse Foundation. «Eclipse Mosquitto: an open source MQTT broker». https://mosquitto.org/ (consultado el 11/11/2026).

[6] Google. «LiteRT (anteriormente TensorFlow Lite)». https://developers.google.com/edge/litert (consultado el 11/11/2026).

[7] OpenCV. «Open Source Computer Vision Library». https://opencv.org/ (consultado el 11/11/2026).

[8] Jones, B.; Thomas, D. et al. «gpiozero: API – Output Devices (AngularServo)». https://gpiozero.readthedocs.io/en/stable/api_output.html (consultado el 11/11/2026).

[9] Joan N. N. «pigpio library». http://abyz.me.uk/rpi/pigpio/ (consultado el 11/11/2026).

[10] Eclipse Foundation. «Eclipse Paho MQTT Python client». https://github.com/eclipse-paho/paho.mqtt.python (consultado el 11/11/2026).

[11] SQLite Consortium. «SQLite». https://www.sqlite.org/ (consultado el 11/11/2026).

[12] IETF / JSON Schema Organization. «JSON Schema: A Media Type for Describing JSON Documents». https://json-schema.org/specification (consultado el 11/11/2026).

[13] Docker Inc. «Docker Compose overview». https://docs.docker.com/compose/ (consultado el 11/11/2026).

[14] Poettering, L. et al. «systemd.service — Service unit configuration». *systemd documentation*. https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html (consultado el 11/11/2026).

[15] Red Hat / Ansible community. «Ansible Documentation». https://docs.ansible.com/ (consultado el 11/11/2026).

[16] Grupo G5. «EcoSort: repositorio del proyecto». https://github.com/tpII/2026-g5-ecosort (consultado el 11/11/2026).

---

*Nota de formato, a quitar antes de exportar el PDF final (no es parte del informe): este documento sigue el perfil `ecosort-entrega` de prolijito (`docs/entregas/README.md`). Antes de exportar: (1) generar el índice general con números de página reales (Insertar > Índice) y revisar que coincidan con el documento final; (2) agregar un índice de figuras y uno de tablas (hay 4 figuras y 11 tablas en este borrador; los números pueden cambiar según qué imágenes se terminen insertando); (3) verificar que los epígrafes de tabla queden arriba y los de figura abajo, como ya corrigió el equipo respecto de entrega-2.pdf; (4) alineación a la izquierda, nunca justificada; (5) fuente Arial, Times New Roman o Libertinus, cuerpo 12 pt, interlineado 1,5; (6) exportar como PDF y commitear a `docs/entregas/` con el mismo nombre si se corrige un chequeo fallido.*
