# Observatorio de homicidios (herramienta interactiva)

Aplicación web que acompaña a la investigación y reemplaza a un tablero tradicional. El cuaderno `trabajo_final.ipynb` **no depende de ella**: reproduce todas las cifras del informe por sí solo.

## Qué muestra

| Sección | Contenido |
|---|---|
| Mapa de puntos | Homicidios georreferenciados con filtros por periodo, provincia, cantón, arma, horario y motivo |
| Exploración | Serie mensual, cantones con más homicidios, patrón por día y hora, edad, arma, motivo y calidad de los datos |
| Puntos calientes | DBSCAN, estimación de densidad (KDE) y Getis-Ord, con silueta, Davies-Bouldin, DBCV, estabilidad y prueba de persistencia; tabla comparativa de cinco métodos |
| Tipologías | Perfiles de cantones con K-means (estructura débil, silueta ≈ 0,3) |
| Modelos | Pronóstico y semáforo, alerta de régimen alto por cantón con matriz de confusión, y un estudio causal de toques de queda (evidencia exploratoria) |
| Datos y API | Documentación de la API y de los datos |

Capturas en `capturas/`.

## Cómo ejecutarla

Requiere PostgreSQL (base `monitoreo_homicidios`), Python 3.10+ y Node.js. El código vive en el repositorio del proyecto (`Monitoreo homicidios`).

1. Crear el archivo `.env` con las credenciales de la base (no se versiona).
2. Cargar y construir la base con los scripts de `db/` (`01_cargar_crudo.py`, `02_construir_analitico.py`, ..., `08_cargar_modelo_final.py`).
3. API: `python -m uvicorn api.main:app --port 8000` (documentación en `http://127.0.0.1:8000/docs`).
4. Front: en `web`, `npx ng serve --port 4200` y abrir `http://localhost:4200`.

## Alcance y límites

- Los datos de la base incluyen fecha exacta y coordenadas precisas; el extracto de `datos/` del cuaderno no, por privacidad.
- Las métricas de los puntos calientes se calculan para el periodo elegido en los filtros; los parámetros fijos (DBSCAN 1,2 km y 10 puntos; KDE de 2 km y 50 %; Getis-Ord) se eligieron con datos de 2025.
- El estudio causal se presenta como exploratorio y no como confirmatorio.
