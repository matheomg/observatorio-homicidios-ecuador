# Observatorio de homicidios - Ecuador
Base PostgreSQL (`monitoreo_homicidios`), API FastAPI y (pendiente) front Angular. Datos hasta 2026-09-30; octubre-diciembre de 2026 es reserva sellada.

## Orden de ejecucion
1. `python -P db/01_cargar_crudo.py`      carga cruda (crudo.homicidios_mdi y crudo.reserva_2026_q4)
2. `python -P db/02_construir_analitico.py`  eventos, dimensiones y paneles (analitico)
3. `python -P db/03_cargar_modelos.py`    resultados congelados (modelos): pronostico por subcircuito y semaforo cantonal
4. `python -P db/05_aplicar_vistas.py`    vistas publicas (api)
5. `python -m uvicorn api.main:app --port 8000`  y abrir http://127.0.0.1:8000/docs

Credenciales: archivo `.env` (no se versiona). Usuario del proyecto: `monitoreo_app` (sin privilegios de administrador).

## Esquemas
crudo (copia fiel) | analitico (eventos, dimensiones, paneles) | modelos (resultados congelados + trazabilidad con SHA-256) | api (vistas de solo agregados)

## Limites que debe conocer quien use los resultados
- Los pronosticos siguen la tendencia reciente: sobreestimaron 12-15 % en 2024 y 2026 (cambios de regimen) y no mejoran el ranking frente al promedio de 12 meses.
- Los intervalos cargados son NB2 con dispersion global; los conformales por grupos no estan cargados todavia.
- El pronostico cubre 1.263 subcircuitos (universo de los modelos); la base conserva 1.753 (ver VALIDACION.md).
- El total de homicidios es un indicador de violencia letal, no de crimen organizado.

## Defectos de datos de origen detectados al cargar
- `semaforo_final_2026Q1.csv`: dist_frontera_km de Bolivar (1302) y Olmedo (1116) traia texto en vez de numero (nombres homonimos cruzados); se carga NULL. Tambien son NULL 0402, 0808, 0902 y 1318 (no investigado).

## Toques de queda y resultados causales (db/06_cargar_causal.py)
Tablas en `modelos`: decreto (30), decreto_ambito (241), episodio_toque (6), episodio_canton (1.537), resultado_causal (60), criterio_causal (10).
- Cada cifra causal se extrae por expresion regular de su linea original y se guarda con `fuente_archivo`, `linea_origen` y `texto_original`; el script se detiene si una linea esperada no aparece exactamente una vez.
- Todos los resultados son `sugerente` o `exploratorio`; ninguno es confirmatorio hasta la prueba con el Decreto 519. Los criterios que NO se cumplieron (M2 desplazamiento, M5 sensibilidad a tendencias, M6 inferencia por provincia) estan en `criterio_causal` con `cumple = false`.
- `episodio_canton` es el conjunto CANDIDATO de controles; los modelos usaron una submuestra (D7: 755 controles-pila de 1.011; M1 coincide exacto: 178 tratados-pila y 124 controles-pila).
- Dos decretos tienen fecha incompleta en la fuente (353: 2026-04; uno sin numero verificado: 2026-09): se conserva `fecha_original` y la fecha exacta queda NULL.
- No se cargo el IC de remuestreo de provincias del archivo triple_A.txt ([+1,061; +1,061], degenerado); esta corregido en la desviacion D1 (triple_desv.txt) y esa es la cifra cargada.

Rutas nuevas: /toques/decretos, /toques/episodios, /toques/episodios/{pila}/cantones, /causal/resultados, /causal/criterios.

## Front (Angular 21, carpeta `web/`)

Cuatro páginas: el estudio (`/`: pregunta, objetivos, hipótesis, datos, métodos, resultados, límites y confirmación pendiente), mapa y semáforo de cantones (`/observatorio`), ficha de cantón (`/canton/:id`) y resultados causales (`/causal`). Las cifras del estudio vienen de `/metodologia/resumen` y `/metodologia/validacion`, calculadas en la base (vistas `api.v_resumen_datos` y `api.v_validacion_pronostico`). Mapa con MapLibre (polígonos de `/geo/cantones`, sin teselas base) y gráficos con ECharts. Todo se lee de la API; ninguna cifra está escrita a mano en el front. En la página causal los porcentajes se calculan desde los estimadores de la API: (exp(θ)−1)·100 para coeficientes logarítmicos y (RR−1)·100 para razones.

Arranque (dos terminales):

    cd "C:\Git-Hub\Monitoreo homicidios"
    python -m uvicorn api.main:app --port 8000
    cd web
    npx ng serve --port 4200

Notas:
- Angular CLI 21 porque Node 24.13.1 no cumple los requisitos de la CLI 22.
- MapLibre 6 carga su hilo de trabajo desde `/maplibre-gl-worker.mjs`, que `angular.json` copia como recurso estático; sin eso el mapa queda vacío.
- Galápagos queda fuera del encuadre del mapa; sí aparece en la tabla.
- Pendiente: llevar el modelo final a la ficha de cantón y al mapa (hoy solo alimenta la página del estudio y la API).
## Modelo final combinado (`db/08_cargar_modelo_final.py`)

Ejecutar después de `03_cargar_modelos.py` (que recrea `modelos.corrida`). Carga `modelos.pronostico_final` (33 meses × 1.263 subcircuitos, 2024-01 a 2026-09):

- **Modelo:** candidato PL de `plan_combinacion.md`, mezcla 50/50 de la distribución NB2 con la media base y del modelo de dos etapas. Lo eligió la validación de 2024 con la regla fijada.
- **Intervalos 90 %:** conformales por grupos de riesgo (M1) y el adaptativo global A1_g0.1, que es el que recomienda la regla de amplitud del plan conformal. Ambos se construyen sobre la media base, no sobre la media final, así que el intervalo no está centrado en `mu_final`.
- **Verificación:** el script recalcula todo y se detiene si no coincide con lo ya reportado (puntuación logarítmica y Brier de PL en 2024, 2025 y 2026; cobertura y amplitud de M1 y A1) y si algún observado difiere de la base. Pasó las ocho comprobaciones.
- **Rutas:** `/subcircuitos/{codigo}/pronostico-final` y `/metodologia/validacion-final`. La serie anterior (G2_S3 con intervalos NB2) sigue en `/metodologia/validacion`.
- **Cobertura:** el intervalo del 90 % cubre 89 a 91 % de todas las celdas, pero solo 65 a 69 % de las celdas que tuvieron al menos un homicidio. Es esperable al condicionar al resultado en conteos con muchos ceros, y se muestra en el estudio.
- **Sesgo:** +15,5 % en 2024 y +12,0 % en 2026 para el modelo final (+17,4 % y +13,7 % para el modelo base). Las cifras de 12 a 15 % citadas antes eran las del modelo final.

## API v1 y uso en red (dic-2026)

La API es de solo lectura y esta versionada bajo `/v1`. Documentacion interactiva en `/docs` (Swagger) y `/redoc`; especificacion en `/openapi.json`.

- `GET /v1/conjuntos`: catalogo de 11 conjuntos con filas, columnas y enlace a su CSV.
- `GET /v1/diccionario?conjunto=eventos`: nombre, tipo y descripcion de cada columna (`api/diccionario.py`; las 11 vistas quedan con descripcion en todas sus columnas).
- `GET /v1/descargas/{conjunto}.csv`: descarga completa en UTF-8 (`?bom=true` para Excel). Verificado: eventos 46.135 filas, pronostico_final 41.679, decretos 30.
- `GET /v1/eventos`: evento por evento con filtros (desde, hasta, canton_id, provincia_id, codigo_subcircuito, arma_fuego, noche, grupo_motivo) y paginacion (limite maximo 1.000).
- Rutas anteriores (cantones, series, subcircuitos, toques, causal, metodologia, geo) pasaron a `/v1/...` con modelos de respuesta tipados.
- CORS abierto para GET (la API no tiene credenciales). Sin llaves de acceso, limites de uso ni licencia: decision tomada por ahora. Los datos de origen no traen nombres.

### Uso local y en red
1. API: `python -m uvicorn api.main:app --host 0.0.0.0 --port 8000` (en la carpeta del proyecto).
2. Front: en `web`, `npx ng serve --host 0.0.0.0 --port 4200`.
3. El front calcula la direccion de la API con el host desde el que se abre (`API_RAIZ` en `web/src/app/api.ts`), asi que funciona igual en `localhost`, por IP en la red local o en un servidor.
4. Otros equipos de la red usan `http://<IP-del-equipo>:8000/v1/...` y `http://<IP-del-equipo>:4200`. Probado con `192.168.1.6`.
5. El firewall de Windows esta activo en los tres perfiles: para que otro equipo conecte hay que permitir entrada TCP en los puertos 4200 y 8000 (no se ha modificado).
6. PostgreSQL sigue accesible solo desde el equipo local; la API es la unica puerta.
7. Al subirla a un servidor: poner la API detras de un proxy (por ejemplo Nginx) y servir el front compilado (`ng build`) en lugar de `ng serve`; ajustar `API_RAIZ` si la API queda en otro dominio o ruta.


## Portada (dic-2026)
- Ruta `/` (Inicio): perfil de los datos y acceso a las cuatro secciones. El estudio paso a `/estudio`.
- El perfil se calcula en la base con las vistas `api.v_perfil_general`, `v_perfil_anual`, `v_perfil_completitud` y `v_perfil_categorias`, y se sirve en `GET /v1/metodologia/perfil`. Ninguna cifra de la portada esta escrita a mano; los hallazgos (crecimiento 2020-2025, proporcion de arma de fuego, anios con coordenadas invalidas, minuto multiplo de 5) se calculan en el front desde esa respuesta.
- Contiene: 5 indicadores, grafico de barras por anio (2026 parcial, barra mas clara), tabla de calidad por anio, completitud por campo (con marca para menos de 90 %), composicion por arma, sexo, area y tipo de muerte, y las tarjetas de navegacion.
- Revisada en modo oscuro, en modo claro (via `data-tema`) y en 390 px de ancho. Menu superior desplazable en pantallas estrechas.


## Estilo visual (dic-2026): propuesta A
- Elegida la propuesta A («Informe») y aplicada a todo el sitio: fondo cálido, titulares con tipografía serif, tarjetas planas con filete azul y franja superior azul marino (72 px, fija al desplazarse; `position: sticky`). Los enlaces internos reservan 88 px (`scroll-margin-top`) para no quedar tapados.
- Solo modo claro. Se eliminaron la propuesta B, el selector de propuestas y las rutas `/propuesta-a` y `/propuesta-b`.
- Paleta de series de los gráficos: `#257de0`, `#f47230`, `#00b894`. Se validó con `validate_palette.js` sobre superficie blanca (pasa lo cuatro controles; el contraste de naranja y verde queda bajo 3:1, por eso los gráficos llevan leyenda visible y vista de tabla). La paleta propia de A (`#1f4e8c`, `#b5542a`, `#2a7f6f`) NO pasa la validación (luminosidad y croma) y no se usa para series; el azul marino `#1f4e8c` queda solo como acento de marca, enlaces y filetes.
- Pendiente de revisar: pantalla pequeña en las páginas distintas de la portada, y una prueba en un teléfono real.

## Mapa de puntos (dic-2026)
- Ruta nueva de la API: `GET /v1/puntos` (GeoJSON). Filtros: desde, hasta, provincia_id, canton_id, arma_fuego, noche, grupo_motivo, sexo. Agrupa por coordenada exacta (`n` por punto) y cuenta aparte lo que no se puede ubicar (`sin_coordenada`). Sin filtros: 46.135 eventos, 44.565 ubicables, 36.954 puntos distintos, 6,7 MB y unos 4 s.
- Página `/puntos` en el front: filtros de fecha, provincia, cantón, arma, horario y motivo; vista «Puntos» o «Agrupados» (el número de cada grupo se dibuja como marca HTML porque MapLibre no trae tipografías propias). Por defecto parte de 2025.
- Calidad de coordenadas revisada: los 1.567 eventos con coordenada 0|0 (2015 a 2019, casi todos en 2018 y 2019) no tienen ningún dato de ubicación y no son errores de tipeo, así que no se recuperan. Se recuperaron 2 eventos de Galápagos (ids 23637 y 26888): el filtro de validez excluía esa longitud. `db/02_construir_analitico.py` quedó corregido y la base se actualizó con un UPDATE puntual (44.565 coordenadas válidas). Solo 1 punto válido queda a más de 100 km de su cantón (id de cantón 1314, 2023), sin corregir.
## Agrupamiento (dic-2026)
- Ruta `GET /v1/agrupamiento` (`api/agrupamiento.py`): DBSCAN, HDBSCAN (scikit-learn) y K-means sobre los puntos que pasan los filtros. Proyección equirectangular a km (centrada en lat −1,5), así que `eps_km` está en km. Parámetros: `metodo`, `eps_km` (0,05–10), `min_muestras` (2–200), `tamano_min` (5–500), `k` (2–40), `colapsar` (por defecto verdadero: cada ubicación distinta cuenta una vez, porque coordenadas repetidas crean densidad artificial) y `estabilidad` (repite moviendo los puntos 0,1 km y da el ARI).
- Devuelve puntos con su grupo (`g`, −1 es ruido), el casco convexo de cada grupo, un resumen por grupo (homicidios, puntos, radio, área, densidad) y métricas: silueta, Davies-Bouldin, Calinski-Harabasz y ARI. Con `estabilidad=true` (evaluación ampliada) añade DBCV (implementación propia en `api/agrupamiento.py`, verificada con datos sintéticos; submuestra de hasta 8.000 puntos), ARI medio ± desviación de 5 repeticiones al mover los puntos 0,1 km y al quitar el 20 %, y `validez_temporal`: zonas ajustadas con el primer 70 % de los homicidios del periodo y captura del 30 % final frente a celdas de 0,5 km de igual área, con IC 95 % por remuestreo (una sola partición).
- Página `/agrupamiento`: filtros compartidos con el mapa de puntos (servicio `Filtros`), selector de método, controles por método, tabla de grupos con acercamiento y panel de calidad. Acepta `?metodo=kmeans|hdbscan|dbscan&k=12&estab=1`.
- Con datos desde 2025 (15.594 homicidios en 12.483 ubicaciones): DBSCAN (0,5 km, 10 puntos) da 98 grupos, 43,9 % de ruido y ARI 0,92; HDBSCAN (tamaño 15, 10 puntos) da 130 grupos, 21,6 % de ruido y ARI 0,87; K-means con k = 12 da 12 regiones de 5.000 a 26.000 km² y ARI 1,00. K-means se deja solo como comparación.
- Contorno (dic-2026): en DBSCAN/HDBSCAN es la unión de discos (radio eps/2 en DBSCAN, 0,3 km en HDBSCAN) alrededor de los puntos del grupo, así que sigue su forma y el área es la ocupada; en K-means es el casco convexo. Cada grupo trae su perfil (`perfil`: % arma de fuego, % noche, motivo principal y conteo por grupo de motivo) y la respuesta incluye `perfil_global` para comparar.
- Límites: los grupos cambian con los parámetros, el contorno de K-means puede cubrir otros grupos y no son zonas oficiales. HDBSCAN con coordenadas desde 2020 tarda unos 9 s.

## Clasificación (dic-2026)
- `GET /v1/clasificacion/alerta-mensual` (`api/clasificacion.py`) y página `/clasificacion`: clasificación binaria «¿habrá al menos un homicidio el mes siguiente en el subcircuito?», con las probabilidades guardadas de `modelos.pronostico_final` frente a la regla del promedio de 12 meses. Umbral elegido en 2024 (máx. F1) y aplicado a 2025 (prueba) y 2026 (ene–sep). Devuelve AUC con IC 95 % (remuestreo de subcircuitos), PR-AUC, precisión, recall, especificidad, F1, exactitud, Brier, matriz de confusión y curva ROC. Resultado 2026: AUC 0,823 frente a 0,806 (diferencia +0,017, IC 0,013–0,021), recall 0,79, precisión 0,50.

## Puntos calientes (dic-2026)
- `/agrupamiento` ahora se llama «Puntos calientes» y añade Getis-Ord Gi* (rejilla 0,5 km, vecindario binario, z ≥ 2,58) y KDE gaussiano (50 % de los homicidios en las celdas más densas) a DBSCAN, HDBSCAN y K-means (`metodo=gi|kde`).
- `GET /v1/agrupamiento/comparacion`: los cinco métodos con las mismas métricas (silueta, Davies-Bouldin, Calinski-Harabasz, DBCV, ARI, captura posterior, área y PAI; PAI = captura / fracción del país cubierta, área de Ecuador 256.370 km²). Tarda ~50 s y se guarda en memoria por filtros.
- Parámetros elegidos (dic-2026) con barrido sobre 2025 y una regla fijada de antemano (promedio de rangos de silueta, Davies-Bouldin, DBCV y estabilidad; ruido ≤ 45 %, ≥ 10 grupos), y verificados con 2026 sin usarlo para elegir: DBSCAN 1,2 km/10 puntos (ya era el mejor); Gi* radio 1,5 km y z ≥ 3,29 (antes 1,2 km y 2,58); KDE suavizado 2 km, 50 % (antes 1,2 km); HDBSCAN se deja en tamaño 15/10 porque el ajuste mejoraba silueta pero empeoraba la captura posterior (+3,9 → +2,2 pp). Parámetros `gi_z` y `kde_masa` en la API.
- Resultado con el valor por defecto, desde 2025 (antes de este ajuste, para referencia): DBSCAN sil 0,66, DBCV 0,53, PAI 165; HDBSCAN 0,66, 0,39, 177; Gi* 0,39, 0,11, 205; KDE 0,54, 0,50, 328 (tras el ajuste: Gi* sil 0,52, DBCV 0,40, PAI 201; KDE sil 0,71, DBCV 0,79, PAI 305); K-means 0,63, −0,62, 1,7.
- Página `/agrupamiento` (dic-2026): tres modelos fijos en primer plano (DBSCAN 1,2 km/10 puntos, KDE 2 km/50 %, Gi* 1,5 km/z 3,29), periodo por defecto 2025 completo y evaluación ampliada activada; HDBSCAN, K-means y los deslizadores quedan en una sección plegada «Exploración avanzada». Parámetros comprobados también en 2021–2024: KDE silueta 0,70–0,80, DBSCAN 0,63–0,69, Gi* 0,49–0,54. La API guarda en memoria hasta 24 respuestas del agrupamiento.

## Tipologías de cantón (dic-2026)
- `GET /v1/tipologias` (`api/tipologias.py`) y página `/tipologias`: K-means sobre cantones con al menos 15 homicidios en el periodo (por defecto 2023–2025). Características: log de la tasa anual por 100.000 hab., % arma de fuego, % motivo grupo A y % espacio público; porcentajes encogidos hacia la media nacional (m = 10); cantones unidos por código. Se probaron además % noche y % hombres y se dejaron fuera (silueta con K = 3: 0,32 frente a 0,22).
- Evaluación para K de 2 a 8: silueta, Davies-Bouldin, Calinski-Harabasz, estabilidad (ARI al quitar el 20 % de cantones, 30 repeticiones), silueta de una referencia al azar (columnas permutadas), silueta con Ward y BIC de mezcla gaussiana. K elegido = mayor silueta entre 3 y 6. Con 2023–2025: K = 3, silueta 0,32 (azar p95 0,27), Davies-Bouldin 1,12, estabilidad 0,99; K = 2 tiene silueta 0,41 pero solo separa violencia alta de baja. Estructura real pero débil (silueta < 0,5).
- Las descripciones de cada tipo se generan de las características que se alejan más de 0,5 desviaciones del promedio.

## Corrección del DBCV (dic-2026)
La primera versión de `dbcv()` usaba el desempate fijo de scipy al construir el árbol de expansión mínima. Como la distancia de alcanzabilidad mutua tiene muchos empates, el resultado dependía del desempate y salía inflado entre 0,10 y 0,15. Contrastada con una segunda implementación independiente (Prim propio) difería (p. ej. 0,41 frente a 0,61 en las lunas sintéticas, con el mismo peso total del árbol), y con desempate aleatorio en datos reales (2025) los valores bajaban. Ahora `dbcv()` promedia 5 desempates aleatorios y devuelve también el rango. Valores corregidos con datos de 2025: DBSCAN 0,37 (antes 0,53), KDE 0,72 (0,81), Gi* 0,45 (0,55), HDBSCAN 0,33 (0,47), K-means −0,66 (−0,62). Las cifras de DBCV de secciones anteriores de este archivo corresponden a la versión inflada; la comparación entre métodos y el orden (KDE > Gi* > DBSCAN > HDBSCAN > K-means) se mantienen. No se ha contrastado con el paquete `hdbscan` (no instalable en este entorno).

## KDE adaptativo, probado y descartado (dic-2026)
Se probó un KDE con ancho adaptativo (Breiman: suavizado = α × distancia al k-ésimo vecino, acotado). Elegido con la misma regla fijada de antemano sobre 2025 (k = 30, α = 1, mínimo 0,75 km): silueta 0,685 y DBCV 0,78 en 2025; 0,696 y 0,70 en 2026; ventaja sobre celdas +3,3 pp (IC 2,2–4,4). El KDE fijo de 2 km: silueta 0,699 y DBCV 0,72 en 2025; 0,707 y 0,67 en 2026; ventaja +3,8 pp (IC 2,7–4,8). Resultado equivalente (DBCV algo mayor, silueta y ventaja algo menores, dentro del ruido), sin mejora clara: no se incorporó y se eliminó el código.

## Menú reorganizado (dic-2026)
- Menú: Inicio · Mapa de puntos · Puntos calientes · Tipologías · Modelos del estudio · Datos y API.
- `/modelos` agrupa con pestañas: El estudio (`/modelos`), Mapa y semáforo (`/modelos/semaforo`), Alerta mensual (`/modelos/alerta`, la antigua «Clasificación») y Resultados causales (`/modelos/causal`). Las rutas antiguas `/estudio`, `/observatorio`, `/clasificacion` y `/causal` redirigen. La ficha de cantón sigue en `/canton/:id`.
- Puntos calientes: solo DBSCAN, KDE y Gi* como modelos; la exploración avanzada ya no incluye HDBSCAN ni K-means (siguen en la tabla comparativa y en la API).
- Pendiente: sección de análisis exploratorio.

## Alerta trimestral por cantón (dic-2026)
- `GET /v1/alerta/canton` (`api/alerta_canton.py`) y página `/modelos/alerta`: ¿estará el cantón en rojo (tasa anualizada ≥ 40 por 100.000, corte del semáforo del estudio; 10 separa verde de ámbar) el trimestre siguiente? Cantón-trimestre, 216 cantones, población 2025 para todos los años. Gradient boosting entrenado con trimestres objetivo de 2016 hasta el año anterior; umbral elegido en 2024 (máx. F1) y aplicado a 2025 y 2026 (ene–sep). Referencias: promedio de 4 trimestres y trimestre anterior.
- Resultados: 2025 AUC 0,922 (IC 0,897–0,941), F1 0,80, exactitud 88,1 %, FP 38, FN 65; 2026 AUC 0,911, F1 0,79, exactitud 86,4 %, FP 44, FN 44. Ventaja de AUC sobre el promedio de 12 meses: +0,02 a +0,03 (2024, año de validación: IC incluye cero). Tres niveles: exactitud 74 % (2025) y 77 % (2026).
- Hallazgos que la página muestra: la sensibilidad al corte (AUC ≈ 0,91–0,92 con cortes 20 a 80); el ranking con capacidad fija NO supera a elegir los cantones más poblados (el modelo mide probabilidad de tasa, no conteos); lista de cantones con mayor probabilidad de rojo en oct–dic 2026 (pronóstico sin resultado).
- Descartado: evento «sobre su propio promedio de 12 meses» (AUC 0,60, moneda al aire); «≥ k homicidios» fijo (corte arbitrario y resultado dominado por el tamaño del cantón); escalar variables, logaritmos y pesos de clase no cambian la matriz de confusión. Subcircuito sigue en `/modelos/alerta-subcircuito`.
- (dic-2026) La página `/modelos/alerta` se dejó solo con lo principal: indicadores, curva ROC, matriz de confusión, comparación con el promedio de 12 meses, los 10 cantones con mayor probabilidad de rojo y «Cómo leerlo». Se quitaron de la vista los tres niveles, el ranking, la tabla de sensibilidad y la pestaña de subcircuitos (la API `/v1/alerta/canton` y `/v1/clasificacion/alerta-mensual` siguen devolviendo todo).
- (dic-2026) Mapa de puntos calientes: cada grupo se dibuja como un círculo con tamaño según su número de homicidios (con el número escrito en los 12 mayores), contorno naranja más grueso, puntos individuales más tenues y vista inicial centrada en costa y sierra. Solo cambia el dibujo; las métricas son las mismas. Nueva página `/exploracion` (`GET /v1/exploracion`) con serie mensual, cantones con más homicidios, día por hora, edad, arma, motivo y calidad de datos, bajo los mismos filtros del mapa de puntos.

## Reproducir y publicar (dic-2026)
- **Configuración:** copia `.env.example` como `.env` y completa los valores. El `.env` no se sube.
- **Base de datos:** no se versiona la base de PostgreSQL, solo los scripts de `db/`. `01_cargar_crudo.py` lee `data/pact.pkl` y `data/p26.pkl` (ignorados por git). Los scripts `02` a `08` leen resultados de los artículos previos (`articulo_semaforo`, `articulo_prediccion`, `articulo_excepcion`, `articulo_contagio_espacial` e `investigacion/bases de datos`), que **no forman parte de este repositorio**; su carpeta se indica con `PAPER_BASE` en el `.env`. Sin esa carpeta la base no se reconstruye por completo.
- **Datos publicables:** `trabajo_final/datos/` contiene el extracto anonimizado (sin fecha exacta ni identificadores, coordenadas redondeadas a unos 110 m). La base cruda conserva campos que ese extracto quitó y no debe subirse.
- **Informe:** el documento de `trabajo_final/informe/` se edita a mano. `construccion/build_informe.py` y `build_pptx.py` generan versiones anteriores y escriben `informe_investigacion.docx` y `presentacion.pptx`; no los ejecutes sobre un informe que estés editando.
- **Rutas:** los scripts de `trabajo_final/construccion/` usan rutas relativas a la carpeta `trabajo_final/`.

## Levantar el sistema completo con Docker (dic-2026)
Requiere solo Docker. Desde la carpeta del proyecto:

    docker compose up --build

y abrir http://localhost:4200 (visor) o http://localhost:8000/docs (API). Levanta tres contenedores: PostgreSQL 18, la API y el visor compilado con Nginx.
- **La base viene incluida:** `docker/init/01_observatorio.sql.gz` (8 MB) es un volcado de los esquemas `crudo`, `analitico`, `modelos` y `api`. PostgreSQL lo carga solo la primera vez que arranca (unos segundos). Para recargar desde cero: `docker compose down -v` y volver a levantar.
- **Credenciales:** dentro de Docker la base usa un usuario y una contraseña de demostración (`observatorio`), definidos en `docker-compose.yml`. No son los de tu instalación local ni se necesita `.env`.
- **Puertos:** el visor busca la API en el puerto 8000 del mismo equipo, así que conviene dejar 8000 y 4200 libres. Se pueden cambiar con `API_PORT` y `WEB_PORT`, pero entonces el visor no encontrará la API.
- **Verificación (dic-2026):** con el volcado cargado, las 18 tablas tienen exactamente las mismas filas (362.886) que la base local y 25 rutas de la API comparadas dan lo mismo, salvo diferencias de redondeo de unos 1e-16 grados en los vértices de los polígonos y de 0,003 km² en el área de un grupo de Getis-Ord, atribuibles a Windows frente a Linux. Para lograrlo se fijó el orden de las consultas de puntos y de decretos, que antes dependía de cómo estuviera guardada la tabla.
- **Datos sensibles:** el volcado contiene la base cruda con fecha, hora y coordenadas exactas, y atributos de las víctimas (edad, sexo, etnia, estado civil, nacionalidad, discapacidad, profesión e instrucción), sin nombres. El repositorio debe ser **privado**; no lo hagas público sin antes decidir qué campos publicar.
- **Imágenes:** la primera construcción descarga imágenes de Docker Hub y las dependencias de Python y Node, y tarda varios minutos.
