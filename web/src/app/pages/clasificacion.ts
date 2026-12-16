import { Component, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { API, nf, nf0 } from '../api';
import { RocChart } from '../componentes/roc-chart';

interface ModeloM { nombre: string; umbral: number; auc: number; pr_auc: number; precision: number; recall: number; especificidad: number; f1: number; exactitud: number; brier: number | null; matriz: { tn: number; fp: number; fn: number; tp: number }; roc: number[][]; }
interface AnioM { anio: number; rol: string; n: number; tasa_positivos: number; exactitud_siempre_no: number; modelos: Record<string, ModeloM>; ic_auc: Record<string, [number, number]>; }
interface RespAlerta { evento: string; unidad: string; umbral_elegido_en: number; anios: AnioM[]; }

@Component({
  selector: 'app-clasificacion',
  imports: [RocChart],
  template: `
  <h1>Alerta mensual por subcircuito (clasificación)</h1>
  <p class="muted">Modelo supervisado que clasifica cada subcircuito policial, mes a mes, en <strong>«habrá al menos un homicidio el mes siguiente»</strong> o <strong>«no habrá»</strong>. Se compara con una regla simple: mirar el promedio de homicidios de los últimos 12 meses.</p>

  @if (error()) { <p class="aviso">{{ error() }}</p> }
  @if (r(); as d) {
    <div class="card">
      <div class="fila" role="group" aria-label="Año evaluado">
        <strong>Año evaluado</strong>
        <span class="grupo">
          @for (a of d.anios; track a.anio) { <button class="btn" [attr.aria-pressed]="anio() === a.anio" (click)="anio.set(a.anio)">{{ a.anio }} · {{ a.rol }}</button> }
        </span>
      </div>
      <p class="muted nota">El punto de corte (a partir de qué probabilidad se da la alerta) se eligió con 2024 y se aplicó sin cambios a 2025 y 2026, así que esos años no «ayudaron» a elegirlo. En {{ sel()!.anio }} hubo homicidio en el {{ nf1(sel()!.tasa_positivos * 100) }} % de los {{ f0(sel()!.n) }} subcircuito-mes.</p>
    </div>

    @if (sel(); as s) {
      <section class="grid-kpi" aria-label="Indicadores del modelo">
        <div class="card kpi"><div class="v">{{ nf2(s.modelos['modelo'].auc) }}</div><div class="l">AUC: probabilidad de que un subcircuito con homicidio reciba mayor puntaje que uno sin homicidio (IC 95 % {{ nf2(s.ic_auc['modelo'][0]) }}–{{ nf2(s.ic_auc['modelo'][1]) }})</div></div>
        <div class="card kpi"><div class="v">{{ nf1(s.modelos['modelo'].recall * 100) }} %</div><div class="l">de los subcircuitos que sí tuvieron homicidio fueron alertados (recall)</div></div>
        <div class="card kpi"><div class="v">{{ nf1(s.modelos['modelo'].precision * 100) }} %</div><div class="l">de las alertas acertaron (precisión): la otra mitad son falsas alarmas</div></div>
        <div class="card kpi"><div class="v">{{ nf2(s.modelos['modelo'].f1) }}</div><div class="l">F1: equilibrio entre precisión y recall</div></div>
      </section>

      <section class="dos">
        <div class="card">
          <h2>Curva ROC, {{ s.anio }}</h2>
          <div class="roc"><app-roc-chart [curvas]="curvas()" /></div>
          <p class="muted nota">Cuanto más se acerca la curva a la esquina superior izquierda, mejor. La línea punteada es un clasificador al azar (AUC 0,50).</p>
        </div>
        <div class="card">
          <h2>Matriz de confusión del modelo, {{ s.anio }}</h2>
          @let m = s.modelos['modelo'].matriz;
          <table class="mc">
            <thead><tr><th></th><th>Alerta</th><th>Sin alerta</th></tr></thead>
            <tbody>
              <tr><th>Hubo homicidio</th><td class="ok">{{ f0(m.tp) }}<small>aciertos</small></td><td class="mal">{{ f0(m.fn) }}<small>no detectados</small></td></tr>
              <tr><th>No hubo</th><td class="mal">{{ f0(m.fp) }}<small>falsas alarmas</small></td><td class="ok">{{ f0(m.tn) }}<small>aciertos</small></td></tr>
            </tbody>
          </table>
          <p class="muted nota">Especificidad: {{ nf1(s.modelos['modelo'].especificidad * 100) }} % de los subcircuitos sin homicidio no recibieron alerta.</p>
        </div>
      </section>

      <div class="card">
        <h2>Modelo frente a la regla simple, {{ s.anio }}</h2>
        <div class="tabla-wrap">
          <table>
            <thead><tr><th>Métrica</th><th class="n">Modelo final</th><th class="n">Promedio de 12 meses</th></tr></thead>
            <tbody>
              @for (f of filas(); track f.t) { <tr><td>{{ f.t }}</td><td class="n">{{ f.a }}</td><td class="n">{{ f.b }}</td></tr> }
              <tr><td>Diferencia de AUC (IC 95 %)</td><td class="n" colspan="2">+{{ nf3(s.modelos['modelo'].auc - s.modelos['base'].auc) }} ({{ nf3(s.ic_auc['diferencia'][0]) }}; {{ nf3(s.ic_auc['diferencia'][1]) }})</td></tr>
            </tbody>
          </table>
        </div>
        <p class="muted nota">Los intervalos remuestrean subcircuitos completos, porque un mismo subcircuito aparece todos los meses y esas observaciones no son independientes.</p>
      </div>

      <div class="card lectura">
        <h2>Cómo leerlo</h2>
        <ul>
          <li><strong>Las métricas son buenas en términos absolutos:</strong> AUC de {{ nf2(s.modelos['modelo'].auc) }} y recall de {{ nf2(s.modelos['modelo'].recall) }} en un evento que ocurre en uno de cada cuatro casos.</li>
          <li><strong>La ventaja sobre la regla simple es pequeña pero consistente:</strong> alrededor de 0,01 a 0,02 de AUC, con intervalo que no incluye cero en los tres años. Casi todo lo que acierta el modelo viene de la persistencia: los subcircuitos con homicidios recientes siguen teniéndolos.</li>
          <li><strong>No uses la exactitud.</strong> En {{ s.anio }} el modelo tiene {{ nf1(s.modelos['modelo'].exactitud * 100) }} %, y decir siempre «no habrá homicidio» da {{ nf1(s.exactitud_siempre_no * 100) }} %.</li>
          <li><strong>La precisión es baja:</strong> cerca de la mitad de las alertas no se cumplen. Sirve para priorizar atención, no para afirmar que ocurrirá un homicidio.</li>
          <li><strong>Límites:</strong> solo evalúa si hay al menos un homicidio, no cuántos; los pronósticos usan información hasta el mes anterior; 2026 cubre enero a septiembre.</li>
        </ul>
      </div>
    }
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
    .n { text-align: right; }
    table.mc td { text-align: center; font-size: 20px; font-weight: 600; padding: 12px 8px; } table.mc small { display: block; font-size: 11px; font-weight: 400; color: var(--text-secondary); }
    table.mc td.ok { background: color-mix(in srgb, var(--series-1, #257de0) 14%, transparent); } table.mc td.mal { background: color-mix(in srgb, #dc3c3d 12%, transparent); }
    .lectura ul { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 6px; font-size: 14px; }
    @media (max-width: 900px) { .dos { grid-template-columns: 1fr; } }
  `]
})
export class Clasificacion {
  private http = inject(HttpClient);
  f0 = (n: number) => nf0.format(n); nf1 = (n: number) => nf.format(n);
  nf2 = (n: number) => n.toLocaleString('es-EC', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  nf3 = (n: number) => n.toLocaleString('es-EC', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
  r = signal<RespAlerta | null>(null);
  error = signal('');
  anio = signal(2026);
  sel = computed(() => this.r()?.anios.find(a => a.anio === this.anio()) ?? null);
  curvas = computed(() => { const s = this.sel(); return s ? [{ nombre: `Modelo final (AUC ${this.nf2(s.modelos['modelo'].auc)})`, puntos: s.modelos['modelo'].roc }, { nombre: `Promedio 12 meses (AUC ${this.nf2(s.modelos['base'].auc)})`, puntos: s.modelos['base'].roc }] : []; });
  filas = computed(() => {
    const s = this.sel(); if (!s) return [];
    const a = s.modelos['modelo'], b = s.modelos['base'], p = (x: number) => this.nf1(x * 100) + ' %', d = (x: number) => this.nf3(x);
    return [
      { t: 'AUC', a: d(a.auc), b: d(b.auc) }, { t: 'AUC de precisión–recall', a: d(a.pr_auc), b: d(b.pr_auc) },
      { t: 'Recall', a: p(a.recall), b: p(b.recall) }, { t: 'Precisión', a: p(a.precision), b: p(b.precision) },
      { t: 'F1', a: d(a.f1), b: d(b.f1) }, { t: 'Especificidad', a: p(a.especificidad), b: p(b.especificidad) },
      { t: 'Exactitud (engañosa)', a: p(a.exactitud), b: p(b.exactitud) }, { t: 'Punto de corte (elegido en 2024)', a: d(a.umbral), b: d(b.umbral) }
    ];
  });
  constructor() { this.http.get<RespAlerta>(`${API}/clasificacion/alerta-mensual`).subscribe({ next: x => this.r.set(x), error: e => this.error.set(`No se pudo cargar la clasificación (${e.message}).`) }); }
}
