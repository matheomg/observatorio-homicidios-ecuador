# Observatorio de homicidios - Ecuador

Sistema para explorar, agrupar y pronosticar los homicidios intencionales registrados por el Ministerio del Interior (enero de 2014 a septiembre de 2026). Tiene una base PostgreSQL, una API de solo lectura (FastAPI) y un visor web (Angular). Octubre a diciembre de 2026 es una reserva sellada que no se usa en ningún resultado.

## Contenido del repositorio

| Carpeta o archivo | Contenido |
|---|---|
| `db/` | Scripts que cargan y construyen la base (`01` a `08`) y la vista pública de la API (`04_vistas_api.sql`). Dos notas de validación: `db/VALIDACION.md` (carga) y `VALIDACION.md` (revisión de coordenadas). |
| `api/` | API FastAPI: eventos, puntos, exploración, agrupamiento, clasificación, tipologías, pronósticos y resultados causales. |
| `web/` | Visor Angular 21. |
| `docker/`, `docker-compose.yml`, `Dockerfile.api`, `web/Dockerfile` | Despliegue completo con Docker, con la base incluida. |
| `trabajo_final/` | Cuaderno reproducible, informe, presentación, diccionario de variables, datos anonimizados y figuras de la investigación (tiene su propio README). |

## Levantar el sistema con Docker

Requiere solo Docker. Desde la carpeta del proyecto:

    docker compose up --build

y abrir http://localhost:4200 (visor) o http://localhost:8000/docs (API). Levanta tres contenedores: PostgreSQL 18, la API y el visor compilado, servido con Nginx.

- **La base viene incluida.** `docker/init/01_observatorio.sql.gz` (8 MB) es un volcado de los esquemas `crudo`, `analitico`, `modelos` y `api`. PostgreSQL lo carga la primera vez que arranca. Para recargarlo desde cero: `docker compose down -v` y volver a levantar.
- **Credenciales.** Dentro de Docker la base usa un usuario y una contraseña de demostración (`observatorio`), definidos en `docker-compose.yml`. No se necesita `.env`.
- **Puertos.** El visor busca la API en el puerto 8000 del mismo equipo, por lo que 8000 y 4200 deben estar libres. `API_PORT` y `WEB_PORT` cambian los puertos publicados, pero con otro puerto el visor no encontrará la API.
- **Tiempo.** La primera construcción descarga imágenes de Docker Hub y las dependencias de Python y Node, y tarda varios minutos.
- **Comprobación realizada.** Con el volcado cargado, las 18 tablas tienen las mismas filas (362.886) que la base original y 25 rutas de la API dan los mismos resultados. Las únicas diferencias son redondeos de unos 1e-16 grados en los vértices de los polígonos y de 0,003 km² en el área de un grupo de Getis-Ord, atribuibles al sistema operativo (Windows y Linux). Las consultas de puntos y de decretos tienen un orden fijo, porque sin él la silueta cambiaba según cómo estuviera guardada la tabla.
- **Datos sensibles.** El volcado contiene la base cruda: fecha, hora y coordenadas exactas, y edad, sexo, etnia, estado civil, nacionalidad, discapacidad, profesión e instrucción de cada víctima, sin nombres. Debe tratarse como información confidencial. El extracto de `trabajo_final/datos/` es la versión anonimizada (sin fecha exacta ni esos atributos, con coordenadas redondeadas a unos 110 m).

## Instalación local

1. Copiar `.env.example` como `.env` y completar los valores (el `.env` no se versiona). Usuario de la aplicación: `monitoreo_app`, sin privilegios de administrador.
2. Cargar y construir la base, en este orden:

| Script | Función |
|---|---|
| `db/01_cargar_crudo.py` | Carga cruda: `crudo.homicidios_mdi` y `crudo.reserva_2026_q4`. Lee `data/pact.pkl` y `data/p26.pkl`. |
| `db/02_construir_analitico.py` | Eventos, dimensiones y paneles (`analitico`). |
| `db/03_cargar_modelos.py` | Resultados congelados: pronóstico por subcircuito y semáforo cantonal. |
| `db/05_aplicar_vistas.py` | Vistas públicas (`api`), definidas en `04_vistas_api.sql`. |
| `db/06_cargar_causal.py` | Toques de queda y resultados causales. |
| `db/07_cargar_geometrias.py` | Geometría de los cantones. |
| `db/08_cargar_modelo_final.py` | Modelo final combinado (se ejecuta después del 03, que recrea `modelos.corrida`). |

3. API: `python -m uvicorn api.main:app --port 8000` y abrir http://127.0.0.1:8000/docs
4. Visor, en `web/`: `npx ng serve --port 4200` y abrir http://localhost:4200

**Dependencias externas.** La carga cruda (`01`) lee `data/pact.pkl` y `data/p26.pkl`, que no se versionan. Los scripts `02` a `08` tampoco son autosuficientes: leen resultados de investigaciones previas (`articulo_semaforo`, `articulo_prediccion`, `articulo_excepcion`, `articulo_contagio_espacial` e `investigacion/bases de datos`) que no forman parte de este repositorio. La carpeta que los contiene se indica con `PAPER_BASE` en el `.env`. Sin ella la base no se reconstruye por completo; para ejecutar el sistema basta el volcado de Docker.

**Versiones.** Angular CLI 21 (Node 24.13.1 no cumple los requisitos de la CLI 22) y las versiones de Python de `requirements.txt`.

## Esquemas de la base

- `crudo`: copia fiel de los registros de origen.
- `analitico`: eventos, dimensiones y paneles.
- `modelos`: resultados congelados, con trazabilidad mediante SHA-256.
- `api`: vistas de solo lectura que expone la API.

## API v1

Solo lectura, versionada bajo `/v1`. Documentación interactiva en `/docs` (Swagger) y `/redoc`; especificación en `/openapi.json`. No usa autenticación, límites de uso ni licencia, y permite CORS para peticiones GET. No maneja credenciales y los datos de origen no incluyen nombres.

| Ruta | Contenido |
|---|---|
| `/v1/conjuntos`, `/v1/diccionario`, `/v1/descargas/{conjunto}.csv` | Catálogo de 11 conjuntos, descripción de cada columna y descarga completa en UTF-8 (`?bom=true` para Excel). |
| `/v1/eventos` | Evento por evento con filtros (`desde`, `hasta`, `canton_id`, `provincia_id`, `codigo_subcircuito`, `arma_fuego`, `noche`, `grupo_motivo`) y paginación (máximo 1.000). |
| `/v1/puntos` | GeoJSON de homicidios con coordenada. Agrupa por coordenada exacta y cuenta aparte lo que no se puede ubicar. |
| `/v1/exploracion` | Serie mensual, cantones con más homicidios, día por hora, edad, arma, motivo y calidad de los datos. |
| `/v1/agrupamiento`, `/v1/agrupamiento/comparacion` | Puntos calientes y comparación de cinco métodos. |
| `/v1/alerta/canton`, `/v1/clasificacion/alerta-mensual` | Alerta trimestral por cantón y alerta mensual por subcircuito. |
| `/v1/tipologias` | Tipologías de cantón. |
| `/v1/cantones`, `/v1/nacional/serie`, `/v1/subcircuitos`, `/v1/subcircuitos/{codigo}/pronostico-final`, `/v1/geo/cantones` | Series, pronósticos y geometrías. |
| `/v1/metodologia/{resumen,perfil,validacion,validacion-final,corridas}` | Cifras del estudio y del perfil de los datos, calculadas en la base. |
| `/v1/toques/decretos`, `/v1/toques/episodios`, `/v1/toques/episodios/{pila}/cantones`, `/v1/causal/resultados`, `/v1/causal/criterios` | Decretos, episodios y estimaciones causales. |

## Visor web

Menú: Inicio, Mapa de puntos, Exploración, Puntos calientes, Tipologías y Datos y API. La sección «Modelos del estudio» no aparece en el menú ni en la portada, pero sus páginas siguen disponibles por dirección (`/modelos`).

- `/` Inicio: perfil de los datos y acceso a las secciones. Todas las cifras se calculan en la base y se sirven en `/v1/metodologia/perfil`.
- `/puntos` Mapa de puntos, con filtros de fecha, provincia, cantón, arma, horario y motivo, y vista «Puntos» o «Agrupados». Por defecto parte de 2025.
- `/exploracion` Exploración, con los mismos filtros.
- `/agrupamiento` Puntos calientes con DBSCAN, KDE y Getis-Ord Gi*. HDBSCAN y K-means quedan en una sección plegada de exploración avanzada.
- `/tipologias` Tipologías de cantón.
- `/modelos` Modelos del estudio, con pestañas: El estudio, Mapa y semáforo (`/modelos/semaforo`), Alerta trimestral (`/modelos/alerta`) y Resultados causales (`/modelos/causal`). La alerta mensual por subcircuito sigue en `/modelos/alerta-subcircuito`. La ficha de cantón está en `/canton/:id`.

Mapas con MapLibre (los polígonos vienen de `/v1/geo/cantones`, sin teselas base; MapLibre 6 carga su hilo de trabajo desde `/maplibre-gl-worker.mjs`, que `angular.json` copia como recurso estático) y gráficos con ECharts. Ninguna cifra está escrita a mano en el visor: todo se lee de la API. Galápagos queda fuera del encuadre del mapa, pero aparece en las tablas.

**Diseño.** Estilo de informe: fondo cálido, titulares con tipografía serif, tarjetas planas con filete azul y franja superior azul marino fija. Solo modo claro. Paleta de series de los gráficos: `#257de0`, `#f47230`, `#00b894`, validada con `validate_palette.js` sobre fondo blanco (pasa los cuatro controles, pero el contraste del naranja y el verde es menor de 3:1, por lo que los gráficos llevan leyenda visible y vista de tabla). El azul marino `#1f4e8c` se usa solo como acento de marca, enlaces y filetes. La portada se revisó con 390 px de ancho; las demás páginas no se han revisado en pantallas pequeñas ni en un teléfono real.

## Uso en red

1. API: `python -m uvicorn api.main:app --host 0.0.0.0 --port 8000`.
2. Visor, en `web/`: `npx ng serve --host 0.0.0.0 --port 4200`.
3. El visor calcula la dirección de la API con el host desde el que se abre (`API_RAIZ` en `web/src/app/api.ts`), por lo que funciona igual en `localhost`, por IP en la red local o en un servidor. Otros equipos usan `http://<IP-del-equipo>:8000/v1/...` y `http://<IP-del-equipo>:4200`.
4. Si el cortafuegos de Windows está activo, hay que permitir la entrada TCP en los puertos 4200 y 8000.
5. PostgreSQL solo es accesible desde el equipo local; la API es la única puerta.
6. En un servidor: poner la API detrás de un proxy (por ejemplo Nginx), servir el visor compilado (`ng build`) en lugar de `ng serve` y ajustar `API_RAIZ` si la API queda en otro dominio o ruta.

## Métodos y evaluación

### Puntos calientes (`api/agrupamiento.py`)
- **Métodos:** DBSCAN, KDE gaussiano y Getis-Ord Gi* como modelos principales; HDBSCAN y K-means como referencia. Proyección equirectangular a kilómetros (centrada en latitud −1,5), así que `eps_km` está en km. Por defecto cada ubicación distinta cuenta una vez (`colapsar`), porque las coordenadas repetidas crean una densidad artificial.
- **Parámetros fijos:** DBSCAN 1,2 km y 10 puntos; KDE con suavizado de 2 km y el 50 % de los homicidios en las celdas más densas; Gi* con rejilla de 0,5 km, radio de 1,5 km y z ≥ 3,29 (parámetros `gi_z` y `kde_masa` en la API). Se eligieron con un barrido sobre 2025 y una regla fijada de antemano (promedio de los rangos de silueta, Davies-Bouldin, DBCV y estabilidad, con ruido ≤ 45 % y al menos 10 grupos), y se verificaron con 2026 sin usarlo para elegir. HDBSCAN se deja en tamaño mínimo 15 y 10 puntos, porque ajustarlo mejoraba la silueta pero empeoraba la captura posterior.
- **Métricas:** silueta, Davies-Bouldin, Calinski-Harabasz, DBCV, estabilidad (ARI al mover los puntos 0,1 km y al quitar el 20 %) y validez temporal: zonas ajustadas con el primer 70 % de los homicidios del periodo y captura del 30 % final frente a celdas de 0,5 km de igual área, con IC 95 % por remuestreo (una sola partición). El PAI es la captura dividida entre la fracción del país cubierta (256.370 km²).
- **DBCV:** implementación propia, que promedia 5 desempates aleatorios del árbol de expansión mínima y devuelve también el rango. La distancia de alcanzabilidad mutua tiene muchos empates y con un desempate fijo el resultado salía inflado entre 0,10 y 0,15. Se contrastó con una segunda implementación y con datos sintéticos, pero no con el paquete `hdbscan`, que no se pudo instalar.
- **Resultados con 2025:** DBSCAN produce 61 grupos, con 33,3 % de ruido y estabilidad 0,97. DBCV: DBSCAN 0,37, KDE 0,72, Gi* 0,45, HDBSCAN 0,33, K-means −0,66. La silueta de los parámetros fijos se mantiene en 2021 a 2024 (KDE 0,70 a 0,80, DBSCAN 0,63 a 0,69, Gi* 0,49 a 0,54).
- **KDE adaptativo:** se evaluó un KDE de ancho variable (Breiman) con la misma regla; el resultado fue equivalente al KDE fijo, sin mejora clara, y no se incluye.
- **Contorno:** en DBSCAN y HDBSCAN es la unión de discos alrededor de los puntos del grupo (radio eps/2 en DBSCAN, 0,3 km en HDBSCAN), por lo que el área es la ocupada. En K-means es el casco convexo y puede cubrir otros grupos. Cada grupo trae su perfil: % de arma de fuego, % nocturno y motivo principal.
- **Comparación (`/v1/agrupamiento/comparacion`):** calcula los cinco métodos con las mismas métricas; tarda de uno a varios minutos la primera vez y se guarda en memoria por filtros. La API conserva hasta 24 respuestas del agrupamiento.
- **Límites:** los grupos dependen de los parámetros y no son zonas oficiales.

### Tipologías de cantón (`api/tipologias.py`)
K-means sobre cantones con al menos 15 homicidios en el periodo (por defecto 2023 a 2025). Características: logaritmo de la tasa anual por 100.000 habitantes, % de arma de fuego, % de motivo del grupo A y % de espacio público, con los porcentajes encogidos hacia la media nacional (m = 10). Se probaron % nocturno y % de hombres y se dejaron fuera (silueta con K = 3: 0,32 frente a 0,22). Para K de 2 a 8 se calculan silueta, Davies-Bouldin, Calinski-Harabasz, estabilidad, la silueta de una referencia al azar, la silueta con Ward y el BIC de una mezcla gaussiana. Con 2023 a 2025, K = 3 tiene silueta 0,32 (azar p95: 0,27), Davies-Bouldin 1,12 y estabilidad 0,99. La estructura es real pero débil (silueta < 0,5). La descripción de cada tipo sale de las características que se alejan más de 0,5 desviaciones del promedio.

### Alerta trimestral por cantón (`api/alerta_canton.py`)
Predice si el cantón estará en rojo (tasa anualizada ≥ 40 por 100.000, corte del semáforo del estudio) el trimestre siguiente. Unidad: cantón-trimestre, 216 cantones, con la población de 2025 en todos los años. Gradient boosting entrenado con trimestres objetivo de 2016 hasta el año anterior; umbral elegido en 2024 (máximo F1) y aplicado a 2025 y 2026 (enero a septiembre). Referencias: promedio de 4 trimestres y trimestre anterior.
- **Resultados:** 2025, AUC 0,922 (IC 0,897 a 0,941), F1 0,80, exactitud 88,1 %, 38 falsos positivos y 65 falsos negativos. 2026, AUC 0,911, F1 0,79, exactitud 86,4 %, 44 y 44. Con tres niveles (verde, ámbar, rojo) la exactitud es 74 % en 2025 y 77 % en 2026.
- **Límites:** la ventaja de AUC sobre el promedio de 12 meses es de +0,02 a +0,03, y en 2024 (año de validación) el intervalo incluye el cero. Como ranking de recursos no supera a elegir los cantones más poblados: el modelo mide probabilidad de tasa, no conteos. La sensibilidad al corte es baja (AUC entre 0,91 y 0,92 con cortes de 20 a 80). Escalar las variables, tomar logaritmos o ponderar las clases no cambia la matriz de confusión.
- **Descartado:** el evento «sobre su propio promedio de 12 meses» (AUC 0,60) y los eventos de «al menos k homicidios» (corte arbitrario y resultado dominado por el tamaño del cantón).
- La página muestra los indicadores, la curva ROC, la matriz de confusión, la comparación con el promedio de 12 meses y los 10 cantones con mayor probabilidad de rojo de octubre a diciembre de 2026 (pronóstico sin resultado observado).

### Alerta mensual por subcircuito (`api/clasificacion.py`)
Clasificación binaria «¿habrá al menos un homicidio el mes siguiente en el subcircuito?», con las probabilidades de `modelos.pronostico_final` frente a la regla del promedio de 12 meses. Umbral elegido en 2024 (máximo F1) y aplicado a 2025 y 2026. Resultado de 2026: AUC 0,823 frente a 0,806 (diferencia +0,017, IC 0,013 a 0,021), recall 0,79, precisión 0,50.

### Pronóstico por subcircuito (`db/03` y `db/08`)
- **Modelo final:** mezcla 50/50 de la distribución NB2 con la media base y del modelo de dos etapas, elegido con la validación de 2024 y una regla fijada de antemano. Carga `modelos.pronostico_final` (33 meses × 1.263 subcircuitos, de 2024-01 a 2026-09). El script recalcula todo y se detiene si no coincide con lo reportado (puntuación logarítmica y Brier de 2024, 2025 y 2026; cobertura y amplitud de los intervalos) o si algún observado difiere de la base; pasó las ocho comprobaciones.
- **Intervalos del 90 %:** conformales por grupos de riesgo y adaptativo global (A1_g0.1), construidos sobre la media base y no sobre la media final, así que no están centrados en `mu_final`. Cubren entre 89 y 91 % de todas las celdas, pero solo 65 a 69 % de las que tuvieron al menos un homicidio, algo esperable al condicionar al resultado en conteos con muchos ceros.
- **Sesgo:** el modelo final sobreestima 15,5 % en 2024 y 12,0 % en 2026 (el modelo base, 17,4 % y 13,7 %). Sigue la tendencia reciente y no mejora el ranking frente al promedio de 12 meses.
- **Cobertura:** 1.263 subcircuitos pronosticados de los 1.753 de la base (ver `db/VALIDACION.md`). La serie anterior (G2_S3, con intervalos NB2) sigue en `/v1/metodologia/validacion`.

### Toques de queda y resultados causales (`db/06_cargar_causal.py`)
- **Tablas en `modelos`:** decreto (30), decreto_ambito (241), episodio_toque (6), episodio_canton (1.537), resultado_causal (60), criterio_causal (10).
- **Extracción:** cada cifra causal se extrae por expresión regular de su línea original y se guarda con `fuente_archivo`, `linea_origen` y `texto_original`; el script se detiene si una línea esperada no aparece exactamente una vez.
- **Estatus:** todos los resultados son `sugerente` o `exploratorio`; ninguno es confirmatorio hasta la prueba con el Decreto 519. Los criterios que no se cumplieron (M2 desplazamiento, M5 sensibilidad a tendencias, M6 inferencia por provincia) están en `criterio_causal` con `cumple = false`.
- **Controles:** `episodio_canton` es el conjunto candidato de controles; los modelos usaron una submuestra (D7: 755 controles-pila de 1.011; M1 coincide exacto: 178 tratados-pila y 124 controles-pila).
- **Decretos:** dos tienen fecha incompleta en la fuente (353: 2026-04; uno sin número verificado: 2026-09), por lo que se conserva `fecha_original` y la fecha exacta queda NULL.
- **Intervalo de provincias:** no se cargó el IC de remuestreo del archivo `triple_A.txt` ([+1,061; +1,061], degenerado); se usa la cifra corregida de la desviación D1 (`triple_desv.txt`). Los porcentajes se calculan desde los estimadores de la API: (exp(θ)−1)·100 para coeficientes logarítmicos y (RR−1)·100 para razones.

## Calidad de los datos

- `semaforo_final_2026Q1.csv`: `dist_frontera_km` de Bolívar (1302) y Olmedo (1116) traía texto en vez de número (nombres homónimos cruzados) y se carga NULL. También son NULL 0402, 0808, 0902 y 1318 (no investigado).
- **Coordenadas.** 1.567 eventos tienen la coordenada 0|0 (de 2015 a 2019, casi todos en 2018 y 2019). No contienen ningún dato de ubicación y no se pueden recuperar. El filtro de validez de `db/02_construir_analitico.py` excluía por error la longitud de Galápagos y se corrigió, lo que recuperó 2 eventos. Quedan 44.565 coordenadas válidas de 46.135 eventos (36.954 puntos distintos). Solo un punto válido está a más de 100 km de su cantón (cantón 1314, 2023) y no se corrigió.
- El total de homicidios es un indicador de violencia letal, no de crimen organizado.
- El detalle de la carga está en `db/VALIDACION.md` y el de las coordenadas en `VALIDACION.md`.
