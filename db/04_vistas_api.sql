-- Vistas publicas: solo agregados (nunca eventos individuales).
create schema if not exists api;
create or replace view api.v_cantones as
select d.canton_id, d.canton, d.provincia_id, d.provincia, s.poblacion_2025, s.tasa_obs_12m, s.tasa_obs_ult_trim,
       s.color_actual_a3 as color_actual, s.color_pronosticado, s.tasa_pronosticada_2026q1 as tasa_pronosticada,
       s.homicidios_esperados_2026q1 as homicidios_esperados, s.prob_rojo_a4 as prob_rojo, s.alerta_ascenso, s.puerto, s.dist_frontera_km
from analitico.dim_canton d left join modelos.semaforo_canton s using (canton_id);
create or replace view api.v_serie_canton as
select p.canton_id, d.canton, p.mes, p.total, p.fuego, p.noche, p.dia from analitico.panel_canton_mes p join analitico.dim_canton d using (canton_id);
create or replace view api.v_nacional_mes as
select mes, sum(total)::int as total, sum(fuego)::int as fuego, sum(noche)::int as noche, sum(dia)::int as dia from analitico.panel_canton_mes group by mes;
create or replace view api.v_pronostico_subcircuito as
select p.codigo_subcircuito, s.subcircuito, s.canton_id, p.origen_mes, p.mes_objetivo, p.mu_modelo, p.media_12m, p.y_obs, p.p_al_menos_1, p.lo90, p.hi90
from modelos.pronostico_subcircuito p join analitico.dim_subcircuito s using (codigo_subcircuito);
create or replace view api.v_corridas as select corrida_id, nombre, descripcion, sha256, cargada from modelos.corrida;

-- Toques de queda y resultados causales
create or replace view api.v_decretos as
select num_decreto, fecha, fecha_original, tipo, decreto_relacionado, vigencia, ambito, territorio, causal, toque, dictamen, nivel, fuente, notas from modelos.decreto;
create or replace view api.v_episodios as
select e.pila, e.inicio, e.semanas_posteriores, e.horas_noche,
       count(*) filter (where c.rol='tratado') as cantones_tratados, count(*) filter (where c.rol='control') as cantones_control_candidatos
from modelos.episodio_toque e left join modelos.episodio_canton c on c.pila=e.pila and c.diseno='D7' group by e.pila, e.inicio, e.semanas_posteriores, e.horas_noche;
create or replace view api.v_episodio_cantones as
select c.diseno, c.pila, c.canton_id, d.canton, d.provincia, c.rol from modelos.episodio_canton c join analitico.dim_canton d using (canton_id);
create or replace view api.v_resultados_causales as
select id, grupo, analisis, subanalisis, medida, resultado, estimador, ee, ic95_lo, ic95_hi, efecto_pct, estatus, fuente_archivo, linea_origen, texto_original from modelos.resultado_causal;
create or replace view api.v_criterios_causales as
select id, analisis, cumple, texto_original, fuente_archivo, linea_origen from modelos.criterio_causal;
comment on table modelos.episodio_canton is 'Conjunto CANDIDATO de tratados y controles por pila. Los modelos usaron una submuestra de controles (D7: 755 controles-pila de 1011 candidatos); en M1 coincide exactamente (178 tratados-pila, 124 controles-pila). Los cantones excluidos por dictamen no aparecen.';

create or replace view api.v_geo_cantones as
select g.canton_id, g.geojson, to_jsonb(c) as props from analitico.geom_canton g join api.v_cantones c using (canton_id);

-- ---- resumen de datos y validacion del pronostico (calculados en la base, no escritos a mano)
create or replace view api.v_resumen_datos as
select (select sum(total) from analitico.panel_canton_mes)::int as eventos,
       (select min(mes) from analitico.panel_canton_mes) as desde,
       (select max(mes) from analitico.panel_canton_mes) as hasta,
       (select count(*) from analitico.dim_canton) as cantones,
       (select count(*) from analitico.dim_subcircuito where en_universo_modelos) as subcircuitos_modelo,
       (select count(distinct origen_mes) from modelos.pronostico_subcircuito) as origenes,
       (select count(*) from modelos.decreto) as decretos,
       (select count(*) from modelos.episodio_toque) as episodios,
       (select count(*) from modelos.resultado_causal) as estimaciones_causales;

create or replace view api.v_validacion_pronostico as
with base as (
  select *, extract(year from mes_objetivo)::int as anio,
         rank() over (partition by mes_objetivo order by mu_modelo desc, codigo_subcircuito) as rm,
         rank() over (partition by mes_objetivo order by media_12m desc, codigo_subcircuito) as rb
  from modelos.pronostico_subcircuito)
select anio, count(distinct mes_objetivo) as meses, count(*) as celdas, sum(y_obs)::int as observados,
       round(sum(mu_modelo)::numeric, 1) as esperados_modelo, round(sum(media_12m)::numeric, 1) as esperados_media12m,
       round(((sum(mu_modelo) / nullif(sum(y_obs), 0) - 1) * 100)::numeric, 1) as sesgo_modelo_pct,
       round(((sum(media_12m) / nullif(sum(y_obs), 0) - 1) * 100)::numeric, 1) as sesgo_media12m_pct,
       round((avg((y_obs between lo90 and hi90)::int) filter (where lo90 is not null))::numeric, 4) as cobertura90_todas,
       round((avg((y_obs between lo90 and hi90)::int) filter (where lo90 is not null and y_obs > 0))::numeric, 4) as cobertura90_con_evento,
       round((sum(y_obs) filter (where rm <= 126) / nullif(sum(y_obs), 0))::numeric, 4) as captura_top10_modelo,
       round((sum(y_obs) filter (where rb <= 126) / nullif(sum(y_obs), 0))::numeric, 4) as captura_top10_media12m
from base group by anio;
-- ---- modelo final (PL) con intervalos por grupos
create or replace view api.v_pronostico_final as
select f.codigo_subcircuito, s.subcircuito, s.canton_id, f.origen_mes, f.mes_objetivo, f.mu_final, f.mu_base, o.media_12m, f.y_obs,
       f.p_al_menos_1_final, f.p_al_menos_1_base, f.lo90_grupos, f.hi90_grupos, f.lo90_adaptativo, f.hi90_adaptativo
from modelos.pronostico_final f
join analitico.dim_subcircuito s using (codigo_subcircuito)
join modelos.pronostico_subcircuito o using (mes_objetivo, codigo_subcircuito);

create or replace view api.v_validacion_final as
with base as (
  select f.*, o.media_12m, extract(year from f.mes_objetivo)::int as anio,
         rank() over (partition by f.mes_objetivo order by f.mu_final desc, f.codigo_subcircuito) as rf,
         rank() over (partition by f.mes_objetivo order by f.mu_base desc, f.codigo_subcircuito) as ra,
         rank() over (partition by f.mes_objetivo order by o.media_12m desc, f.codigo_subcircuito) as rb
  from modelos.pronostico_final f join modelos.pronostico_subcircuito o using (mes_objetivo, codigo_subcircuito))
select anio, count(distinct mes_objetivo) as meses, count(*) as celdas, sum(y_obs)::int as observados,
       round(sum(mu_final)::numeric, 1) as esperados_final, round(sum(mu_base)::numeric, 1) as esperados_base, round(sum(media_12m)::numeric, 1) as esperados_media12m,
       round(((sum(mu_final) / nullif(sum(y_obs), 0) - 1) * 100)::numeric, 1) as sesgo_final_pct,
       round(((sum(mu_base) / nullif(sum(y_obs), 0) - 1) * 100)::numeric, 1) as sesgo_base_pct,
       round(((sum(media_12m) / nullif(sum(y_obs), 0) - 1) * 100)::numeric, 1) as sesgo_media12m_pct,
       round(avg(power(p_al_menos_1_final - (y_obs >= 1)::int, 2))::numeric, 5) as brier_final,
       round(avg(power(p_al_menos_1_base - (y_obs >= 1)::int, 2))::numeric, 5) as brier_base,
       round(avg((y_obs between lo90_grupos and hi90_grupos)::int)::numeric, 4) as cobertura90_grupos_todas,
       round((avg((y_obs between lo90_grupos and hi90_grupos)::int) filter (where y_obs > 0))::numeric, 4) as cobertura90_grupos_con_evento,
       round(avg((y_obs between lo90_adaptativo and hi90_adaptativo)::int)::numeric, 4) as cobertura90_adaptativo_todas,
       round((avg((y_obs between lo90_adaptativo and hi90_adaptativo)::int) filter (where y_obs > 0))::numeric, 4) as cobertura90_adaptativo_con_evento,
       round((sum(y_obs) filter (where rf <= 126) / nullif(sum(y_obs), 0))::numeric, 4) as captura_top10_final,
       round((sum(y_obs) filter (where ra <= 126) / nullif(sum(y_obs), 0))::numeric, 4) as captura_top10_base,
       round((sum(y_obs) filter (where rb <= 126) / nullif(sum(y_obs), 0))::numeric, 4) as captura_top10_media12m
from base group by anio;
-- ---- conjuntos de datos publicados por la API v1
create or replace view api.v_eventos as
select id, fuente, fecha, anio, mes, canton_id, provincia_id, hora, minuto, hora_defecto_0000, hora_multiplo5, noche_23_05, coord_cero, coord_valida,
       lon, lat, coord_repetida, codigo_subcircuito, edad_anios, tipo_muerte, area_hecho, lugar, tipo_lugar, arma, tipo_arma, presunta_motivacion,
       presun_motiva_observada, probable_causa_motivada, sexo, genero, etnia, estado_civil, nacionalidad, discapacidad, profesion_registro_civil,
       instruccion, grupo_motivo, ab, arma_fuego, n_campos_sin_dato, fila_duplicada
from analitico.eventos;

create or replace view api.v_subcircuitos as
select codigo_subcircuito, subcircuito, circuito, distrito, subzona, zona, canton_id, n_eventos, lon_mediana, lat_mediana, en_universo_modelos
from analitico.dim_subcircuito;

create or replace view api.v_panel_subcircuito_mes as
select p.codigo_subcircuito, s.subcircuito, s.canton_id, p.mes, p.total, s.en_universo_modelos
from analitico.panel_subcircuito_mes p join analitico.dim_subcircuito s using (codigo_subcircuito);
-- ---- perfil de los datos para la portada (calculado en la base)
create or replace view api.v_perfil_general as
select count(*)::int as eventos, min(fecha) as desde, max(fecha) as hasta,
       count(distinct canton_id)::int as cantones, count(distinct provincia_id)::int as provincias,
       count(distinct codigo_subcircuito)::int as subcircuitos,
       (select count(*)::int from analitico.dim_subcircuito where en_universo_modelos) as subcircuitos_modelo,
       count(*) filter (where fila_duplicada)::int as filas_duplicadas,
       count(*) filter (where coord_repetida)::int as coord_repetidas,
       round(100.0*avg(coord_valida::int),1)::float as coord_valida_pct
from analitico.eventos;

create or replace view api.v_perfil_anual as
select anio::int as anio, count(*)::int as eventos,
       round(100.0*avg(coord_valida::int),1)::float as coord_valida_pct,
       round(100.0*avg((hora is not null)::int),1)::float as hora_valida_pct,
       round(100.0*avg(hora_multiplo5::int),1)::float as hora_multiplo5_pct,
       round(100.0*avg(arma_fuego::int),1)::float as arma_fuego_pct,
       round(100.0*avg(noche_23_05::int),1)::float as noche_pct,
       round(100.0*avg((edad_anios is not null)::int),1)::float as edad_pct
from analitico.eventos group by anio;

create or replace view api.v_perfil_completitud as
select campo, etiqueta, pct, orden from (
  select 'fecha' campo, 'Fecha del hecho' etiqueta, round(100.0*count(fecha)/count(*),1)::float pct, 1 orden from analitico.eventos union all
  select 'canton_id', 'Cantón', round(100.0*count(canton_id)/count(*),1)::float, 2 from analitico.eventos union all
  select 'codigo_subcircuito', 'Subcircuito', round(100.0*count(codigo_subcircuito)/count(*),1)::float, 3 from analitico.eventos union all
  select 'hora', 'Hora del hecho', round(100.0*count(hora)/count(*),1)::float, 4 from analitico.eventos union all
  select 'coord_valida', 'Coordenada válida', round(100.0*avg(coord_valida::int),1)::float, 5 from analitico.eventos union all
  select 'arma', 'Arma', round(100.0*count(arma)/count(*),1)::float, 6 from analitico.eventos union all
  select 'sexo', 'Sexo de la víctima', round(100.0*count(sexo)/count(*),1)::float, 7 from analitico.eventos union all
  select 'edad_anios', 'Edad de la víctima', round(100.0*count(edad_anios)/count(*),1)::float, 8 from analitico.eventos union all
  select 'nacionalidad', 'Nacionalidad', round(100.0*count(nacionalidad)/count(*),1)::float, 9 from analitico.eventos union all
  select 'etnia', 'Etnia', round(100.0*count(etnia)/count(*),1)::float, 10 from analitico.eventos union all
  select 'profesion_registro_civil', 'Profesión', round(100.0*count(profesion_registro_civil)/count(*),1)::float, 11 from analitico.eventos union all
  select 'instruccion', 'Instrucción', round(100.0*count(instruccion)/count(*),1)::float, 12 from analitico.eventos
) t;

create or replace view api.v_perfil_categorias as
select variable, categoria, n::int as n from (
  select 'arma' variable, coalesce(arma, '(sin dato)') categoria, count(*) n from analitico.eventos group by 2 union all
  select 'sexo', coalesce(sexo, '(sin dato)'), count(*) from analitico.eventos group by 2 union all
  select 'area_hecho', coalesce(area_hecho, '(sin dato)'), count(*) from analitico.eventos group by 2 union all
  select 'tipo_muerte', coalesce(tipo_muerte, '(sin dato)'), count(*) from analitico.eventos group by 2
) t;