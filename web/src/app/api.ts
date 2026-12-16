import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';

export const API_RAIZ = `${location.protocol}//${location.hostname}:8000`;
export const API = `${API_RAIZ}/v1`;
export type Color = 'verde' | 'ambar' | 'rojo';
export interface Canton {
  canton_id: string; canton: string; provincia_id: string; provincia: string | null;
  poblacion_2025: number | null; tasa_obs_12m: number | null; tasa_obs_ult_trim: number | null;
  color_actual: Color | null; color_pronosticado: Color | null; tasa_pronosticada: number | null;
  homicidios_esperados: number | null; prob_rojo: number | null; alerta_ascenso: boolean | null;
  puerto: boolean | null; dist_frontera_km: number | null;
}
export interface RespuestaPuntos { total: number; con_coordenada: number; sin_coordenada: number; puntos_unicos: number; geojson: any; }
export interface MetricasAgrup { silhouette: number | null; davies_bouldin: number | null; calinski_harabasz: number | null; ari_estabilidad: number | null; dbcv: number | null; dbcv_n: number | null; dbcv_rango: [number, number] | null;
  estabilidad: { movimiento: { media: number; de: number; min: number }; submuestra: { media: number; de: number; min: number }; repeticiones: number } | null; }
export interface ValidezTemporal { error?: string; n_entrenamiento: number; n_prueba: number; area_km2: number; captura_zonas_pct: number; captura_celdas_pct: number; diferencia_pp: number; ic95_pp: [number, number]; comparable: boolean; corte: string; inicio: string; fin: string; }
export interface PerfilAgrup { pct_fuego: number; pct_noche: number; motivos: Record<string, number>; motivo_principal: string | null; pct_motivo_principal: number | null; }
export interface GrupoAgrup { id: number; homicidios: number; puntos: number; lon: number; lat: number; radio_km: number; area_km2: number; densidad: number | null; perfil: PerfilAgrup | null; }
export interface RespAgrupamiento { metodo: string; colapsar: boolean; n_puntos: number; n_eventos: number; n_grupos: number; ruido_pct: number; metricas: MetricasAgrup; grupos: GrupoAgrup[]; perfil_global: PerfilAgrup | null; validez_temporal?: ValidezTemporal; geojson_puntos: any; geojson_zonas: any; }
export interface FilaComparacion { metodo: string; nombre: string; error?: string; n_grupos?: number; ruido_pct?: number; silueta?: number | null; davies_bouldin?: number | null; calinski_harabasz?: number | null;
  dbcv?: number | null; ari_movimiento?: number | null; ari_submuestra?: number | null; area_km2?: number | null; captura_zonas_pct?: number | null; captura_celdas_pct?: number | null;
  diferencia_pp?: number | null; ic95_pp?: [number, number] | null; pai?: number | null; comparable?: boolean; }
export interface RespComparacion { metodos: FilaComparacion[]; parametros: Record<string, number>; }
export interface Punto { mes: string; total: number; fuego: number; noche: number; dia: number; }
export interface Resultado {
  id: number; grupo: string; analisis: string; subanalisis: string | null; medida: string; resultado: string | null;
  estimador: number | null; ee: number | null; ic95_lo: number | null; ic95_hi: number | null; efecto_pct: number | null;
  estatus: string; fuente_archivo: string; linea_origen: number; texto_original: string;
}
export interface Criterio { id: number; analisis: string; cumple: boolean | null; texto_original: string; fuente_archivo: string; linea_origen: number; }

export const ETIQUETA: Record<Color, string> = { verde: 'Riesgo bajo', ambar: 'Riesgo medio', rojo: 'Riesgo alto' };
export const COLOR_ESTADO: Record<Color, string> = { verde: '#0aac23', ambar: '#fbb315', rojo: '#dc3c3d' };
export const nf = new Intl.NumberFormat('es-EC', { maximumFractionDigits: 1 });
export const nf0 = new Intl.NumberFormat('es-EC', { maximumFractionDigits: 0 });
export const mesCorto = (m: string) => new Date(m + 'T00:00:00').toLocaleDateString('es-EC', { month: 'short', year: 'numeric' });

@Injectable({ providedIn: 'root' })
export class Api {
  private http = inject(HttpClient);
  cantones = () => this.http.get<Canton[]>(`${API}/cantones`);
  canton = (id: string) => this.http.get<Canton>(`${API}/cantones/${id}`);
  serieCanton = (id: string) => this.http.get<Punto[]>(`${API}/cantones/${id}/serie`);
  serieNacional = () => this.http.get<Punto[]>(`${API}/nacional/serie`);
  geo = () => this.http.get<any>(`${API}/geo/cantones`);
  comparacion = (q: Record<string, string>) => this.http.get<RespComparacion>(`${API}/agrupamiento/comparacion`, { params: q });
  agrupamiento = (q: Record<string, string>) => this.http.get<RespAgrupamiento>(`${API}/agrupamiento`, { params: q });
  puntos = (q: Record<string, string>) => this.http.get<RespuestaPuntos>(`${API}/puntos`, { params: q });
  resultados = () => this.http.get<Resultado[]>(`${API}/causal/resultados`);
  criterios = () => this.http.get<Criterio[]>(`${API}/causal/criterios`);
  resumen = () => this.http.get<Resumen>(`${API}/metodologia/resumen`);
  validacion = () => this.http.get<Validacion[]>(`${API}/metodologia/validacion`);
  validacionFinal = () => this.http.get<ValidacionFinal[]>(`${API}/metodologia/validacion-final`);
  perfil = () => this.http.get<Perfil>(`${API}/metodologia/perfil`);
  conjuntos = () => this.http.get<Conjunto[]>(`${API}/conjuntos`);
  diccionario = (c: string) => this.http.get<Columna[]>(`${API}/diccionario?conjunto=${c}`);
  salud = () => this.http.get<{ estado: string; version: string; ultimo_mes: string }>(`${API}/salud`);
}
export interface Resumen { eventos: number; desde: string; hasta: string; cantones: number; subcircuitos_modelo: number; origenes: number; decretos: number; episodios: number; estimaciones_causales: number; }
export interface Validacion {
  anio: number; meses: number; celdas: number; observados: number; esperados_modelo: number; esperados_media12m: number;
  sesgo_modelo_pct: number | null; sesgo_media12m_pct: number | null; cobertura90_todas: number | null; cobertura90_con_evento: number | null;
  captura_top10_modelo: number | null; captura_top10_media12m: number | null;
}
export interface ValidacionFinal {
  anio: number; meses: number; celdas: number; observados: number; esperados_final: number; esperados_base: number; esperados_media12m: number;
  sesgo_final_pct: number | null; sesgo_base_pct: number | null; sesgo_media12m_pct: number | null; brier_final: number; brier_base: number;
  cobertura90_grupos_todas: number | null; cobertura90_grupos_con_evento: number | null; cobertura90_adaptativo_todas: number | null; cobertura90_adaptativo_con_evento: number | null;
  captura_top10_final: number; captura_top10_base: number; captura_top10_media12m: number;
}
export interface Conjunto { conjunto: string; titulo: string; descripcion: string; filas: number; columnas: number; csv: string; }
export interface Columna { conjunto: string; columna: string; tipo: string; descripcion: string | null; }
export interface PerfilGeneral { eventos: number; desde: string; hasta: string; cantones: number; provincias: number; subcircuitos: number; subcircuitos_modelo: number; filas_duplicadas: number; coord_repetidas: number; coord_valida_pct: number; }
export interface PerfilAnual { anio: number; eventos: number; coord_valida_pct: number; hora_valida_pct: number; hora_multiplo5_pct: number; arma_fuego_pct: number; noche_pct: number; edad_pct: number; }
export interface PerfilCompletitud { campo: string; etiqueta: string; pct: number; }
export interface PerfilCategoria { variable: string; categoria: string; n: number; }
export interface Perfil { general: PerfilGeneral; anual: PerfilAnual[]; completitud: PerfilCompletitud[]; categorias: PerfilCategoria[]; }