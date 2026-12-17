# Guion de presentación — EcoSort

Documento de apoyo para hoy, no un entregable formal. Pensado para tenerlo abierto en el
celular/notebook mientras se habla, no para leerlo palabra por palabra.

## 0. Encuadre rápido (1 frase)

Contenedor de reciclaje inteligente: clasifica residuos (plástico, papel, vidrio, orgánico,
metal) por visión artificial sobre una Raspberry Pi 3 y acciona 5 compuertas físicas para
dirigirlos al contenedor correcto. Equipo de 3: diseño/backend/frontend/comunicación,
embebido/hardware, ML/visión.

## 1. Orden sugerido de la presentación

1. Encuadre del problema + arquitectura general (1 diagrama, 2 min).
2. Visión/ML: dataset, fine-tuning, validación empírica (matriz de confusión).
3. Comunicaciones: contrato MQTT, por qué ese transporte, persistencia en SQLite.
4. Dashboard + API (vos): cómo se arma el panel, estadísticas, en vivo.
5. Hardware/firmware (vos): detección en cascada, compuertas, LEDs vs. servos, modo AP.
6. Demo en vivo.
7. Qué quedó pendiente / qué harían diferente (honesto, cierre fuerte).
8. Preguntas.

## 2. Arquitectura, una frase por capa

- **Edge (Raspberry Pi 3):** cámara -> inferencia TFLite -> decide clase -> acciona la compuerta
  (hoy LED, pensado para servo) -> publica el evento por MQTT. Modo Access Point propio
  (`192.168.20.0/28`, Pi en `.1`), validado contra hardware real esta semana, sobrevive un reinicio.
- **Host externo (misma LAN):** adaptador MQTT->SQLite (único INSERT real) + dashboard propio
  (stdlib de Python + Chart.js, sin framework, sin Grafana).
- **Contrato entre ambos:** MQTT (tópicos `ecosort/<dispositivo_id>/eventos`, `/vivo`, `/estado`)
  + tabla SQLite `eventos` en modo WAL. Cualquiera de las 3 áreas puede desarrollar y testear
  publicando eventos MQTT fake sin depender de que las otras estén listas.

## 3. Qué está hecho (para no subvender el proyecto)

- Pipeline end-to-end real contra hardware (no solo datos fake ni Docker): cámara -> modelo ->
  MQTT -> SQLite -> dashboard, validado en la Facultad y en casa.
- Modelo reentrenado con datos propios (no solo TrashNet): 170 fotos en dos rondas +
  reclasificación de la clase ruidosa `trash` + primeras fotos de `ninguno` — accuracy global
  79% -> 82,7% -> 87,2% en la vuelta de hoy.
- Detección en cascada (quietud + tamaño + modelo) con rechazo explícito vía clase `ninguno`
  para objetos que no son residuo (ADR 0009).
- 5 compuertas con hook real al contrato de eventos (`compuerta_de`/`producto_de`), actuador
  intercambiable (LED hoy, servo cuando se resuelva la alimentación) sin tocar la lógica de
  detección.
- Dashboard con gráficos reales (por clase, evolución diaria, patrón horario), auto-refresh por
  Server-Sent Events, no polling.
- Modo Access Point persistente vía systemd + Ansible, validado de punta a punta contra la Pi
  física esta semana (sobrevive reinicio).
- Despliegue reproducible con Ansible + servicio systemd con reinicio automático.

## 4. Dónde costó (decirlo con confianza, no a la defensiva)

- **La confianza del modelo daba sistemáticamente baja con objetos reales.** No era bug de
  preprocesamiento (se revisó color/resize/escalado/cuantización) — la causa real era no tener
  datos propios. Se corrigió recién reentrenando con fotos del gabinete.
- **Los servos nunca se validaron de punta a punta.** Se mueven pero sin torque/rango
  suficiente; se descartó falta de GND común; la hipótesis abierta es que la fuente ATX
  modificada no sostiene +5V bajo carga real (señalado ya en la devolución del Informe de
  Avance 2). Se reemplazó por LEDs para no arriesgar la entrega a un diagnóstico eléctrico sin
  resolver — misma interfaz de software, cero cambios en la lógica de detección.
- **El modo Access Point se automatizó en Ansible hace semanas pero recién se corrió contra la
  Pi real esta semana** — apareció un bug real de Ansible (`group_vars/<grupo>.yml` y
  `group_vars/<grupo>/` no pueden coexistir, se descarta el archivo entero en silencio) y un
  problema de AP+STA concurrente con NetworkManager que solo se resolvió con un reinicio limpio.
- **La clase `ninguno` estaba diseñada desde septiembre (ADR 0009) pero sin una sola foto hasta
  esta semana** — se detectó en vivo que una mano se clasificaba como "plástico" con confianza
  alta, exactamente el escenario que preveía el ADR.
- **El dataset público (TrashNet) tenía ruido de etiquetado real**: imágenes de la clase
  `trash` que eran papel arrugado en los hechos — se reclasificaron 35 a mano antes de
  reentrenar.

## 5. Qué harían diferente (pregunta esperable — respuesta honesta, no genérica)

- **Arrancar antes la recolección de fotos propias.** Terminó siendo la ruta crítica real del
  proyecto y se dejó para muy tarde — si lo supiéramos desde el día 1, lo hubiéramos priorizado
  sobre otras tareas de infraestructura.
- **Confirmar con multímetro la fuente ATX antes de cablear los 5 servos**, no después de armar
  todo el banco — el riesgo ya estaba señalado en la devolución del Informe de Avance 2 y no se
  bloqueó tiempo para validarlo temprano.
- **Validar el modo AP contra hardware real mucho antes.** Se automatizó en Ansible hace
  semanas pero se probó recién esta semana — si hubiera fallado algo estructural (no un bug
  chico de `group_vars`), no había margen para resolverlo.
- **Cargar la clase `ninguno` desde el principio**, aunque fuera con pocas fotos, en vez de
  dejarla en diseño puro — el costo de sacar 10-15 fotos es mínimo comparado con el riesgo de
  demo que genera no tenerla.
- **Fijar `group_vars/all/` como carpeta desde el inicio del proyecto Ansible**, no como archivo
  suelto — hubiera evitado un bug silencioso de Ansible que costó una corrida entera.

## 6. Preguntas de system design (ADRs) — respuesta corta para cada una

**¿Por qué MQTT y no llamadas HTTP directas entre la Pi y el host?**
Hay una frontera de red real entre dispositivos, no todo corre en una sola máquina. MQTT
desacopla publisher/suscriptor: la Pi publica sin saber si el host está vivo, y si el host se
reinicia, Mosquitto en la Pi no se cae ni pierde el rol de broker — el adaptador se reconecta
solo. HTTP directo acoplaría ambos lados a estar disponibles al mismo tiempo.

**¿Por qué no RabbitMQ?**
Mismo rol de mensajería, pero es un runtime AMQP/Erlang más pesado con capacidad de ruteo que
este caso no necesita (1 publisher, pocos suscriptores). El catálogo de la materia además pedía
MQTT específicamente.

**¿Por qué SQLite y no Postgres/Mongo?**
Un solo escritor real (el adaptador), consultas de lectura simples para el dashboard, un solo
archivo sin servidor que administrar. Corre en modo WAL para lectura/escritura concurrente sin
bloquear el dashboard mientras el adaptador inserta.

**¿Por qué no conectar Grafana directo a MQTT y ahorrarse el SQLite?**
El plugin oficial de MQTT para Grafana solo sirve para visualización en vivo/streaming, no
consultas históricas — no alcanza para mostrar evolución diaria o patrones horarios. Por eso
hace falta la persistencia intermedia.

**¿Por qué dashboard propio y no Grafana directamente?**
Decisión explícita del docente (ADR 0005 reemplaza a la 0004): que el desarrollo del frontend
sea parte de lo que se evalúa del proyecto, no resuelto "gratis" con una herramienta externa de
terceros.

**¿Por qué systemd en la Pi pero Docker en el host?**
En la Pi hace falta acceso directo a hardware (cámara, GPIO) y los recursos son acotados (1 GB
RAM, sin GPU) — Docker agrega una capa de aislamiento que complica eso sin necesidad real. En el
host no hay hardware que exponer, sobran recursos, y el host no es un dispositivo fijo (hoy una
notebook, mañana otra) — ahí Docker Compose sí aporta portabilidad real.

**¿Por qué 5 compuertas fijas y no una torreta rotativa o una rampa con aletas?**
Las alternativas dependían de timing exacto de un objeto en movimiento o de un recorrido por
gravedad predecible — riesgos evitables una vez confirmado que 5 servos eran viables
físicamente. Compuertas fijas, todas cerradas por defecto, son más simples de razonar y de
depurar.

**¿Por qué fine-tuning sobre un modelo preentrenado y no entrenar desde cero?**
Sin GPU de entrenamiento dedicada y con cronograma en dos tramos, transfer learning sobre
MobileNetV2 (ImageNet) da resultados razonables con mucho menos dato y cómputo que entrenar
desde cero — por eso además se pudo reentrenar varias veces en una sesión (minutos en CPU, no
horas).

**¿Qué pasa con la baja confianza / contaminación cruzada?**
Es una decisión de diseño explícita (ADR 0002 + ADR 0009), no un error: baja confianza y la
clase orgánico comparten el mismo contenedor físico. Ese bin va a tener peor pureza que los
otros por construcción — se documentó así desde el principio en vez de esconderlo.

**¿Por qué no hay autenticación/TLS en MQTT?**
Aceptable porque el tráfico nunca sale de la red que arma la propia Pi en modo Access Point —
no hay exposición a internet. Sería inaceptable si el dashboard o el broker se expusieran fuera
de esa LAN cerrada.

**¿Está pensado para más de un dispositivo (N Pis)?**
El schema ya incluye `dispositivo_id` desde el arranque como forward-compatibility barata, pero
soporte multi-dispositivo real está explícitamente fuera de alcance de esta entrega.

## 7. Si preguntan por qué no llegaron con los servos

Ver la respuesta ya preparada: el servo recibe señal y se mueve pero sin torque/rango
suficiente; se descartó falta de GND común; la hipótesis abierta y no confirmada es la fuente
ATX sin sostener tensión bajo carga (ya señalado en la devolución anterior). Se optó por LEDs
como actuador final de esta entrega, con la misma interfaz de software, para no arriesgar el
pipeline completo a un diagnóstico eléctrico sin resolver a tiempo.
