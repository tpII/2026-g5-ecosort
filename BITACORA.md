
# Bitácora de Proyecto - ECOSORT - G5

## [2026-09-1] - Semana 1

* Configuración del repositorio en GitHub y validación de permisos del equipo.

### Verificación de Accesos y Entorno
* [x] **Francisco Estrada:** Acceso verificado y commit inicial de prueba realizado.
* [x] **Micaela Taini:** Acceso verificado y commit inicial de prueba realizado.
* [x] **David Alvarez:** Acceso verificado y commit inicial de prueba realizado.
## [2026-09-6)] - Fin Semana 1
### Modelo físico (PRODUCTO)

- Definido y cerrado con el docente: **plataforma fija de 4 compuertas (una por clase)**, las 4 arrancan cerradas. Reemplaza las iteraciones anteriores (torreta rotativa de un solo servo, rampa con aletas distribuidas, rampa única con estación de 3 aletas).
- Confirmado con la cátedra: se pueden usar **4 servos SG90**, no 3 — esto fue lo que permitió pasar de "3 compuertas + 1 default abierta" a las 4 cerradas.
- Diagrama del gabinete armado (vista isométrica, con cámara, tolva, plataforma de 4 compuertas y Pi interior) — ver `docs/modelo`.

### Arquitectura de software

- Pipeline de datos definido de punta a punta: Raspberry Pi 3 (modo Access Point) → captura + inferencia TFLite + control GPIO (4 servos) → publica evento por MQTT → Mosquitto (broker local, en la Pi) → adaptador Python (`paho-mqtt`, en un host externo) → SQLite (`eventos.db`) → Grafana.
- Sumada una segunda parte del sistema **observabilidad del dispositivo**, en paralelo al dato de negocio: `node_exporter` en la Pi + Prometheus en el host externo, como segundo datasource de Grafana. Reglas de alerting definidas: staleness de la tabla `eventos`, `up == 0` (target down), temperatura sostenida alta (~80°C, umbral de throttling de la Pi 3), CPU sostenida alta. (NOTA: Esta parte solo se empezará a trabajar cercano a la entrega final, cuando el modelo CORE esté completamente operativo)
- Decisión de transporte: MQTT + Mosquitto, pasaje de mensajes entre hosts de manera ligera, requiere un adapter de parte del destinatario que se Suscriba a la cola del broker. 
- Decisión de visualización: Evaluando la creación de un dashboard en FLASK, acabamos encontrando la herramienta de Monitoreo/Observabilidad Grafana, la cual cumple con todo lo que necesitariamos para poder realizar en la demo, sin la necesidad de tener que crear un sistema Front End desde 0, enfocandonos asi en la funcionalidad del dashboard en vez del diseño.
- 4 ADRs redactadas y versionadas en `docs/adr/`: modelo preentrenado vs. fine-tuning, mecanismo físico, contrato MQTT+SQLite, Grafana/Prometheus vs. desarrollo propio.
- Diagrama de arquitectura de software armado dibujado a mano en drawio, agregando direccionamiento IP real de la red que arma la Pi en modo AP (`192.168.20.0/28`, Pi en `.1`, host cliente/servidor en `.2`) — validado el subnetting (14 hosts usables en un `/28`).

### Pendiente para Semana 2

- ~~Definir circuito de Alimentación para los componentes de Hardware.~~
- ~~Hacer pruebas de los modelos a utilizar de manera local dentro del repositorio.~~
- ~~Definir en el `docs/plan-de-proyecto.pdf` los modelos de mvp con los que vamos a trabajar en las distintas instancias del proyecto.~~

## [2026-09-13] - Semana 2

### Avances del proyecto

- Se avanzó en la elaboración del informe del proyecto, trabajando sobre la definición y documentación de los **requerimientos**, los **objetivos principales** y el alcance del sistema.
- Se trabajó en la definición del **circuito de alimentación** para los distintos componentes de hardware, considerando las necesidades de alimentación de la Raspberry Pi, los servos y los demás componentes involucrados.
- Se realizaron pruebas con **distintos modelos y herramientas de detección y clasificación de residuos**, evaluando su comportamiento en diferentes escenarios.
- Se probaron los modelos utilizando imágenes con **distintos tipos de fondos, iluminación y disposición de los residuos**, con el objetivo de analizar su capacidad de detección en condiciones similares a las que tendrá el sistema real.
- A partir de estas pruebas se comenzó a comparar el desempeño de las distintas alternativas para definir qué solución resulta más adecuada para integrar posteriormente en la Raspberry Pi y en el pipeline de detección del proyecto.
- Se realizó la entrega del Plan de Proyecto, junto con la creación de un power point y un video presentación del Proyecto. 
- se actualizó la arquitectura a un documento .mmd a recomendación del docente.

### Pendiente para Semana 3

- ~~Continuar con las pruebas y selección del modelo de detección de residuos.~~
- ~~Integrar el modelo seleccionado al entorno de ejecución de la Raspberry Pi.~~
- ~~Avanzar con la implementación del circuito de alimentación y las pruebas de los componentes de hardware.~~
- ~~Continuar con la documentación del informe y actualizar los modelos de MVP definidos para las distintas instancias del proyecto.~~

## [2026-09-23] - Semana 3 y 4

### Avances del proyecto

- **Modelo entrenado y desplegado en la Raspberry Pi real**: transfer learning sobre **MobileNetV2** (ADR 0001), entrenado en Google Colab sobre el dataset TrashNet (6 clases). Exportado a TFLite int8, medido en la Pi 3: **31ms de latencia** (vs. 81ms en fp32, sin pérdida de precisión por la cuantización) y **~79% de accuracy** en el test set — todavía sin la clase orgánico, que TrashNet no tiene.
- **Runtime completo de la Raspberry Pi armado y documentado** (rama `Mica`, mergeada a `main` como PR #1): captura por cámara USB, inferencia TFLite, conteo de residuos por diferencia de fondo (un evento por objeto, se recalibra solo), publicación MQTT (Mosquitto, con reconexión y estado online/offline), y un dashboard propio (SQLite + panel web con conteo en vivo, descarga CSV y reinicio). Todo documentado en una guía de instalación paso a paso (`docs/guia-instalacion-raspberry.md`), con los problemas reales de la puesta en marcha y sus soluciones.
- **Reordenamos y unificamos el código de entrenamiento** en una sola carpeta (`vision/`), que antes estaba repartido en dos pipelines distintos sin conexión entre sí (uno en Colab con MobileNetV2, otro local con MobileNetV3Small). Quedó **MobileNetV2 224px como backbone por defecto** — el mismo que ya corre en la Pi — y MobileNetV3Small como alternativa, para compararlos en igualdad de condiciones (mismo split, mismas épocas) antes de decidir cuál va a producción definitiva.
  - Se eliminó el prototipo viejo (`software_detección/TrashNate/main.py`), una CNN entrenada desde cero que contradecía la ADR 0001.
  - El notebook de Colab se simplificó a un envoltorio delgado que llama al código versionado en `vision/`, en vez de reimplementar el entrenamiento adentro.
  - Se mantuvo y ordenó la infraestructura reproducible que ya existía (Docker, CI con smoke test, matriz de confusión) para que corra igual con cualquier backbone.
- **Repartimos las áreas del equipo** para lo que sigue: Micaela queda a cargo del modelo (datos propios, mapeo de clases, entrenamiento), Francisco de backend y comunicación (MQTT, adaptador, schema, CI, dashboard backend), y David de firmware (servos/GPIO, todavía bloqueado por hardware que llega en unas semanas) y el frontend del dashboard.
- **Separamos `raspberry/` de `host/`**: lo que se había mergeado como integración de prueba corría todo en la Pi por `localhost` (ni MQTT cruzaba red de verdad). Ahora `raspberry/` tiene solo lo que corre en la Pi (captura, inferencia, publicación MQTT), y `host/adapter/` (MQTT→SQLite, único INSERT, ADR 0003) + `host/dashboard/` (backend + frontend, procesos separados entre sí) corren en el host cliente/servidor — la topología real que ya mostraba el diagrama de arquitectura. De paso, el schema SQLite dejó de estar duplicado inline (había divergido de `schema/eventos.sql`, le faltaba un índice). Documentada la decisión de systemd sin Docker en la Pi (ADR 0006) y, del lado del host, la contraria: Docker Compose (ADR 0007), ya implementado en `host/docker-compose.yml` (con un override para trabajar sin la Pi) y probado de punta a punta con un broker real — de esa prueba salió y se corrigió un bug: el adapter moría si el broker no estaba al arrancar. La prueba quedó como script reproducible (`host/tests/e2e_smoke.sh`, verificado que falla si se reintroduce ese bug) y como job de CI que corre solo cuando cambia `host/`.
- **Contrato de eventos v1** (`docs/contrato-mqtt.md`, ADR 0008). La revisión mostró que el contrato era implícito y no se cumplía: el runtime real publicaba las etiquetas crudas de TrashNet con `compuerta` en `null` aunque el schema decía otra cosa, el mapeo a producto estaba duplicado y discrepaba entre archivos (`trash`, `metal`), y el adapter guardaba cualquier cosa (una clase `banana`, una confianza `"abc"`, una compuerta 99). Se decidió: **5 clases y 5 compuertas** (el metal se suma como clase propia por ser muy reciclable y ya estar en el modelo; la quinta compuerta la pone el equipo en noviembre y **en octubre las cinco salidas se simulan con LEDs**), el vocabulario de producto se resuelve en la Pi (`clase` + `clase_modelo` + `compuerta` + `accionado`), y todo queda en fuentes únicas versionadas (`schema/clases.json`, `schema/evento.schema.json`, `schema_version: 1`). El adapter ahora valida y guarda los mensajes inválidos en `eventos_rechazados` con el motivo, y 18 tests de contrato (sin red ni Docker) corren en CI. Probado de punta a punta con el publicador real de la Pi contra el adapter en contenedor: las 5 clases llegan, 0 rechazados. Queda **pendiente el review de los 3** (regla para `schema/`).
- **Detección robusta** (ADR 0009). La preocupación: que una mano, una cara o un animal terminen contados como residuo. Medimos: el modelo es de clases cerradas (con 9 entradas sintéticas que no eran residuos, 6 superaron el umbral de confianza; la piel dio `cardboard` 0,62), la confianza no refleja el enfoque, y un umbral absoluto de nitidez es frágil (con 2 niveles de ruido de sensor deja pasar el 100 % de lo desenfocado). Se armó `raspberry/deteccion.py`, una máquina de estados pura y con 19 tests (verificados con mutaciones: rompiendo la lógica a propósito fallan los que corresponden): presencia, luego **quietud ~1 s**, luego tamaño plausible, y recién ahí se clasifican los 5 cuadros más nítidos decidiendo por el promedio de probabilidades. 
- Se agregó la clase **`ninguno`** (descartes en `schema/clases.json`): lo que no es un residuo nunca se publica, así que no ensucia los eventos ni la base; y la decisión distingue aceptado, incierto y descartado. Integrada en `ecosort_pi.py` y probada con el `Detector` real contra una cámara falsa: 4 eventos falsos sobre 6 antes, 0 ahora, y 15 inferencias en vez de 285. Sin la clase `ninguno` un objeto quieto, de tamaño plausible y clasificado con confianza alta todavía pasa, por eso hay que juntar los negativos. 
- **Los umbrales están sin calibrar con la cámara real.** Las señales de la máquina (presente, aceptado, descartado, retirado, no retirado) quedan como interfaz para que el firmware las convierta en luces y sonidos expresivos (idea del equipo: "objeto no reconocido", "cayó", "se trabó"); y se recomienda un sensor de distancia como disparador.

### Pendiente para esta Semana 5
- Juntar fotos propias (50–100 por clase, incluyendo orgánico y latas/aluminio para metal) y los negativos para `ninguno` (manos, caras, animales, plataforma vacía; más datasets públicos de personas y animales), y reentrenar — es la mejora de precisión más importante que queda pendiente.
- ~~Calibrar los umbrales de la detección con la cámara real~~ y hacer la sesión de "errores" (algun gracioso intentando activar el servo), midiendo eventos falsos por sesión y por hora con fondo vacío.
- Firmware: 5 salidas por GPIO configurables (LEDs en octubre, servos en noviembre), ~~publicando `accionado: true` al activarlas~~, y luces y sonidos expresivos a partir de las señales de la detección; sumar a la lista de materiales el sensor de distancia (ToF), un buzzer o parlante pequeño y LEDs de estado.
- Quinta compuerta (metal): reservar el hueco en la maqueta, comprar el quinto SG90 con el resto del pedido y avisar a la cátedra (el Plan entregado dice 4 compuertas).
- Comparar MobileNetV2 contra MobileNetV3Small en igualdad de condiciones y decidir con datos (accuracy, tamaño, latencia real en la Pi) cuál queda como backbone definitivo.
- Armar las unit files de `systemd` para `ecosort_pi.py` en la Pi (ADR 0006), y sumar Prometheus como servicio del compose de `host/` cuando exista `node_exporter`.
- Definir cómo se expresa la baja confianza en el contrato (la ADR 0002 dice que abre la compuerta de orgánico; hoy no genera evento).

## [2026-09-28] - Semana 5

### Avances del proyecto (resumen)

- **CI de formato de entregas** (PR #6): job `entrega`, chequea los PDF de `docs/entregas/` al promoverlos de `main` a una rama `entrega_N`. *(Reemplazado en la Semana 6 por `prolijito`, ver abajo.)*
- **`incierto` en el contrato** (ADR 0002 + 0009): un objeto de baja confianza o cuadros inconsistentes ahora publica evento, forzado a `clase: "organico"` con `motivo` para distinguirlo de uno genuino.
- **API de estadísticas** (`/api/estadisticas/*`): cantidad y confianza por clase, pureza de orgánico, latencia, series por día/hora. Bug encontrado y resuelto: `ts_recepcion` se agregaba en UTC, no en huso de Argentina.
- **Ansible para la Pi** (`infra/ansible/`): Mosquitto, cámara, entorno Python, código y un servicio `systemd` con reinicio automático en vez del `nohup` manual. Sin correr todavía contra una Pi real.
- **ADR 0001 corregida**: describía una herramienta drag-and-drop que nunca se usó; ahora documenta lo que se hizo de verdad (código propio en `vision/`).
- **Configuración por `.env`/`EnvironmentFile`**, no hardcodeada: `host/.env.example` y el `EnvironmentFile` del servicio de la Pi. Bug encontrado: el `.service` seteaba `ECOSORT_BROKER` pero el script nunca la leía.

### Pendientes
- ~~Medir la pureza real del contenedor de orgánico una vez que haya volumen de eventos.~~
- ~~Correr el playbook de Ansible contra una Pi real.~~
- ~~Arrancar el frontend del dashboard (ya tiene de dónde traer los gráficos).~~

## [2026-10-11] - Semana 6

### Avances del proyecto

- **Informe de Avance 2 entregado** (11/10, `docs/entregas/entrega-2.pdf`): módulo de la Raspberry Pi — modelo, detección, MQTT, panel de prueba, circuito de alimentación.
- **CI de formato migrado a [`prolijito`](https://github.com/festradax07/prolijito)**: herramienta propia del equipo (evolucionada del chequeador que habíamos armado contra la skill de la cátedra), ahora un proyecto aparte con perfiles YAML, más reglas (22) y mejores reportes. El job `entrega` pasó a usarla.

### Pendientes
- Se creó `docs/entregas/Plan de Proyecto-G5.pdf` → se sacó (reemplazado por `entrega-2.pdf`), pero sigue faltando confirmar el ruleset de `entrega_*` en GitHub.

## [2026-10-12 al 2026-10-22] - Semana 7 y 8

Sin cambios en el repositorio: dos semanas de pruebas con el hardware real, no de código.

- Se armó el circuito de alimentación (dos fuentes separadas, GND común) y se probaron los cuatro servos SG90 conectados a la Raspberry Pi.
- **Problemas con la fuente de alimentación**: Tuvimos problemas para utilizar la fuente de alimentacion ATX modificada proporcionada por la catedra.
  Pendiente de registrar acá el detalle de la causa y la solución una vez confirmada (ver sección de alimentación del Informe de Avance 2 para el dimensionamiento previsto).

## [2026-10-23] - Semana 9

### Avances del proyecto
- README y BITACORA puestos al día: pendientes resueltos sacados de la lista, semanas 6 a 9 agregadas.

- Se logro solucionar el problema con la fuente ATX. Resulta que el cable de alimentacion se encontraba fallado, prendia solo por instantes y se apagaba. El profesor Fernando me dio uno nuevo y funciono correctamente (David).

- Se probo los servos conectados a la Raspberry Pi nuevamente, esta vez a travez de la fuente ATX (David). 

- Se realizaron test de manera local con los servos, de pruebas, esto no fue subido al github (David).

- Desarrollo y pruebas de hardware: Se avanzó en el código de control de los servomotores y se validó con éxito su integración con la cámara: al detectar un objeto metálico, se activa el servomotor correspondiente a dicha categoría (David y Micaela).

- Documentación y soporte: Se redactó y subió la documentación para utilizar el proyecto con el nuevo material, incluyendo una guía de posibles soluciones a los problemas detectados durante las pruebas (Micaela).

- Material audiovisual: Se subió material gráfico y videos demostrativos que evidencian el funcionamiento del sistema (Micaela).

- Se incorporó `servos.py` al repositorio (`raspberry/`) — según el Informe de Avance 2. Dicho script se encuentra en la Rama `Mica`. 

### Pendientes
- ~~Medir la pureza real del contenedor de orgánico una vez que haya volumen de eventos.~~
- ~~Correr el playbook de Ansible contra una Pi real.~~
- ~~Arrancar el frontend del dashboard (ya tiene de dónde traer los gráficos).~~
- El resto de lo que ya venía pendiente de la Semana 4 (negativos para `ninguno`, ~~calibración de umbrales~~, firmware, quinta compuerta, comparación de backbones) sigue abierto.

## [2026-10-28] - Semana 10

### Avances del proyecto (resumen)

- Primera corrida de Ansible contra la Pi real: encontró y corrigió un bug de despliegue (Mosquitto
  no reiniciaba solo tras actualizar su configuración).
- Primera validación end-to-end contra hardware real (cámara → modelo → MQTT → SQLite → dashboard),
  con eventos reales llegando bien.
- Confianza del modelo sistemáticamente baja con objetos reales, así que casi todo caía en
  `organico`. Se descartó un bug de código (preprocesamiento revisado y correcto).
- Calibración de los umbrales de detección en casa con la Pi y la cámara: se relajaron tiempos de
  quietud/espera (sentía "lento"), se bajó el umbral de confianza como parche explícito (no
  resuelve el modelo de fondo) y se probó un recorte centrado del cuadro, ajustado tras un primer
  intento demasiado agresivo.
- Pendiente real: reentrenar con datos propios es lo único que arregla la confianza de fondo.
- **Compuertas conectadas a la detección**: `servos.py` (rama `Mica`) se trae a `main` tal cual
  (ya era autocontenido, sin cambios) y `ecosort_pi.py` abre la compuerta que corresponde a cada
  decisión aceptada o incierta, con el mismo contrato que ya resolvía el evento (no el diccionario
  viejo de `Mica`). `accionado: true` solo cuando el servo se mueve de verdad (metal, compuerta 5,
  todavía no tiene servo físico). Falta probar contra el hardware real (protoboard).
- **Gráficos en el dashboard** sobre `/api/estadisticas/*` (hasta ahora sin usar desde el
  frontend): por clase con la pureza real de orgánico (genuino vs. incierto), evolución diaria y
  patrón horario, con auto-refresh. Cierra el pendiente de "arrancar el frontend" abierto desde la
  Semana 5, y de paso da la medición de pureza de orgánico que también venía pendiente desde
  entonces.

## [2026-11-05] - Semana 11 (dataset propio y validación)

### Avances del proyecto

- **170 fotos propias sumadas al dataset** (`vision/data/trashnet/`), en dos rondas, sacadas con la
  cámara real del detector (endpoint `/foto` de `ecosort_pi.py --video`):
  - Ronda 1 (100 fotos, un objeto por clase): mejoró el test set, pero en pruebas en vivo con
    objetos nuevos el modelo mostró *shortcut learning* (asociaba color/brillo con la clase en vez
    del material).
  - Ronda 2 (70 fotos, objetos deliberadamente distintos y "difíciles" por clase, elegidos para
    cortar ese atajo): corrigió el síntoma — **10/10 aciertos** en la validación cualitativa
    dirigida, incluidos los tres casos elegidos a propósito por tener color/brillo engañoso.
- **Primera validación empírica documentada** (`docs/validacion.md`, entregable de noviembre):
  metodología, *split* reproducible (semilla 123), matriz de confusión
  (`docs/validacion/confusion_matrix.png`) y comparación contra el baseline de TrashNet puro.
  Accuracy global: 79 % → **82,7 %**; la mejora más marcada es en `metal` (precisión 0,675 →
  0,828). Entrenado con 8+8 épocas (no el default 15+15) por la restricción de tiempo de esta
  entrega — pendiente repetir con el default completo.
- Modelo actualizado en `raspberry/modelo/ecosort_int8.tflite` y `ecosort_fp32.tflite` con el
  resultado de esta vuelta.
- **Limitaciones que siguen abiertas**: `organico` y `ninguno` todavía sin fotos propias (TrashNet
  no tiene esas clases); la "sesión del gracioso" (medir falsos con manos/caras/objetos raros)
  sigue sin hacerse; las 170 fotos se sacaron en una sola sesión de luz/fondo, no capturan la
  variedad de condiciones del uso real.

## [2026-11-07 al 2026-11-11] - Semana 12 (demo con hardware en la Facultad)

### Avances del proyecto

- **Despliegue completo con Ansible contra una segunda Raspberry Pi** (provista por la cátedra en
  la Facultad, red interna propia, distinta de la Pi del equipo): primera vez que el *playbook* se
  corre contra un dispositivo recién inicializado de punta a punta.
  - **Bug nuevo encontrado y resuelto**: el módulo `ansible.builtin.pip` fallaba
    (`ModuleNotFoundError: No module named 'packaging'`) porque el Python del sistema de la Pi no
    tenía esa librería. Se agregó `python3-packaging` a la tarea de `apt` de
    `infra/ansible/tasks/entorno_python.yml` — afecta a cualquiera que aprovisione una Pi nueva
    desde cero, no solo a esta demo.
  - El resto del *playbook* corrió sin más cambios (Mosquitto, cámara, entorno Python, servicio
    `systemd`).
- **Cámara reconectada tras un cambio de puerto USB**: `/dev/video0` dejó de existir y el
  dispositivo de captura reapareció como `/dev/video1` (confirmado con `v4l2-ctl --list-devices`).
  `ecosort_pi.py` ya admite `--cam` para elegir el índice, pero la plantilla `systemd`
  (`infra/ansible/templates/ecosort_pi.service.j2`) todavía no lo expone como variable: quedó como
  pendiente (hoy hay que editar el servicio a mano tras un cambio de puerto).
- **Dashboard reconectado a la nueva Pi**: `ECOSORT_BROKER` y `ECOSORT_VIDEO` del `docker-compose`
  del host apuntaban todavía a la red anterior; una vez corregidos, el panel volvió a mostrar video
  y eventos reales (`papel`, etc.) de punta a punta contra el hardware de la Facultad.
- **Primer banco de pruebas de un servo con la fuente ATX modificada** (provista por la cátedra,
  intervenida para exponer tomas de +5 V y +3,3 V), armado en una *breadboard* de medio tamaño: el
  servo recibe la señal PWM (`servos.py --abrir N` corre y mueve el eje) pero con **torque y rango
  insuficientes** (no completa el giro de 90°). Diagnóstico en curso:
  - Se descartó que faltara una tierra (*GND*) común entre el circuito del servo y la Raspberry Pi:
    se conectó explícitamente (cualquiera de los pines GND del header, todos son el mismo nodo) y
    el síntoma no cambió — descarta esa hipótesis como causa única.
  - Hipótesis que sigue abierta, a confirmar con multímetro: la toma de +5 V de la fuente ATX
    modificada no entrega la tensión esperada bajo carga (toma equivocada, empalme de baja
    sección, o la fuente ATX necesitando una carga mínima en el riel para regular bien — señalado
    también en la devolución del Informe de Avance 2).
  - **Las 5 compuertas con servo real siguen sin validarse de punta a punta** contra un residuo real
    cayendo en el contenedor correcto; es la tarea más urgente para la próxima entrega (ver 4.8 del
    Informe de Avance 3).

### Pendientes
- Confirmar con el multímetro si la toma de +5 V de la ATX sostiene la tensión bajo la carga real
  del servo; si no, usar el conector principal de 20/24 pines de la fuente en vez del empalme
  intervenido.
- Repetir la prueba de un servo hasta confirmar el giro completo, y recién ahí cablear los 4
  restantes y correr `ecosort_pi.py --servos` con un residuo real.
- Exponer `--cam` como variable de la plantilla `systemd` para no editar el servicio a mano tras un
  cambio de puerto USB.
- Completar el Informe de Avance 3 con el estado real de todas las áreas (no solo Raspberry Pi) y
  las correcciones pedidas en la devolución del Informe de Avance 2.

## [2026-12-05 al 2026-12-06] - Semana 13 (fallback con LED + investigación de modo AP para la entrega final)

### Avances del proyecto

- **El problema de torque/rango insuficiente de los servos sigue sin resolverse** (ver Semana 12) y
  la entrega final era el 06/12, con un video end-to-end como requisito. Para no depender de
  diagnosticar la fuente ATX a tiempo, se agrega `raspberry/leds.py`: reemplaza cada servo por un
  LED en el mismo pin GPIO (misma idea que ya preveía la ADR 0008 para octubre). Misma interfaz que
  `servos.Compuertas` (`.pines`, `.abrir(n)`, `.cerrar()`), así `ecosort_pi.py` no cambia su lógica
  de detección ni el contrato de eventos — solo se agrega el flag `--leds` (mutuamente excluyente
  con `--servos`).
- A diferencia del servo, el LED se alimenta directo del pin GPIO (3,3 V con una resistencia en
  serie de 220–330 Ω), sin la fuente externa ni pigpio — baja el riesgo de depender del hardware que
  todavía falla para poder grabar el video de la entrega.
- **Probado contra hardware real y funcionando de punta a punta**: armado en protoboard (sin fuente
  ATX), `leds.py --test` prendió los 4 LED en orden, y `ecosort_pi.py --modelo ... --leds --video`
  clasificó un residuo real con la cámara y prendió el LED de la compuerta correspondiente. Un LED
  del lote vino defectuoso (brillo débil); se detectó por descarte (probando con otro LED en la
  misma columna) y se reemplazó — no era un problema de cableado ni de software.
  - Los 4 GPIO usados terminaron siendo **18, 23, 24 y 25** (no los 17/27/22/23 de `servos.py`),
    porque se armaron con lo que ya estaba cableado en la protoboard en el momento — `PINES` en
    `leds.py` se actualizó para reflejar esto.
- **`ecosort_actuador` agregado a `infra/ansible/group_vars/all.yml`** (valor `"leds"`) y a la
  plantilla `templates/ecosort_pi.service.j2`: el `ExecStart` del servicio ahora agrega
  `--{{ ecosort_actuador }}` automáticamente (vacío = sin bandera), con sus tests nuevos en
  `tests/test_ecosort_pi_service_template.py`. Desplegado con
  `ansible-playbook pi.yml --tags servicio -k -K` y confirmado: el servicio arrancó solo, con
  `--leds --video`, después de un reinicio real de la Pi (ver más abajo) — valida de paso que el
  `systemd` con reinicio automático (ADR 0006) funciona contra una caída real, no solo teórica.
- **Investigación de modo Access Point real** (`192.168.20.1`, pendiente desde el walking skeleton
  de octubre): documentada en detalle en `docs/guia-instalacion-raspberry.md`, sección 11. Resumen:
  - El hotspot integrado de NetworkManager (`nmcli ... 802-11-wireless.mode ap ... ipv4.method
    shared`) falló siempre con `Hotspot network creation took too long` — causa: el dominio
    regulatorio del chip WiFi (`phy#0`) queda "self-managed" en `99: DFS-UNSET`, sin tomar el
    dominio global (`AR`) ni lo que fija `raspi-config nonint do_wifi_country AR`.
  - Se probó un modo concurrente (`wlan0` conectada a la red de siempre + una interfaz virtual
    `uap0` como Access Point) para no perder nunca el acceso remoto — **el firmware del chip
    (Broadcom, driver `brcmfmac`) no lo soporta**: se colgó por completo (sin red en ninguna de las
    dos interfaces), y la única recuperación fue desenchufar y reenchufar la Pi. Pasó dos veces.
    **No reintentar el modo concurrente en esta placa.**
  - Lo que sí funcionó, probado de punta a punta desde una notebook real: `hostapd` directo sobre
    `wlan0` (sin concurrencia, seteando `country_code` en su propia config) + `dnsmasq` manual para
    el DHCP (`192.168.20.2`–`.14`). La notebook se conectó a la red "EcoSort", consiguió IP por
    DHCP y entró por SSH a `192.168.20.1`. **Queda pendiente dejarlo persistente** (unidades
    `systemd` + integrarlo a Ansible) — no se hizo en el momento por el riesgo de dejar la Pi sin
    red a horas de la entrega; hoy es un procedimiento manual, documentado paso a paso.
- **Persistencia del modo Access Point: escrita en Ansible, falta validar contra la Pi real.**
  Se agregó `infra/ansible/tasks/modo_ap.yml` con tres unidades `systemd` propias
  (`ecosort-ap-netif`, `ecosort-ap-hostapd`, `ecosort-ap-dnsmasq`) que reproducen la receta manual
  de arriba y la dejan persistente entre reinicios, más
  `/etc/NetworkManager/conf.d/ecosort-ap.conf` para que NetworkManager deje de administrar `wlan0`
  en forma permanente (no solo por la sesión, como hacía el `nmcli device set managed no` manual).
  Queda detrás de `ecosort_ap_enabled: false` a propósito (default apagado) — se activa con
  `-e ecosort_ap_enabled=true -e ecosort_ap_passphrase=...` — porque le corta el acceso SSH a
  cualquier sesión que llegue por WiFi apenas corre. Tiene tests de sus plantillas
  (`infra/ansible/tests/test_modo_ap_templates.py`, 10 tests) y pasa
  `ansible-playbook pi.yml --syntax-check`, pero **todavía no se corrió contra la Pi real** — eso
  queda como el pendiente concreto, no "falta implementarlo".
- **Informe Final completado** (Google Doc, entrega del 06/12): reescrito con el estado real de
  cada sección (LED como actuador entregado, AP validado manualmente, persistencia en curso tal
  como se describe arriba), tabla de cumplimiento de requerimientos, y una sección nueva (4.5) con
  la matriz de confusión del modelo (82,7% de exactitud, `docs/validacion/confusion_matrix.png`).
  De paso se encontraron desactualizados `docs/diagramas/arquitectura.mmd` y
  `docs/arquitectura-mmd.png` (mostraban servos en vez de LED, y Prometheus/Grafana como si
  estuvieran activos) y se corrigieron para reflejar la arquitectura real de esta entrega.

### Pendientes
- Modo Access Point: diseño cerrado y escrito en Ansible (`tasks/modo_ap.yml`); falta correrlo
  contra la Pi real y confirmar que sobrevive un reinicio.
- El diagnóstico de los servos (fuente ATX, tensión bajo carga) sigue abierto igual — `--leds` es un
  atajo para la entrega, no un reemplazo del punto 7 de la devolución del Informe de Avance 2.

## [2026-12-12] - Semana 14 (primera corrida real del modo AP contra la Pi)

### Avances del proyecto
- **Primera corrida real de `ansible-playbook pi.yml --tags modo_ap -e ecosort_ap_enabled=true`
  contra la Pi física** (hogar, red `192.168.0.0/24`, Pi en `.167`). Se recuperó la passphrase de
  WPA2 usada en la prueba manual de la Semana 13 leyendo `/etc/hostapd/hostapd.conf` en la Pi
  (seguía ahí, los reinicios no borran archivos) y se guardó en
  `infra/ansible/group_vars/all/vault.yml` (gitignored, nunca commiteado).
- **Bug encontrado al correrlo:** al crear `group_vars/all/vault.yml`, Ansible dejó de cargar por
  completo `group_vars/all.yml` — no es un merge parcial, ignora el archivo entero en favor de la
  carpeta con el mismo nombre (`ansible-inventory --list` lo confirmó: solo aparecía
  `ecosort_ap_passphrase`, ninguna otra variable del archivo). Eso hizo fallar la tarea "Configurar
  hostapd" con `ecosort_ap_ssid` indefinida. Arreglado moviendo el contenido de `all.yml` adentro
  de la misma carpeta, como `group_vars/all/vars.yml` — así conviven como dos archivos de una misma
  carpeta en vez de competir por el mismo nombre, y Ansible vuelve a cargar todo junto (confirmado
  de nuevo con `ansible-inventory --list`).
- **Repetida la corrida con el bug ya resuelto: las 3 unidades (`ecosort-ap-netif`,
  `ecosort-ap-hostapd`, `ecosort-ap-dnsmasq`) quedaron `active`/`enabled`**, pero el AP no se veía
  desde ningún dispositivo. Causa: esta Pi no soporta AP+STA concurrente en la misma radio
  (ya documentado en `tasks/modo_ap.yml`) y NetworkManager había tomado `wlan0` en modo estación
  *antes* de que el playbook le escribiera `/etc/NetworkManager/conf.d/ecosort-ap.conf` — hostapd
  reportaba `AP-ENABLED` en el log, pero la radio seguía ocupada del lado de NetworkManager, así
  que nunca transmitió en serio. Un `systemctl restart NetworkManager` en caliente liberó `wlan0`
  de la red vieja (dejó de responder en `.167`) pero tampoco alcanzó para que hostapd levantara el
  AP de forma estable.
- **Confirmado con un reinicio completo de la Pi: ahí sí funcionó.** En el boot, NetworkManager lee
  el `conf.d` antes de intentar conectar nada, así que nunca compite con hostapd por la radio. La
  red **"EcoSort" apareció**, la notebook se conectó con la passphrase, y **el acceso por SSH a
  `192.168.20.1` funcionó correctamente**. Con esto, el modo AP queda validado de punta a punta
  contra la Pi real, incluyendo que sobrevive un reinicio — ya no es solo diseño en Ansible.
- Al probarlo, con la notebook conectada a la red del AP, el dashboard (`host/`, corre en la
  notebook/host externo, no en la Pi) no mostraba nada en `localhost:8080`. Revisando el código
  (no hubo que cambiar nada): `host/docker-compose.yml` y `host/.env.example` **ya apuntan a
  `192.168.20.1` por defecto desde que se escribieron** (así estaba pensado desde el principio, ver
  comentario en `.env.example`), y no hay ningún `.env` local pisando esa dirección. La pantalla
  vacía fue por otra razón: sin cámara conectada, `ecosort_pi.py` hace `SystemExit` al no poder
  abrir `/dev/video0` y el servicio queda reiniciándose en loop (`Restart=on-failure`) sin publicar
  nunca el heartbeat `/vivo` — eso es lo que el dashboard muestra como "desconectado", no un
  problema de red ni de configuración.

### Pendientes
- Modo Access Point: **validado contra la Pi real, sobrevive un reinicio** (ver arriba). El
  adapter/dashboard no necesitan reconfigurarse: ya apuntan a `192.168.20.1` por diseño. Lo único
  que falta es la prueba end-to-end con la cámara conectada (todavía no se vio el dashboard
  mostrando datos reales estando en modo AP).

## [2026-12-17] - Semana 15 (día de la presentación final: `ninguno`, reclasificación del dataset y reentrenamiento)

### Avances del proyecto
- **Probando el sistema en vivo la madrugada de la presentación, una mano frente a cámara se
  clasificó como `plastico` con confianza alta** — el escenario que la ADR 0009 ya preveía desde
  septiembre (la clase `ninguno` nunca había tenido ni una foto propia). Se sacaron 8 fotos
  propias (mano en varios ángulos/poses, celular de frente y de atrás) y se cargaron en
  `vision/data/trashnet/ninguno/` (carpeta nueva).
- **Se detectó y corrigió ruido de etiquetado real en el dataset público TrashNet**: su clase
  `trash` mezclaba materiales (bastante de lo que contenía era en los hechos papel/servilleta
  arrugada, no basura mixta). Se revisaron a mano las 137 imágenes originales de `trash/` (sin
  tocar las 10 `demo_envoltorio_*.jpg` propias de la ronda 2) y se reclasificaron **35 a `paper/`**
  vía `git mv` (historial preservado); 5 quedaron marcadas como ambiguas (envoltorios
  papel+aluminio, material compuesto) sin mover, a criterio de quien las revise después.
- **Reentrenado con `--head-epochs 15 --finetune-epochs 15`** (el default del proyecto, no el 8+8
  de apuro de la vuelta anterior) sobre el dataset actualizado. Resultado (test set, 406 imágenes):
  **accuracy global 82,7% -> 87,2%**. Mejoras notables: `trash` 0,487 -> 0,667 de precisión
  (quedó más "limpia" al sacarle el papel mal etiquetado), `paper` y `plastic` subieron bastante en
  recall. `ninguno` dio 1.0/1.0 sobre una sola muestra de test — señal débil por el tamaño chico de
  la clase, no una garantía real de generalización.
- **Desplegado a la Pi real vía `ansible-playbook pi.yml --tags despliegue`** (los archivos nuevos
  — `ecosort_int8.tflite`, `ecosort_fp32.tflite`, `labels.txt` con las 7 clases en el orden
  correcto — se copiaron primero a `raspberry/modelo/` para que el `rsync` de la tarea los
  sincronizara; el handler reinició `ecosort_pi` solo). Se hizo backup por `scp` de los archivos
  previos antes de subir los nuevos, por las dudas.
- **Presentación final: salió bien.** Durante la demo se probó en vivo, frente al profesor, el
  rechazo de `ninguno` poniendo una mano frente a la cámara: no abrió ninguna compuerta ni generó
  un evento — confirmando que el parche de esta madrugada resolvió el problema encontrado en las
  pruebas previas a la presentación.
- **Sumado `node_exporter` + Prometheus** (CLAUDE.md decisión 6, ADR 0005/0006/0007 — diseñado
  desde septiembre, sin implementar hasta hoy). Ya pasada la presentación, sin presión de entrega:
  `node_exporter` se instala en la Pi vía Ansible (`tasks/node_exporter.yml`, binario estático +
  unidad `systemd` propia, mismo criterio que Mosquitto/`ecosort_pi.py`, nada de Docker en la Pi);
  Prometheus se suma como tercer servicio de `host/docker-compose.yml`, scrapeando
  `192.168.20.1:9100` cada 15s. Sin Grafana (sigue así por ADR 0005) — se accede por la UI propia
  de Prometheus en `:9090`, separada del dashboard de negocio en `:8080`.
  - Versión de `node_exporter` pineada (1.10.2), confirmado que existe el asset `linux-arm64` antes
    de escribir la URL de descarga.
  - 4 tests nuevos para la plantilla del servicio (`tests/test_node_exporter_template.py`), mismo
    patrón que las demás plantillas — 25 tests en total, todos verdes.
  - **Todavía no se corrió contra la Pi real** (ni esta tarea ni el resto del playbook hoy) — queda
    pendiente validar que el binario arranca y Prometheus efectivamente scrapea datos reales.

### Pendientes
- `ninguno` sigue con muy pocas fotos (8) — suficiente para el parche puntual de hoy, lejos de la
  recolección sistemática (~400-600) que señala `vision/README.md`.
- Las 5 imágenes ambiguas de `trash/` (envoltorios papel+aluminio, material compuesto) quedan sin
  decidir — revisar con más tiempo, no es urgente.
- `docs/validacion.md` todavía describe la vuelta de entrenamiento anterior (82,7%, sin
  `ninguno`) — actualizarlo con estos números y la metodología de la reclasificación cuando haya
  tiempo, no se tocó hoy para no demorar el deploy antes de la presentación.
- Servos: sigue sin resolverse (ver Semana 12/13) — la entrega final quedó con LEDs.
- `node_exporter`/Prometheus: falta correrlo contra la Pi real y confirmar que el scrape trae
  datos de verdad (hoy solo está validado `--syntax-check` + tests de la plantilla). Falta también
  la parte más ambiciosa de la ADR 0005 (Prometheus como datasource *dentro* del dashboard propio,
  no un panel aparte).
