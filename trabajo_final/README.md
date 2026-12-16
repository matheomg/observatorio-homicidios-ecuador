# Predictibilidad del régimen alto de homicidios y puntos calientes en los cantones de Ecuador, 2014-2026

Investigación aplicada con datos reales del registro de homicidios intencionales del Ministerio del Interior. Responde a la pregunta: **¿qué tan bien puede anticiparse qué cantones estarán en régimen alto de homicidios, y la información de los cantones vecinos mejora esa anticipación más allá de la propia historia del cantón y del nivel nacional?** Además describe, con cinco métodos de agrupamiento evaluados, dónde se concentran los hechos.

## Contenido de la carpeta

| Ruta | Qué contiene |
|---|---|
| `trabajo_final.ipynb` | Cuaderno reproducible, sin salidas guardadas. Ejecutarlo de principio a fin regenera todas las cifras, tablas y figuras. |
| `trabajo_final_ejecutado.ipynb` | El mismo cuaderno con las salidas de la última ejecución. |
| `informe/informe_investigacion.docx` | Informe de investigación. |
| `informe/presentacion.pptx` | Presentación final. |
| `datos/` | Extracto de eventos (`eventos_homicidios.csv.gz`), panel cantón-año, red de vecindad, geometría de cantones y la clasificación del lugar hecha con IA generativa, con su prompt. |
| `diccionario_variables.csv` | Definiciones, unidades, categorías y fuente de cada variable. |
| `figuras/`, `salidas/` | Se crean al ejecutar el cuaderno: figuras en PNG, tablas en CSV y `resumen.json` con las cifras que usa el informe. |
| `construccion/` | Scripts que generan el cuaderno (`construir.py` con `parte1.py` a `parte5.py`), el diccionario, el informe y la presentación. No son necesarios para reproducir la investigación: sirven para regenerar los documentos. |
| `observatorio/` | Instrucciones y capturas del observatorio interactivo (el tablero de la investigación). |

## Cómo reproducir

### En Google Colab

1. Subir la carpeta `trabajo final` completa a Google Drive (o subir `trabajo_final.ipynb`, `diccionario_variables.csv` y la carpeta `datos/` a la sesión de Colab, en `/content`).
2. Abrir `trabajo_final.ipynb` en Colab. Si los archivos están en Drive, montar Drive con `from google.colab import drive; drive.mount('/content/drive')` y copiar o cambiar de directorio a la carpeta (`%cd /content/drive/MyDrive/trabajo_final`).
3. Menú *Entorno de ejecución → Reiniciar y ejecutar todo*. El cuaderno no necesita instalar nada: usa `numpy`, `pandas`, `scipy`, `scikit-learn`, `matplotlib` y `psutil`, que Colab trae instalados.
4. Tiempo esperado: entre 10 y 25 minutos en la CPU gratuita de Colab. El tiempo y la memoria de cada operación se imprimen en la sección 8.

### En un equipo local

```bash
python -m venv .venv && source .venv/bin/activate        # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
jupyter nbconvert --to notebook --execute --output trabajo_final_ejecutado.ipynb trabajo_final.ipynb
```

Hay que ejecutar desde la carpeta que contiene `datos/` y `diccionario_variables.csv`.

## Entorno

Versiones con las que se ejecutó (el cuaderno las imprime al inicio): ver `requirements.txt`. La semilla es `2026` y se usa en todos los modelos, remuestreos y particiones aleatorias. Los resultados se reproducen exactamente en la misma versión de las librerías; con otras versiones puede haber diferencias menores en el cuarto decimal.

## Fuentes y procedimiento de extracción

- **Eventos.** Bases de datos abiertas de homicidios intencionales del Ministerio del Interior (2014-2025 y 2026 hasta septiembre). El extracto de `datos/eventos_homicidios.csv.gz` se obtuvo de una base PostgreSQL local construida con esas bases, mediante una consulta de lectura. Se anonimizó: sin fecha exacta ni identificador, y con las coordenadas redondeadas a 0,001° (unos 110 m).
- **Panel.** Homicidios por cantón y año con población (proyecciones cantonales del INEC).
- **Vecindad y geometría.** Límites cantonales del Comité Nacional de Límites Internos (CONALI), 2022; dos cantones son vecinos si comparten frontera.
- Para rehacer la extracción desde las fuentes originales hay que descargar las bases del Ministerio del Interior y los límites del CONALI; el procedimiento de carga, limpieza y construcción está en los scripts de la base de datos del observatorio (`db/`).

## Datos personales

El registro original contiene información sobre personas fallecidas. El extracto de esta carpeta no contiene nombres, identificadores ni fechas exactas, y las ubicaciones están generalizadas. Aun así, no debe combinarse con otras fuentes para identificar a víctimas.

## Dashboard

El tablero interactivo es el **observatorio** (Angular + FastAPI + PostgreSQL), descrito en `observatorio/README.md`. Muestra el mapa de puntos con filtros, la exploración, los puntos calientes con sus métricas, la alerta por cantón con matriz de confusión y los resultados del estudio causal. Depende de una base PostgreSQL local; el cuaderno no.

## Uso de inteligencia artificial generativa

La clasificación del lugar del hecho (sección 7 del cuaderno) se generó con Claude (Anthropic) y se verificó contra una regla independiente y con revisión manual; el prompt, el resultado y los límites están en `datos/ia_prompt_clasificacion_lugar.md`. Claude Code se usó además como asistente para escribir y revisar código; todas las cifras del informe salen de la ejecución del cuaderno.

## Limitaciones principales

- La capacidad predictiva adicional de los modelos complejos sobre una regla de persistencia es pequeña; el informe cuantifica cuánto y con qué incertidumbre.
- Nada en el cuaderno identifica efectos causales; la ablación de la sección 4.4 no distingue contagio de choque común.
- Cinco cantones del panel no tienen eventos georreferenciados, y hay una diferencia entre el panel y el registro de eventos en 2025 para Machala y La Troncal que no se pudo explicar.
- El criterio de clasificación del motivo del homicidio cambió en enero de 2020.
