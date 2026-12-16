import { Component, effect, inject, signal } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Api, RespAgrupamiento, RespComparacion, nf, nf0 } from '../api';
import { MapaAgrupamiento } from '../componentes/mapa-agrupamiento';
import { Filtros, FiltrosComp, GRUPOS_MOTIVO } from '../componentes/filtros';

type Metodo = 'dbscan' | 'gi' | 'kde';

@Component({
  selector: 'app-agrupamiento',
  imports: [MapaAgrupamiento, FiltrosComp],
  template: `
  <h1>Puntos calientes y agrupamiento de los homicidios</h1>
  <p class="muted">Busca zonas donde los homicidios se concentran en el espacio. Los grupos dependen de los parámetros que elijas: son una herramienta de exploración y no zonas oficiales.</p>

  @if (error()) { <p class="aviso">{{ error() }}</p> }

  <app-filtros />

  <div class="card controles">
    <div class="fila" role="group" aria-label="Modelo">
      <strong>Modelo</strong>
      <span class="grupo">
        <button class="btn" [attr.aria-pressed]="metodo() === 'dbscan'" (click)="elegir('dbscan')">DBSCAN</button>
        <button class="btn" [attr.aria-pressed]="metodo() === 'kde'" (click)="elegir('kde')">KDE (densidad)</button>
        <button class="btn" [attr.aria-pressed]="metodo() === 'gi'" (click)="elegir('gi')">Getis-Ord Gi*</button>
      </span>
    </div>
    <p class="muted nota"><strong>Parámetros verificados:</strong> {{ recomendados() }}. Se eligieron con los datos de 2025 y se comprobaron con 2026 y con 2021–2024; sirven para cualquier año.</p>
    <p class="muted nota">{{ explicacion() }}</p>
    <label class="chk"><input type="checkbox" [checked]="estabilidad()" (change)="estabilidad.set($any($event.target).checked)"> Evaluación ampliada: DBCV, estabilidad y validez temporal (la primera vez tarda unos segundos)</label>

    <details class="avanzado">
      <summary>Exploración avanzada: cambiar parámetros</summary>
      <p class="muted nota">Al cambiar los parámetros, las métricas verificadas ya no corresponden. Úsalo para explorar, no para citar.</p>
      <div class="fila"><button class="btn" (click)="restablecer()">Restablecer valores recomendados</button></div>
      <div class="fila">
        @if (metodo() === 'dbscan' || metodo() === 'gi' || metodo() === 'kde') {
          <label>{{ metodo() === 'gi' ? 'Radio del vecindario' : metodo() === 'kde' ? 'Ancho del suavizado' : 'Distancia máxima entre vecinos' }}: <strong>{{ nf1(eps()) }} km</strong>
            <input type="range" min="0.1" max="3" step="0.05" [value]="eps()" (input)="eps.set(+$any($event.target).value)"></label>
        }
        @if (metodo() === 'dbscan') {
          <label>Puntos mínimos en el vecindario: <strong>{{ minMuestras() }}</strong>
            <input type="range" min="2" max="60" step="1" [value]="minMuestras()" (input)="minMuestras.set(+$any($event.target).value)"></label>
        }
      </div>
      <div class="fila">
        <label class="chk"><input type="checkbox" [checked]="colapsar()" (change)="colapsar.set($any($event.target).checked)"> Cada ubicación distinta cuenta una vez</label>
      </div>
    </details>
  </div>

  <section class="card comp">
    <h2>Comparación de los métodos con las mismas métricas</h2>
    <p class="muted nota">Calcula cinco métodos (los tres de arriba, más HDBSCAN y K-means como referencia) con sus parámetros por defecto sobre los homicidios que pasan los filtros. Tarda alrededor de un minuto.</p>
    <button class="btn" (click)="comparar()" [disabled]="comparando()">{{ comparando() ? 'Calculando…' : (comp() ? 'Recalcular' : 'Comparar los cinco métodos') }}</button>
    @if (errorComp()) { <p class="aviso">{{ errorComp() }}</p> }
    @if (comp(); as c) {
      <div class="tabla-wrap">
        <table>
          <thead><tr><th>Método</th><th class="n">Grupos</th><th class="n">Ruido</th><th class="n" title="Mayor es mejor">Silueta</th><th class="n" title="Menor es mejor">Davies-Bouldin</th><th class="n" title="Mayor es mejor">Calinski-Harabasz</th>
            <th class="n" title="Mayor es mejor, para grupos por densidad. Promedio de 5 desempates aleatorios">DBCV</th><th class="n" title="1 = idéntico">Estabilidad (ARI)</th><th class="n">Área (km²)</th><th class="n">Captura posterior</th><th class="n" title="Captura relativa al área cubierta; 1 = como al azar">PAI</th></tr></thead>
          <tbody>
            @for (m of c.metodos; track m.metodo) {
              @if (m.error) { <tr><td>{{ m.nombre }}</td><td colspan="10" class="muted">{{ m.error }}</td></tr> } @else {
                <tr [class.sel]="m.metodo === metodo()">
                  <td>{{ m.nombre }}</td><td class="n">{{ f0(m.n_grupos!) }}</td><td class="n">{{ nf1(m.ruido_pct!) }} %</td>
                  <td class="n">{{ m.silueta != null ? nf2(m.silueta) : '—' }}</td><td class="n">{{ m.davies_bouldin != null ? nf2(m.davies_bouldin) : '—' }}</td>
                  <td class="n">{{ m.calinski_harabasz != null ? f0(m.calinski_harabasz) : '—' }}</td><td class="n">{{ m.dbcv != null ? nf2(m.dbcv) : '—' }}</td>
                  <td class="n">{{ m.ari_movimiento != null ? nf2(m.ari_movimiento) : '—' }}</td><td class="n">{{ m.area_km2 != null ? f0(m.area_km2) : '—' }}</td>
                  <td class="n">{{ m.captura_zonas_pct != null ? nf1(m.captura_zonas_pct) + ' %' : '—' }}</td><td class="n">{{ m.pai != null ? nf1(m.pai) : '—' }}</td>
                </tr>
              }
            }
          </tbody>
        </table>
      </div>
      <p class="muted nota">
        <strong>Cómo leer la tabla.</strong> Silueta, Davies-Bouldin y Calinski-Harabasz miden qué tan compactos y separados están los grupos; suponen grupos redondos y se calculan sin el ruido, así que no se pueden comparar de forma estricta entre métodos distintos.
        DBCV es la versión adecuada para grupos por densidad. La estabilidad compara el resultado al mover los puntos 100 m. «Captura posterior» y PAI usan las zonas del primer 70 % del periodo y los homicidios del 30 % final: el PAI es la captura dividida por la fracción del país que cubren las zonas (1 equivale a un mapa al azar).
        K-means saca silueta alta (0,63) pero cubre 148.000 km² y su PAI es cercano a 1: separa regiones, no puntos calientes.
      </p>
    }
  </section>

  <section class="grid-kpi" aria-label="Indicadores">
    <div class="card kpi"><div class="v">{{ r() ? f0(r()!.n_eventos) : '—' }}</div><div class="l">homicidios con coordenada, en {{ r() ? f0(r()!.n_puntos) : '—' }} {{ colapsar() ? 'ubicaciones distintas' : 'puntos' }}</div></div>
    <div class="card kpi"><div class="v">{{ r() ? f0(r()!.n_grupos) : '—' }}</div><div class="l">grupos encontrados</div></div>
    <div class="card kpi"><div class="v">{{ r() ? nf1(r()!.ruido_pct) + ' %' : '—' }}</div><div class="l">de los homicidios fuera de todo grupo (ruido)</div></div>
    <div class="card kpi"><div class="v">{{ r() && r()!.metricas.ari_estabilidad != null ? nf2(r()!.metricas.ari_estabilidad!) : '—' }}</div><div class="l">estabilidad (ARI) al mover los puntos 0,1 km</div></div>
  </section>

  <section class="dos">
    <div class="card mapa">
      @if (cargando()) { <p class="muted nota flota">Calculando grupos…</p> }
      @if (geo(); as g) {
        @if (r(); as d) { <app-mapa-agrupamiento [puntos]="d.geojson_puntos" [zonas]="d.geojson_zonas" [grupos]="d.grupos" [contorno]="g" [ajustar]="!!fil.provincia()" [foco]="foco()" /> }
      }
    </div>
    <div class="lado">
      <div class="card">
        <h2>Evaluación del agrupamiento</h2>
        @if (r(); as d) {
          @if (d.metricas.dbcv != null) {
            <h3>Para grupos por densidad</h3>
            <dl class="metr">
              <dt>DBCV (−1 a 1, mayor es mejor)</dt><dd>{{ nf2(d.metricas.dbcv!) }}@if (d.metricas.dbcv_rango) { <span class="muted"> ({{ nf2(d.metricas.dbcv_rango[0]) }} a {{ nf2(d.metricas.dbcv_rango[1]) }})</span> }</dd>
              <dt>Estabilidad al mover 100 m (ARI)</dt><dd>{{ nf2(d.metricas.estabilidad!.movimiento.media) }} ± {{ nf2(d.metricas.estabilidad!.movimiento.de) }}</dd>
              <dt>Estabilidad al quitar el 20 % (ARI)</dt><dd>{{ nf2(d.metricas.estabilidad!.submuestra.media) }} ± {{ nf2(d.metricas.estabilidad!.submuestra.de) }}</dd>
            </dl>
            <p class="muted nota">{{ interpretaDbcv(d.metricas.dbcv!) }} El ARI es la media de {{ d.metricas.estabilidad!.repeticiones }} repeticiones (1 = idéntico).</p>
          } @else {
            <p class="muted nota">Activa «Evaluación ampliada» para calcular DBCV, estabilidad y validez temporal.</p>
          }
          @if (d.validez_temporal; as v) {
            <h3>Validez temporal</h3>
            @if (v.error) { <p class="muted nota">{{ v.error }}</p> } @else {
              <dl class="metr">
                <dt>Zonas de {{ v.inicio }} a {{ v.corte }}, probadas con {{ f0(v.n_prueba) }} homicidios posteriores</dt><dd></dd>
                <dt>Caen dentro de las zonas ({{ f0(v.area_km2) }} km²)</dt><dd>{{ nf1(v.captura_zonas_pct) }} %</dd>
                <dt>Caen dentro de celdas de igual área</dt><dd>{{ v.comparable ? nf1(v.captura_celdas_pct) + ' %' : 'no comparable' }}</dd>
                <dt>Diferencia (IC 95 %)</dt><dd>{{ v.comparable ? signo(v.diferencia_pp) + ' pp (' + nf1(v.ic95_pp[0]) + '; ' + nf1(v.ic95_pp[1]) + ')' : '—' }}</dd>
              </dl>
              <p class="muted nota">{{ v.comparable ? 'Las celdas de 0,5 km más densas del primer tramo, hasta sumar la misma área, son la referencia. El intervalo viene de remuestrear los homicidios de prueba; es una sola partición temporal.' : 'Las zonas cubren tanta área que no hay celdas suficientes para comparar: la captura alta no es informativa.' }}</p>
            }
          }
          <h3>Métricas clásicas</h3>
          <dl class="metr">
            <dt>Silueta</dt><dd>{{ d.metricas.silhouette != null ? nf2(d.metricas.silhouette) : '—' }}</dd>
            <dt>Davies-Bouldin</dt><dd>{{ d.metricas.davies_bouldin != null ? nf2(d.metricas.davies_bouldin) : '—' }}</dd>
            <dt>Calinski-Harabasz</dt><dd>{{ d.metricas.calinski_harabasz != null ? f0(d.metricas.calinski_harabasz) : '—' }}</dd>
          </dl>
          <p class="muted nota">Suponen grupos compactos y redondos y se calculan sin el ruido, así que con DBSCAN y HDBSCAN pueden engañar y no son comparables entre métodos. Davies-Bouldin: menor es mejor. DBCV es el promedio de 5 desempates aleatorios del árbol de expansión (entre paréntesis, el mínimo y el máximo) y usa hasta {{ f0(d.metricas.dbcv_n ?? 8000) }} puntos agrupados.</p>
        }
      </div>
    </div>
  </section>
  @if (r(); as d) {
    <section class="card tabla-grupos">
      <h2>Grupos con más homicidios y su perfil</h2>
      <div class="tabla-wrap">
        <table>
          <thead><tr><th>Grupo</th><th class="n">Homicidios</th><th class="n">Área (km²)</th><th class="n">Por km²</th><th class="n">Arma de fuego</th><th class="n">De noche</th><th>Motivo principal</th></tr></thead>
          <tbody>
            @if (d.perfil_global; as pg) {
              <tr class="ref"><td>Todos los homicidios</td><td class="n">{{ f0(d.n_eventos) }}</td><td class="n">—</td><td class="n">—</td><td class="n">{{ nf1(pg.pct_fuego) }} %</td><td class="n">{{ nf1(pg.pct_noche) }} %</td><td>{{ mot(pg.motivo_principal) }} ({{ nf1(pg.pct_motivo_principal ?? 0) }} %)</td></tr>
            }
            @for (gr of d.grupos.slice(0, 15); track gr.id) {
              <tr class="clic" tabindex="0" (click)="enfocar(gr.id)" (keydown.enter)="enfocar(gr.id)">
                <td>{{ gr.id }}</td><td class="n">{{ f0(gr.homicidios) }}</td><td class="n">{{ nf1(gr.area_km2) }}</td>
                <td class="n">{{ gr.densidad != null ? f0(gr.densidad) : '—' }}</td>
                <td class="n">{{ gr.perfil ? nf1(gr.perfil.pct_fuego) + ' %' : '—' }}</td><td class="n">{{ gr.perfil ? nf1(gr.perfil.pct_noche) + ' %' : '—' }}</td>
                <td>{{ gr.perfil ? mot(gr.perfil.motivo_principal) + ' (' + nf1(gr.perfil.pct_motivo_principal ?? 0) + ' %)' : '—' }}</td>
              </tr>
            }
          </tbody>
        </table>
      </div>
      <p class="muted nota">Haz clic en una fila para acercar el mapa al grupo. Se muestran los 15 mayores de {{ f0(d.n_grupos) }}. {{ nota_contorno() }} El perfil usa los homicidios del grupo; compáralo con la primera fila (todos los homicidios con coordenada): un grupo se distingue por diferir de ella y no por su valor absoluto. Con pocos homicidios los porcentajes son poco fiables.</p>
    </section>
  }
  `,
  styles: [`
    .controles { margin: 10px 0 14px; display: flex; flex-direction: column; gap: 10px; }
    .fila { display: flex; flex-wrap: wrap; gap: 18px; align-items: center; }
    .fila label { display: flex; flex-direction: column; gap: 2px; font-size: 13px; color: var(--text-secondary); min-width: 230px; }
    .fila label input[type=range] { width: 100%; accent-color: var(--accent); }
    .fila label.chk { flex-direction: row; align-items: center; gap: 6px; min-width: 0; }
    .dos { display: grid; grid-template-columns: minmax(0, 1fr) 340px; gap: 14px; margin-top: 14px; }
    .mapa { padding: 8px; height: 680px; position: relative; }
    .flota { position: absolute; z-index: 2; top: 14px; left: 18px; margin: 0; background: var(--surface-1); padding: 3px 8px; border-radius: 3px; border: 1px solid var(--border); }
    .lado { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
    h2 { font-size: 15px; margin: 0 0 6px; }
    h3 { font-size: 13px; margin: 12px 0 4px; }
    details.avanzado { border-top: 1px solid var(--border); padding-top: 8px; } details.avanzado summary { cursor: pointer; font-size: 13px; color: var(--text-secondary); margin-bottom: 8px; }
    .comp { margin: 14px 0; } .comp .btn { margin: 4px 0 10px; } tr.sel td { background: var(--surface-2); }
    .tabla-grupos { margin-top: 14px; }
    .tabla-wrap { max-height: 460px; overflow: auto; }
    tr.ref td { font-weight: 600; background: var(--surface-2); }
    table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
    th { text-align: left; font-weight: 600; color: var(--text-secondary); border-bottom: 1px solid var(--border); padding: 4px 6px; position: sticky; top: 0; background: var(--surface-1); }
    td { padding: 4px 6px; border-bottom: 1px solid var(--grid); }
    .n { text-align: right; }
    tr.clic { cursor: pointer; } tr.clic:hover, tr.clic:focus { background: var(--surface-2); outline: none; }
    .metr { display: grid; grid-template-columns: 1fr auto; gap: 2px 12px; margin: 0 0 8px; font-size: 13px; }
    .metr dt { color: var(--text-secondary); } .metr dd { margin: 0; text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; }
    @media (max-width: 1000px) { .dos { grid-template-columns: 1fr; } .mapa { height: 520px; } }
  `]
})
export class Agrupamiento {
  private static EPS: Record<string, number> = { dbscan: 1.2, gi: 1.5, kde: 2.0 };
  private api = inject(Api);
  fil = inject(Filtros);
  f0 = (n: number) => nf0.format(n);
  nf1 = (n: number) => nf.format(n);
  nf2 = (n: number) => n.toLocaleString('es-EC', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  metodo = signal<Metodo>('dbscan');
  eps = signal(1.2);
  minMuestras = signal(10);
  colapsar = signal(true);
  estabilidad = signal(true);

  r = signal<RespAgrupamiento | null>(null);
  geo = signal<any>(null);
  cargando = signal(false);
  error = signal('');
  foco = signal<{ id: number; t: number } | null>(null);
  private ultimo = 0;
  private espera: any;

  constructor() {
    const qp = inject(ActivatedRoute).snapshot.queryParamMap;
    const m = qp.get('metodo'); if (m === 'dbscan' || m === 'gi' || m === 'kde') { this.metodo.set(m); this.restablecer(); }
    if (qp.get('estab') === '0') this.estabilidad.set(false);
    this.api.geo().subscribe({ next: x => this.geo.set(x), error: e => this.error.set(e.message) });
    effect(() => {
      const q: Record<string, string> = { ...this.fil.query(), metodo: this.metodo(), colapsar: String(this.colapsar()), estabilidad: String(this.estabilidad()) };
      q['eps_km'] = String(this.eps());
      if (this.metodo() === 'gi') q['gi_z'] = '3.29';
      if (this.metodo() === 'dbscan') q['min_muestras'] = String(this.minMuestras());
      clearTimeout(this.espera);
      this.espera = setTimeout(() => this.pedir(q), 350);
    });
  }

  private pedir(q: Record<string, string>) {
    const id = ++this.ultimo;
    this.cargando.set(true);
    this.api.agrupamiento(q).subscribe({
      next: x => { if (id === this.ultimo) { this.r.set(x); this.cargando.set(false); this.error.set(''); } },
      error: e => {
        if (id !== this.ultimo) return;
        this.cargando.set(false);
        this.error.set(e?.error?.detail && typeof e.error.detail === 'string' ? e.error.detail : `No se pudo calcular el agrupamiento (${e.message}).`);
      }
    });
  }

  mot = (g: string | null) => g ? (GRUPOS_MOTIVO.find(x => x.v === g)?.t.split(',')[0] ?? g) : '—';
  nota_contorno() {
    return 'El contorno naranja es la unión de discos alrededor de los puntos del grupo, así que sigue su forma real (puede tener varias partes). No es un límite administrativo.';
  }

  signo = (v: number) => (v > 0 ? '+' : '') + nf.format(v);
  interpretaDbcv(v: number) {
    if (v >= 0.5) return 'Grupos bien separados y densos por dentro.';
    if (v >= 0.2) return 'Separación moderada: los grupos se tocan o se funden en parte.';
    if (v >= -0.1) return 'Casi sin separación por densidad: los grupos no se distinguen claramente de su entorno.';
    return 'Negativo: los grupos mezclan zonas separadas o parten zonas continuas.';
  }

  comp = signal<RespComparacion | null>(null);
  comparando = signal(false);
  errorComp = signal('');
  comparar() {
    this.comparando.set(true); this.errorComp.set('');
    this.api.comparacion(this.fil.query()).subscribe({
      next: x => { this.comp.set(x); this.comparando.set(false); },
      error: e => { this.comparando.set(false); this.errorComp.set(`No se pudo calcular la comparación (${e.message}).`); }
    });
  }

  elegir(m: Metodo) { this.metodo.set(m); this.restablecer(); }
  restablecer() {
    this.eps.set(Agrupamiento.EPS[this.metodo()]); this.minMuestras.set(10); this.colapsar.set(true);
  }
  recomendados() {
    switch (this.metodo()) {
      case 'dbscan': return 'distancia 1,2 km y 10 puntos mínimos';
      case 'kde': return 'suavizado de 2 km y zonas con el 50 % de los homicidios';
      case 'gi': return 'radio de 1,5 km, celdas de 0,5 km y z ≥ 3,29 (99,9 %)';
      default: return '';
    }
  }

  enfocar(id: number) { this.foco.set({ id, t: Date.now() }); }

  explicacion() {
    switch (this.metodo()) {
      case 'dbscan': return 'DBSCAN une los puntos que tienen al menos el mínimo de vecinos a menos de la distancia elegida. Los puntos aislados quedan como ruido (gris). Con una distancia pequeña aparecen muchos grupos pequeños; con una grande se funden.';
      case 'gi': return 'Getis-Ord Gi* divide el país en celdas de 0,5 km, suma los homicidios en el vecindario de cada celda y la marca como punto caliente si esa suma es estadísticamente alta (z ≥ 3,29, confianza del 99,9 %). Las celdas calientes contiguas forman una zona. Es el método estándar para puntos calientes de delito.';
      case 'kde': return 'La densidad de núcleo suaviza los homicidios en un mapa continuo. El punto caliente son las celdas más densas que reúnen el 50 % de los homicidios. El ancho del suavizado controla qué tan grandes salen las zonas.';
      default: return '';
    }
  }
}
