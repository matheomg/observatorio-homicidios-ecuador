import { Component, computed, effect, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { API, Api, nf, nf0 } from '../api';
import { MapaTipologias, COLORES_TIPO } from '../componentes/mapa-tipologias';

interface FilaK { k: number; silueta: number; davies_bouldin: number; calinski_harabasz: number; estabilidad: number; estabilidad_de: number; silueta_azar: number; silueta_azar_p95: number; silueta_ward: number; bic_mezcla: number; tamano_min: number; }
interface Perfil { id: number; cantones: number; homicidios: number; medias: Record<string, number>; tasa_media: number; z: Record<string, number>; descripcion: string; }
interface RespTipo { caracteristicas: { id: string; nombre: string }[]; k_elegido: number; n_cantones: number; min_homicidios: number; anios: number; tabla_k: FilaK[]; perfiles: Perfil[]; cantones: { canton_id: string; tipo: number; homicidios: number; tasa: number }[]; nacional: Record<string, number>; periodo: { desde: string; hasta: string }; }

@Component({
  selector: 'app-tipologias',
  imports: [MapaTipologias],
  template: `
  <h1>Tipologías de cantón por perfil de violencia</h1>
  <p class="muted">Agrupa los cantones según <strong>cómo</strong> es su violencia (no solo cuánta): tasa por 100.000 habitantes, porcentaje con arma de fuego, porcentaje con motivo del grupo A (tráfico, secuestro, trata) y porcentaje en espacio público. Es descriptivo: no dice qué causa cada perfil.</p>

  @if (error()) { <p class="aviso">{{ error() }}</p> }
  <div class="card">
    <div class="fila" role="group" aria-label="Periodo">
      <strong>Periodo</strong>
      <span class="grupo">
        @for (p of periodos; track p.t) { <button class="btn" [attr.aria-pressed]="periodo() === p.t" (click)="periodo.set(p.t)">{{ p.t }}</button> }
      </span>
      <span class="muted nota">Solo cantones con al menos 15 homicidios en el periodo; los demás quedan sin clasificar.</span>
    </div>
  </div>

  @if (cargando()) { <p class="muted">Calculando tipologías y su evaluación…</p> }
  @if (r(); as d) {
    @if (fila(); as e) {
      <section class="grid-kpi" aria-label="Indicadores">
        <div class="card kpi"><div class="v">{{ d.k_elegido }}</div><div class="l">tipos de cantón (K elegido) entre {{ d.n_cantones }} cantones clasificados</div></div>
        <div class="card kpi"><div class="v">{{ nf2(e.silueta) }}</div><div class="l">silueta (referencia al azar: hasta {{ nf2(e.silueta_azar_p95) }})</div></div>
        <div class="card kpi"><div class="v">{{ nf2(e.davies_bouldin) }}</div><div class="l">Davies-Bouldin (menor es mejor)</div></div>
        <div class="card kpi"><div class="v">{{ nf2(e.estabilidad) }}</div><div class="l">estabilidad (ARI) al quitar el 20 % de los cantones</div></div>
      </section>
    }

    <section class="dos">
      <div class="card mapa">
        @if (geo(); as g) { <app-mapa-tipologias [geo]="g" [asignacion]="asig()" [detalle]="det()" [etiquetas]="etiq()" /> }
      </div>
      <div class="card">
        <h2>Tipos</h2>
        <ul class="leyenda">
          @for (p of d.perfiles; track p.id) {
            <li><span class="sw" [style.background]="color(p.id)"></span><span><strong>Tipo {{ p.id + 1 }}</strong> · {{ p.cantones }} cantones<br><span class="muted">{{ p.descripcion }}</span></span></li>
          }
          <li><span class="sw gris"></span><span>Sin clasificar<br><span class="muted">menos de {{ d.min_homicidios }} homicidios</span></span></li>
        </ul>
        <p class="muted nota">Las descripciones salen de las características que más se alejan del promedio de los cantones clasificados (más de 0,5 desviaciones); no son nombres elegidos a mano.</p>
      </div>
    </section>

    <div class="card">
      <h2>Perfil de cada tipo</h2>
      <div class="tabla-wrap">
        <table>
          <thead><tr><th>Tipo</th><th class="n">Cantones</th><th class="n">Homicidios</th><th class="n">Tasa media (por 100.000 al año)</th><th class="n">% arma de fuego</th><th class="n">% motivo grupo A</th><th class="n">% en espacio público</th></tr></thead>
          <tbody>
            <tr class="ref"><td>Todo el país</td><td class="n">—</td><td class="n">—</td><td class="n">—</td><td class="n">{{ nf1(d.nacional['fuego']) }}</td><td class="n">{{ nf1(d.nacional['grupo_a']) }}</td><td class="n">{{ nf1(d.nacional['publico']) }}</td></tr>
            @for (p of d.perfiles; track p.id) {
              <tr><td><span class="sw" [style.background]="color(p.id)"></span> Tipo {{ p.id + 1 }}</td><td class="n">{{ p.cantones }}</td><td class="n">{{ f0(p.homicidios) }}</td><td class="n">{{ nf1(p.tasa_media) }}</td>
                <td class="n">{{ nf1(p.medias['pct_fuego']) }}</td><td class="n">{{ nf1(p.medias['pct_grupo_a']) }}</td><td class="n">{{ nf1(p.medias['pct_publico']) }}</td></tr>
            }
          </tbody>
        </table>
      </div>
      <p class="muted nota">Los porcentajes de cada canton se encogen hacia la media nacional (equivale a sumar 10 homicidios típicos) para que un canton con pocos casos no parezca extremo por azar. Las medias de la tabla son promedios simples de cantones.</p>
    </div>

    <div class="card">
      <h2>Evaluación: ¿cuántos tipos hay realmente?</h2>
      <div class="tabla-wrap">
        <table>
          <thead><tr><th class="n">K</th><th class="n" title="Mayor es mejor">Silueta</th><th class="n" title="Silueta de datos con las columnas mezcladas al azar (percentil 95)">Silueta al azar (p95)</th><th class="n" title="Menor es mejor">Davies-Bouldin</th><th class="n" title="Mayor es mejor">Calinski-Harabasz</th><th class="n" title="ARI al quitar el 20 % de los cantones; 1 = idéntico">Estabilidad</th><th class="n">Silueta con Ward</th><th class="n">Grupo más chico</th></tr></thead>
          <tbody>
            @for (t of d.tabla_k; track t.k) {
              <tr [class.sel]="t.k === d.k_elegido"><td class="n">{{ t.k }}</td><td class="n">{{ nf2(t.silueta) }}</td><td class="n">{{ nf2(t.silueta_azar_p95) }}</td><td class="n">{{ nf2(t.davies_bouldin) }}</td>
                <td class="n">{{ nf1(t.calinski_harabasz) }}</td><td class="n">{{ nf2(t.estabilidad) }} ± {{ nf2(t.estabilidad_de) }}</td><td class="n">{{ nf2(t.silueta_ward) }}</td><td class="n">{{ t.tamano_min }}</td></tr>
            }
          </tbody>
        </table>
      </div>
      <ul class="lect">
        <li><strong>Hay estructura, pero débil.</strong> Con K = {{ d.k_elegido }} la silueta ({{ nf2(fila()!.silueta) }}) supera la del azar ({{ nf2(fila()!.silueta_azar_p95) }}), pero queda por debajo de 0,5: los tipos se solapan en parte. Davies-Bouldin de {{ nf2(fila()!.davies_bouldin) }} apunta a lo mismo.</li>
        <li><strong>K = 2 es el mejor estadísticamente</strong> (silueta {{ nf2(d.tabla_k[0].silueta) }}), pero solo separa cantones de violencia alta y baja. Se elige entre K = 3 y 6 para tener tipos con contenido, y K = {{ d.k_elegido }} es además muy estable ({{ nf2(fila()!.estabilidad) }}). Con K de 5 en adelante la estabilidad cae y los grupos se vuelven pequeños.</li>
        <li><strong>Sensibilidad a las características:</strong> al añadir el porcentaje de noche y de víctimas hombres, la silueta con K = 3 baja de 0,32 a 0,22, es decir, esas variables aportan ruido y no estructura. Se dejaron fuera tras probarlas; es una decisión mía, no un resultado independiente.</li>
        <li><strong>Límite:</strong> el «motivo grupo A» usa una etiqueta cuyo criterio cambió en 2020; con periodos que cruzan ese año, el porcentaje no es del todo comparable.</li>
      </ul>
    </div>
  }
  `,
  styles: [`
    .fila { display: flex; flex-wrap: wrap; gap: 14px; align-items: center; }
    .dos { display: grid; grid-template-columns: minmax(0, 1fr) 340px; gap: 14px; margin: 14px 0; }
    .mapa { padding: 8px; height: 620px; }
    .card + .card { margin-top: 14px; } .dos .card + .card { margin-top: 0; }
    h2 { font-size: 15px; margin: 0 0 8px; }
    .leyenda { list-style: none; margin: 0 0 8px; padding: 0; display: flex; flex-direction: column; gap: 10px; font-size: 13px; }
    .leyenda li { display: flex; gap: 8px; align-items: flex-start; }
    .sw { display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-top: 2px; flex: none; } .sw.gris { background: var(--st-none, #c9cdd4); }
    .tabla-wrap { overflow: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
    th { text-align: left; font-weight: 600; color: var(--text-secondary); border-bottom: 1px solid var(--border); padding: 5px 8px; } td { padding: 5px 8px; border-bottom: 1px solid var(--grid); }
    .n { text-align: right; } tr.ref td { font-weight: 600; background: var(--surface-2); } tr.sel td { background: var(--surface-2); font-weight: 600; }
    .lect { margin: 10px 0 0; padding-left: 18px; display: flex; flex-direction: column; gap: 6px; font-size: 13px; }
    @media (max-width: 1000px) { .dos { grid-template-columns: 1fr; } .mapa { height: 480px; } }
  `]
})
export class Tipologias {
  private http = inject(HttpClient);
  private api = inject(Api);
  f0 = (n: number) => nf0.format(n); nf1 = (n: number) => nf.format(n);
  nf2 = (n: number) => n.toLocaleString('es-EC', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  periodos = [{ t: '2025', d: '2025-01-01', h: '2025-12-31' }, { t: '2023–2025', d: '2023-01-01', h: '2025-12-31' }, { t: '2020–2025', d: '2020-01-01', h: '2025-12-31' }];
  periodo = signal('2023–2025');
  r = signal<RespTipo | null>(null); geo = signal<any>(null); error = signal(''); cargando = signal(false);
  private ultimo = 0;
  fila = computed(() => { const d = this.r(); return d ? d.tabla_k.find(t => t.k === d.k_elegido) ?? null : null; });
  asig = computed(() => Object.fromEntries((this.r()?.cantones ?? []).map(c => [c.canton_id, c.tipo])));
  det = computed(() => Object.fromEntries((this.r()?.cantones ?? []).map(c => [c.canton_id, { homicidios: c.homicidios, tasa: c.tasa }])));
  etiq = computed(() => (this.r()?.perfiles ?? []).map(p => p.descripcion));
  color = (i: number) => COLORES_TIPO[i % COLORES_TIPO.length];

  constructor() {
    this.api.geo().subscribe({ next: x => this.geo.set(x), error: e => this.error.set(e.message) });
    effect(() => {
      const p = this.periodos.find(x => x.t === this.periodo())!; const id = ++this.ultimo;
      this.cargando.set(true); this.error.set('');
      this.http.get<RespTipo>(`${API}/tipologias`, { params: { desde: p.d, hasta: p.h } }).subscribe({
        next: x => { if (id === this.ultimo) { this.r.set(x); this.cargando.set(false); } },
        error: e => { if (id !== this.ultimo) return; this.cargando.set(false); this.error.set(typeof e?.error?.detail === 'string' ? e.error.detail : `No se pudo calcular (${e.message}).`); }
      });
    });
  }
}
