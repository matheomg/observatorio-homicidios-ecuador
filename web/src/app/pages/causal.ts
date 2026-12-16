import { Component, computed, inject, signal } from '@angular/core';
import { Api, Criterio, Resultado, nf } from '../api';
import { ForestChart, Fila } from '../componentes/forest-chart';

export const PICKS: { etiqueta: string; grupo: string; analisis: string; sub: string }[] = [
  { etiqueta: 'Total semanal, diseño principal', grupo: 'D7', analisis: 'total_semanal', sub: 'agrupado' },
  { etiqueta: 'Total semanal frente a excepción sin toque (M1)', grupo: 'M1', analisis: 'toque_vs_excepcion_sin_toque', sub: 'agrupado' },
  { etiqueta: 'Razón noche/día, triple diferencia', grupo: 'TRIPLE', analisis: 'triple_diferencia', sub: 'principal (errores por canton)' },
  { etiqueta: 'Razón noche/día, razón de razones', grupo: 'D2', analisis: 'razon_de_razones_haldane', sub: 'efectos fijos' },
  { etiqueta: 'Desplazamiento a vecinos (positivo = desplazamiento)', grupo: 'M2', analisis: 'desplazamiento_a_vecinos', sub: 'vecinos frente a lejanos' },
  { etiqueta: 'Placebo: homicidios diurnos 8:00 a 17:00', grupo: 'M4', analisis: 'noche_frente_a_dia', sub: 'dia 8-17' },
  { etiqueta: 'Llamadas de extorsión (ECU911)', grupo: 'M8', analisis: 'extorsion_ecu911', sub: 'llamadas de extorsion' }
];
export const pct = (r: Resultado, x: number) => (r.medida === 'razon_razones' ? x - 1 : Math.exp(x) - 1) * 100;

@Component({
  selector: 'app-causal',
  imports: [ForestChart],
  template: `
  <h1>Toques de queda y homicidios: resultados causales</h1>
  <p class="aviso"><strong>Nivel de evidencia: exploratorio o sugerente.</strong> Ninguna cifra es confirmatoria hasta la prueba con el Decreto 519.
  Se mide el total de homicidios intencionales, no crimen organizado, y el efecto es el del toque junto con el paquete de medidas del estado de excepción.
  Tampoco se descarta que parte de la caída nocturna sea un cambio en cómo se registra la hora.</p>

  @if (error()) { <p class="aviso">{{ error() }}</p> }

  <section class="card" style="margin-top:14px">
    <h2>Efectos estimados, con intervalo de confianza del 95 %</h2>
    <p class="muted">Cambio porcentual. La línea punteada es «sin efecto». Los placebos y el desplazamiento se incluyen aunque no sean resultados favorables.</p>
    @if (filas().length) { <app-forest-chart [filas]="filas()" /> }
  </section>

  <section class="card" style="margin-top:14px">
    <h2>Criterios fijados de antemano</h2>
    <table>
      <thead><tr><th>Análisis</th><th>Resultado</th><th>Línea original</th></tr></thead>
      <tbody>
        @for (k of criterios(); track k.id) {
          <tr><td>{{ k.analisis }}</td>
            <td>{{ k.cumple === true ? '✓ Se cumple' : k.cumple === false ? '✗ No se cumple' : '— Informativo' }}</td>
            <td class="muted" [title]="k.fuente_archivo + ', línea ' + k.linea_origen">{{ k.texto_original }}</td></tr>
        }
      </tbody>
    </table>
  </section>

  <section class="card" style="margin-top:14px; margin-bottom:14px">
    <h2>Todas las estimaciones ({{ visibles().length }})</h2>
    <div class="filters">
      <label class="muted">Grupo <select (change)="grupo.set($any($event.target).value)"><option value="">Todos</option>@for (g of grupos(); track g) { <option [value]="g">{{ g }}</option> }</select></label>
    </div>
    <div class="scroll"><table>
      <thead><tr><th>Grupo</th><th>Análisis</th><th>Detalle</th><th class="num">Estimador</th><th class="num">IC 95 %</th><th class="num">Efecto</th><th>Estatus</th><th>Fuente</th></tr></thead>
      <tbody>
        @for (r of visibles(); track r.id) {
          <tr><td>{{ r.grupo }}</td><td>{{ r.analisis }}</td><td>{{ r.subanalisis }}</td>
            <td class="num">{{ r.estimador != null ? f3(r.estimador) : '—' }}</td>
            <td class="num">{{ r.ic95_lo != null ? f3(r.ic95_lo) + ' a ' + f3(r.ic95_hi!) : '—' }}</td>
            <td class="num">{{ r.efecto_pct != null ? f(r.efecto_pct) + ' %' : '—' }}</td>
            <td>{{ r.estatus }}</td><td class="muted" [title]="r.texto_original">{{ r.fuente_archivo.split('/').pop() }}:{{ r.linea_origen }}</td></tr>
        }
      </tbody>
    </table></div>
  </section>
  `,
  styles: [`.scroll { max-height: 520px; overflow: auto; } td { font-size: 13px; }`]
})
export class CausalPage {
  private api = inject(Api);
  res = signal<Resultado[]>([]); criterios = signal<Criterio[]>([]); error = signal(''); grupo = signal('');
  f = (x: number) => nf.format(x);
  f3 = (x: number) => x.toLocaleString('es-EC', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
  grupos = computed(() => [...new Set(this.res().map(r => r.grupo))]);
  visibles = computed(() => this.res().filter(r => !this.grupo() || r.grupo === this.grupo()));
  filas = computed<Fila[]>(() => PICKS.flatMap(p => {
    const r = this.res().find(x => x.grupo === p.grupo && x.analisis === p.analisis && x.subanalisis === p.sub);
    return r && r.estimador != null && r.ic95_lo != null && r.ic95_hi != null ? [{ etiqueta: p.etiqueta, est: pct(r, r.estimador), lo: pct(r, r.ic95_lo), hi: pct(r, r.ic95_hi) }] : [];
  }));
  constructor() {
    const e = () => this.error.set('No se pudo leer la API.');
    this.api.resultados().subscribe({ next: x => this.res.set(x), error: e });
    this.api.criterios().subscribe({ next: x => this.criterios.set(x), error: e });
  }
}