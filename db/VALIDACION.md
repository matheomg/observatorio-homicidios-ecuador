# Validación de la carga (2026-12-14)
- crudo.homicidios_mdi: 46.135 filas (1-ene-2014 a 30-sep-2026), igual al origen, total y por año.
- crudo.reserva_2026_q4: 576 filas (octubre de 2026). Reservada; ningún panel ni modelo la lee.
- analitico.panel_canton_mes vs articulo_semaforo/datos/panel_canton_mes.csv (2014-2025): 31.824 celdas en ambos; 29 celdas difieren (suma 39.822 vs 39.819). Causa: el archivo de los modelos tiene 39.819 filas y el cargado 39.822 (descarga posterior del MDI con correcciones menores). No se ha comprobado evento por evento.
- analitico.panel_subcircuito_mes vs homicidios_subcircuito_mes.csv (2020-2025): los modelos usan 1.263 subcircuitos; la base conserva 1.647 (361 fuera del universo con 2.407 eventos, 7,2 %). Restringida al universo (dim_subcircuito.en_universo_modelos), 30.941 vs 30.942 y 26 de 90.936 celdas distintas.
- Filas totalmente idénticas conservadas (analitico.eventos.fila_duplicada, 416 filas en 177 grupos): pueden ser víctimas distintas del mismo hecho.
