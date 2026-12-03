# Validación del modelo

Entregable de noviembre (ver `CLAUDE.md`, "Alcance: qué entra en cada entrega"): la precisión de
clasificación tiene que estar **validada empíricamente**, con metodología documentada — no alcanza
con "funciona bien" a ojo. Este documento es esa validación.

## Metodología

- **Backbone:** MobileNetV2 224px, transfer learning sobre ImageNet (ADR 0001) — mismo backbone que
  ya corre en la Pi.
- **Dataset:** `vision/data/trashnet/` — TrashNet (6 clases: `cardboard`, `glass`, `metal`, `paper`,
  `plastic`, `trash`) más **170 fotos propias** agregadas el 05/11/2026 en dos rondas, sacadas con la
  cámara real del detector (`raspberry/ecosort_pi.py --video`, endpoint `/foto`):
  - *Ronda 1 (100 fotos, un objeto por clase):* Tux de plástico (impresión 3D), mate (metal,
    enlozado rojo — visualmente atípico), botella (plástico), servilleta de papel y cartón
    corrugado. Resultado: mejoró el test set, pero en pruebas en vivo con objetos *nuevos* el
    modelo asociaba color/brillo con la clase en vez del material (p. ej. algo plateado y
    brillante → "metal" sin importar qué fuera) — *shortcut learning* típico de tener un solo
    ejemplo por clase.
  - *Ronda 2 (70 fotos, más objetos distintos por clase, para cortar ese shortcut):* spray Rexona
    (metal, blanco/impreso — nada que ver con el mate), frasco de remedios y taza (plástico, ambos
    con terminación brillante/translúcida a propósito, para enseñar que brillo ≠ metal), cuaderno
    (papel), envoltorios de galletitas (trash) y copa + vaso (vidrio real — no había ningún ejemplo
    de vidrio real hasta esta ronda).
  El objetivo de ambas tandas fue puntual: resolver errores de clasificación observados en vivo
  contra el entorno y la cámara reales del proyecto, no una recolección sistemática todavía — eso
  (fotos de `organico` y negativos para `ninguno`, que siguen sin existir en el dataset) queda
  pendiente.
- **Split:** 70 % entrenamiento / 15 % validación / 15 % test, estratificado, semilla fija (123) —
  igual que todas las corridas anteriores (`vision/train.py`, `--val-size 0.15 --test-size 0.15`).
  El test set es *held-out*: el modelo nunca lo vio durante el entrenamiento.
- **Entrenamiento:** dos fases (`vision/train.py --head-epochs 8 --finetune-epochs 8`): primero el
  head con la base congelada, después *fine-tuning* de las últimas 40 capas. **Nota:** el default
  del proyecto es 15+15 épocas; acá se corrió con 8+8 por una restricción real de tiempo (la entrega
  es el mismo día que se corrigió este hallazgo). Queda como pendiente repetir con el default
  completo cuando no haya presión de entrega, para confirmar si mejora más.
- **Hardware de entrenamiento:** CPU (no GPU disponible en el entorno donde se corrió esta vez);
  ~2700 imágenes, 8+8 épocas, terminó en unos minutos.

## Resultados (test set, 404 imágenes, nunca vistas en entrenamiento — ronda 2, dataset final)

| Clase | Precisión | Recall | F1 | Soporte |
|---|---|---|---|---|
| cardboard | 0.945 | 0.825 | 0.881 | 63 |
| glass | 0.813 | 0.792 | 0.803 | 77 |
| metal | 0.828 | 0.803 | 0.815 | 66 |
| paper | 0.943 | 0.883 | 0.912 | 94 |
| plastic | 0.795 | 0.805 | 0.800 | 82 |
| trash | 0.487 | 0.864 | 0.623 | 22 |
| **accuracy global** | | | **0.827** | 404 |

(Ronda 1, solo con un objeto nuevo por clase, había dado 0.832 — prácticamente igual. La ronda 2 no
subió el número global a propósito: sumó ejemplos deliberadamente "difíciles" — plástico brillante,
metal mate — para cortar el shortcut de color/brillo, no para maximizar el test set. La mejora real
de esta ronda está en la validación cualitativa de abajo, no en este número agregado.)

Matriz de confusión:

![Matriz de confusión](validacion/confusion_matrix.png)

## Comparación contra el baseline

El modelo que estaba en producción antes de esta vuelta (solo TrashNet, sin fotos propias, ver
`docs/adr/0001-modelo-preentrenado-vs-finetune.md` y `docs/adr/0008-contrato-de-eventos.md`) medía
**~79 % de accuracy global**, con `metal` como la clase más floja (precisión 0,675). Con las 170
fotos propias sumadas (dos rondas):

- Accuracy global: 79 % → **82,7 %**.
- Precisión de `metal`: 0,675 → **0,828** — la clase que más mejoró, esperable porque el mate y
  después el Rexona fueron justo los objetos que fallaban en vivo.
- `glass` pasó a tener ejemplos reales por primera vez (antes solo TrashNet): 0,813 de precisión.
- `trash` sigue siendo la clase más floja (precisión 0,487, igual que antes) — el soporte más chico
  de todo el dataset; se le sumaron envoltorios en la ronda 2 pero no alcanzó para moverla mucho.

## Validación cualitativa (inferencia directa, no parte del test set)

Además de la métrica agregada, se corrió el `.tflite` int8 exportado contra una foto de cada objeto
real, incluidos los pensados específicamente para destapar el shortcut de color/brillo de la ronda 1
(taza y frasco "brillantes" clasificados como plástico, Rexona "brillante" clasificado como metal):

| Objeto | Clase esperada | Predicción | Confianza |
|---|---|---|---|
| Tux (impresión 3D) | plastic | plastic | 85,2 % |
| Mate (enlozado rojo) | metal | metal | 99,6 % |
| Spray Rexona (blanco, brillante) | metal | metal | 98,8 % |
| Taza (plástico, terminación brillante/metálica) | plastic | plastic | 97,7 % |
| Frasco de remedios (plástico ámbar, aspecto de vidrio) | plastic | plastic | 91,4 % |
| Copa de vidrio | glass | glass | 89,5 % |
| Vaso de vidrio | glass | glass | 88,7 % |
| Cuaderno | paper | paper | 94,9 % |
| Envoltorio de galletitas | trash | trash | 98,4 % |
| Cartón corrugado | cardboard | cardboard | 99,2 % |

**10/10 correctos**, incluidos los tres casos elegidos a propósito por tener color/brillo engañoso
— evidencia directa de que sumar variedad por clase (no solo más fotos del mismo objeto) corrigió el
shortcut learning que mostraba la ronda 1.

## Limitaciones conocidas (honestas, no se esconden)

- **`ninguno` sigue sin fotos propias (negativos)** — TrashNet no tiene esa clase, y sigue siendo
  la brecha real para la validación completa del sistema.
- **`organico` no tiene fotos propias, y es a propósito, no un pendiente** (decisión confirmada el
  11/11/2026, ver la nota en `docs/adr/0008-contrato-de-eventos.md`): se resuelve mapeando la
  etiqueta `trash` del modelo (ver `schema/clases.json`) de forma **permanente**, no como parche
  transitorio hasta conseguir fotos propias. `trash` es la clase más floja de todo el dataset
  (precisión 0,487), así que la pureza del contenedor de orgánico sigue siendo la más floja del
  sistema por diseño, no por falta de datos — igual que un evento `incierto` (ADR 0002), que cae en
  el mismo contenedor.
- Las 170 fotos nuevas se sacaron en una sola sesión, con la misma luz/fondo — no capturan la
  variedad (luz, ángulo, distancia) que vería el sistema en uso real, aunque la ronda 2 sí sumó
  variedad de *objetos* dentro de cada clase. Mitiga el síntoma puntual de hoy, no reemplaza una
  recolección sistemática (50-100 fotos por clase, varios objetos, ángulos y condiciones).
- Entrenado con menos épocas que el estándar del proyecto (8+8 en vez de 15+15) por la restricción
  de tiempo de esta entrega — pendiente confirmar si el default completo mejora más.
- La "sesión del gracioso" (intentar engañar al sistema con manos, caras, objetos raros, medir
  falsos) sigue sin hacerse.

## Trazabilidad

- Corrida: `vision/runs/mobilenetv2/` (no versionado en git, `vision/runs/` está en `.gitignore`;
  `history.json`, `classification_report.txt` y `confusion_matrix.csv` quedan ahí para quien lo corra
  de nuevo).
- Modelo desplegado: `raspberry/modelo/ecosort_int8.tflite` (actualizado 05/11/2026, ver
  `BITACORA.md`).
- Fotos propias agregadas: `vision/data/trashnet/{cardboard,glass,metal,paper,plastic,trash}/demo_*.jpg`.
