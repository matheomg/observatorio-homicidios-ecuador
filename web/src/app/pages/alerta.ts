import { Component, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { API, nf, nf0 } from '../api';
import { RocChart } from '../componentes/roc-chart';

interface Mm { nombre: string; umbral: number; auc: number; pr_auc: number; precision: number; recall: number; especificidad: number; f1: number; exactitud: number; matriz: { tn: number; fp: number; fn: number; tp: number }; roc?: number[][]; }
interface Tres { exactitud: number; f1_macro: number; matriz?: number[][]; }
interface Anio {
  anio: number; rol: string; n: number; trimestres: number; tasa_rojo: number; exactitud_siempre_no: number;
  ic_auc: Record<string, [number, number]>; modelos: Record<string, Mm>; tres_clases: Record<string, Tres>; ranking: Record<string, Record<string, number>>;
}
interface Sens { corte: number; anios: Record<string, { tasa_base: number; auc: number; auc_regla: number; f1: number }>; }
interface Riesgo { canton_id: string; canton: string; prob_rojo: number; tasa_ultimo_trimestre: number; }
interface Resp {
  evento: string; unidad: string; cortes: { verde: number; rojo: number }; cantones: number; umbral_elegido_en: number; anios: Anio[]; sensibilidad: Sens[];
  proximo_trimestre: { etiqueta: string; cantones_en_riesgo: Riesgo[]; n_rojo_esperado: number };
}

@Component({
  selector: 'app-alerta',
  imports: [RocChart],
  template: `
  <h1>Alerta trimestral por cantón</h1>
  <p class="muted">Clasifica cada cantón, trimestre a trimestre, en <strong>«estará en rojo el trimestre siguiente»</strong> (tasa anualizada de 40 o más homicidios por 100.000 habitantes) o <strong>«no»</strong>.
  Los cortes de 10 y 40 son los del semáforo del estudio, fijados de antemano. Se compara con una regla simple: el promedio de los últimos cuatro trimestres.</p>

  @if (error()) { <p class="aviso">{{ error() }}</p> }
  @if (r(); as d) {
    <div class="card">
      <div class="fila" role="group" aria-label="Año evaluado">
        <strong>Año evaluado</strong>
        <span class="grupo">
          @for (a of d.anios; track a.anio) { <button class="btn" [attr.aria-pressed]="anio() === a.anio" (click)="anio.set(a.anio)">{{ a.anio }} · {{ a.rol }}</button> }
        </span>
      </div>
      <p class="muted nota">El modelo se entrena solo con años anteriores al evaluado. El punto de corte de la alerta se eligió con 2024 y se aplicó sin cambios a 2025 y 2026. En {{ sel()!.anio }} hubo {{ f0(sel()!.n) }} cantones-trimestre
      ({{ d.cantones }} cantones, {{ sel()!.trimestres }} trimestres) y el {{ nf1(sel()!.tasa_rojo * 100) }} % estuvo en rojo.</p>
    </div>

    @if (sel(); as s) {
      <section class="grid-kpi" aria-label="Indicadores del modelo">
        <div class="card kpi"><div class="v">{{ nf2(s.modelos['modelo'].auc) }}</div><div class="l">AUC (IC 95 % {{ nf2(s.ic_auc['modelo'][0]) }}–{{ nf2(s.ic_auc['modelo'][1]) }}): probabilidad de que un cantón que sí llegó a rojo tenga mayor puntaje que uno que no</div></div>
        <div class="card kpi"><div class="v">{{ nf1(s.modelos['modelo'].recall * 100) }} %</div><div class="l">de los cantones que llegaron a rojo fueron alertados (recall)</div></div>
        <div class="card kpi"><div class="v">{{ nf1(s.modelos['modelo'].precision * 100) }} %</div><div class="l">de las alertas acertaron (precisión)</div></div>
        <div class="card kpi"><div class="v">{{ nf2(s.modelos['modelo'].f1) }}</div><div class="l">F1: equilibrio entre precisión y recall</div></div>
      </section>

      <section class="dos">
        <div class="card">
          <h2>Curva ROC, {{ s.anio }}</h2>
          <div class="roc"><app-roc-chart [curvas]="curvas()" /></div>
          <p class="muted nota">Cuanto más cerca de la esquina superior izquierda, mejor. La línea punteada es un clasificador al azar.</p>
        </div>
        <div class="card">
          <h2>Matriz de confusión: rojo o no rojo, {{ s.anio }}</h2>
          @let m = s.modelos['modelo'].matriz;
          <table class="mc">
            <thead><tr><th></th><th>Alerta</th><th>Sin alerta</th></tr></thead>
            <tbody>
              <tr><th>Estuvo en rojo</th><td class="ok">{{ f0(m.tp) }}<small>aciertos</small></td><td class="mal">{{ f0(m.fn) }}<small>no detectados</small></td></tr>
              <tr><th>No estuvo</th><td class="mal">{{ f0(m.fp) }}<small>falsas alarmas</small></td><td class="ok">{{ f0(m.tn) }}<small>aciertos</small></td></tr>
            </tbody>
          </table>
          <p class="muted nota">Exactitud {{ nf1(s.modelos['modelo'].exactitud * 100) }} % (decir siempre «no» daría {{ nf1(s.exactitud_siempre_no * 100) }} %). Especificidad {{ nf1(s.modelos['modelo'].especificidad * 100) }} %.</p>
        </div>
      </section>

      <div class="card">
        <h2>Modelo frente a la regla simple del promedio de 12 meses, {{ s.anio }}</h2>
        <div class="tabla-wrap">
          <table>
            <thead><tr><th>Métrica</th><th class="n">Modelo</th><th class="n">Promedio de 12 meses</th></tr></thead>
            <tbody>
              @for (f of filas(); track f.t) { <tr><td>{{ f.t }}</td><td class="n">{{ f.a }}</td><td class="n">{{ f.b }}</td></tr> }
              <tr><td>Diferencia de AUC con el promedio de 12 meses (IC 95 %)</td><td class="n" colspan="2">+{{ nf3(s.modelos['modelo'].auc - s.modelos['regla'].auc) }} ({{ nf3(s.ic_auc['diferencia'][0]) }}; {{ nf3(s.ic_auc['diferencia'][1]) }})</td></tr>
            </tbody>
          </table>
        </div>
        <p class="muted nota">Los intervalos remuestrean cantones completos, porque un mismo cantón aparece en todos los trimestres y esas observaciones no son independientes.</p>
      </div>
    }

    <div class="card">
      <h2>Cantones con mayor probabilidad de rojo en {{ d.proximo_trimestre.etiqueta }}</h2>
      <div class="tabla-wrap">
        <table>
          <thead><tr><th>Cantón</th><th class="n">Probabilidad de rojo</th><th class="n">Tasa del último trimestre (por 100.000)</th></tr></thead>
          <tbody>@for (x of d.proximo_trimestre.cantones_en_riesgo.slice(0, 10); track x.canton_id) { <tr><td>{{ x.canton }}</td><td class="n">{{ nf1(x.prob_rojo * 100) }} %</td><td class="n">{{ nf1(x.tasa_ultimo_trimestre) }}</td></tr> }</tbody>
        </table>
      </div>
      <p class="muted nota">Es un pronóstico, todavía sin resultado observado. Sumando las probabilidades se esperan unos {{ nf0(d.proximo_trimestre.n_rojo_esperado) }} cantones en rojo.</p>
    </div>

    <div class="card lectura">
      <h2>Cómo leerlo</h2>
      <ul>
        <li><strong>El corte no se eligió mirando estos resultados:</strong> es el del semáforo del estudio, y el AUC se mantiene entre 0,91 y 0,92 con cualquier corte de 20 a 80 por 100.000.</li>
        <li><strong>Usar la tasa por 100.000 fue lo que importó:</strong> con conteos de homicidios, un cantón grande aparece «alto» solo por su tamaño.</li>
        <li><strong>La ventaja sobre la regla simple es modesta:</strong> unos 0,02 a 0,03 de AUC, y en 2024 (validación) el intervalo incluye el cero. Casi todo lo que acierta el modelo viene de la persistencia de la violencia.</li>
        <li><strong>No sirve para repartir recursos:</strong> los 10 cantones de mayor riesgo capturan {{ nf1(sel()!.ranking['10']['modelo']) }} % de los homicidios del trimestre siguiente en {{ sel()!.anio }}, frente a {{ nf1(sel()!.ranking['10']['poblacion']) }} % de elegir los 10 más poblados. Mide probabilidad de rojo, no número de homicidios.</li>
        <li><strong>Límites:</strong> población de 2025 para todos los años; tasa trimestral directa, sin el suavizado del semáforo; 2026 cubre tres trimestres; una sola partición temporal.</li>
      </ul>
    </div>
  } @else if (!error()) { <p class="muted">Calculando métricas…</p> }
  `,
  styles: [`
    .fila { display: flex; flex-wrap: wrap; gap: 14px; align-items: center; }
    .dos { display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr); gap: 14px; margin: 14px 0; }
    .roc { height: 340px; }
    h2 { font-size: 15px; margin: 0 0 8px; }
    .card + .card { margin-top: 14px; } .dos .card + .card { margin-top: 0; }
    .tabla-wrap { overflow: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
    th { text-align: left; font-weight: 600; color: var(--text-secondary); border-bottom: 1px solid var(--border); padding: 5px 8px; }
    td { padding: 5px 8px; border-bottom: 1px solid var(--grid); }
    .n { text-align: right; } tr.sel td { font-weight: 600; background: color-mix(in srgb, var(--series-1, #257de0) 10%, transparent); }
    table.mc td { text-align: center; font-size: 20px; font-weight: 600; padding: 12px 8px; } table.mc small { display: block; font-size: 11px; font-weight: 400; color: var(--text-secondary); }
    table.mc td.ok { background: color-mix(in srgb, var(--series-1, #257de0) 14%, transparent); } table.mc td.mal { background: color-mix(in srgb, #dc3c3d 12%, transparent); }
    .lectura ul { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 6px; font-size: 14px; }
    @media (max-width: 900px) { .dos { grid-template-columns: 1fr; } }
  `]
})
export class Alerta {
  private http = inject(HttpClient);
  f0 = (n: number) => nf0.format(n); nf0 = (n: number) => nf0.format(Math.round(n)); nf1 = (n: number) => nf.format(n);
  nf2 = (n: number) => n.toLocaleString('es-EC', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  nf3 = (n: number) => n.toLocaleString('es-EC', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
  r = signal<Resp | null>(null);
  error = signal('');
  anio = signal(2026);
  sel = computed(() => this.r()?.anios.find(a => a.anio === this.anio()) ?? null);
  curvas = computed(() => { const s = this.sel(); return s ? [{ nombre: `Modelo (AUC ${this.nf2(s.modelos['modelo'].auc)})`, puntos: s.modelos['modelo'].roc! }, { nombre: `Promedio 12 meses (AUC ${this.nf2(s.modelos['regla'].auc)})`, puntos: s.modelos['regla'].roc! }] : []; });
  filas = computed(() => {
    const s = this.sel(); if (!s) return [];
    const a = s.modelos['modelo'], b = s.modelos['regla'], c = s.modelos['anterior'], p = (x: number) => this.nf1(x * 100) + ' %', d = (x: number) => this.nf3(x);
    return [
      { t: 'AUC', a: d(a.auc), b: d(b.auc), c: d(c.auc) }, { t: 'AUC de precisión–recall', a: d(a.pr_auc), b: d(b.pr_auc), c: d(c.pr_auc) },
      { t: 'Recall', a: p(a.recall), b: p(b.recall), c: p(c.recall) }, { t: 'Precisión', a: p(a.precision), b: p(b.precision), c: p(c.precision) },
      { t: 'F1', a: d(a.f1), b: d(b.f1), c: d(c.f1) }, { t: 'Especificidad', a: p(a.especificidad), b: p(b.especificidad), c: p(c.especificidad) },
      { t: 'Exactitud', a: p(a.exactitud), b: p(b.exactitud), c: p(c.exactitud) }
    ];
  });
  constructor() { this.http.get<Resp>(`${API}/alerta/canton`).subscribe({ next: x => this.r.set(x), error: e => this.error.set(`No se pudo cargar la alerta por cantón (${e?.error?.detail ?? e.message}).`) }); }
}
