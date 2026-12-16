import { Component, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Api, Canton, Punto, mesCorto, nf, nf0 } from '../api';
import { Mapa } from '../componentes/mapa';
import { SerieChart, SerieDef } from '../componentes/serie-chart';
import { Estado } from '../componentes/estado';

type Modo = 'color_actual' | 'color_pronosticado';

@Component({
  selector: 'app-observatorio',
  imports: [Mapa, SerieChart, Estado],
  template: `
  <h1>Mapa y semáforo de violencia letal</h1>
  <p class="muted">Semáforo cantonal con corte a diciembre de 2025 y pronóstico para el primer trimestre de 2026. Los homicidios observados llegan a septiembre de 2026.</p>

  @if (error()) { <p class="aviso">No se pudo leer la API ({{ error() }}). Inicia el servidor con <code>python -m uvicorn api.main:app --port 8000</code>.</p> }

  <div class="filters" role="group" aria-label="Filtros">
    <label>Provincia
      <select (change)="provincia.set($any($event.target).value)">
        <option value="">Todo el país</option>
        @for (p of provincias(); track p.id) { <option [value]="p.id">{{ p.nombre }}</option> }
      </select></label>
    <span class="grupo" role="group" aria-label="Qué color mostrar">
      <button class="btn" [attr.aria-pressed]="modo() === 'color_actual'" (click)="modo.set('color_actual')">Color actual</button>
      <button class="btn" [attr.aria-pressed]="modo() === 'color_pronosticado'" (click)="modo.set('color_pronosticado')">Color pronosticado</button>
    </span>
    <span class="grupo" role="group" aria-label="Vista">
      <button class="btn" [attr.aria-pressed]="vista() === 'mapa'" (click)="vista.set('mapa')">Mapa</button>
      <button class="btn" [attr.aria-pressed]="vista() === 'tabla'" (click)="vista.set('tabla')">Tabla</button>
    </span>
  </div>

  <section class="grid-kpi" aria-label="Indicadores">
    <div class="card kpi"><div class="v">{{ ultimo() ? f0(ultimo()!.total) : '—' }}</div><div class="l">Homicidios en {{ ultimo() ? mes(ultimo()!.mes) : '' }}</div></div>
    <div class="card kpi"><div class="v">{{ variacion() }}</div><div class="l">frente al mismo mes del año anterior ({{ previo() ? f0(previo()!.total) : '—' }})</div></div>
    <div class="card kpi"><div class="v"><app-estado color="rojo" /></div><div class="l">{{ conteo().rojo }} cantones{{ provincia() ? ' en la provincia' : '' }}</div></div>
    <div class="card kpi"><div class="v"><app-estado color="ambar" /></div><div class="l">{{ conteo().ambar }} cantones</div></div>
    <div class="card kpi"><div class="v"><app-estado color="verde" /></div><div class="l">{{ conteo().verde }} cantones</div></div>
  </section>

  @if (vista() === 'mapa') {
    <section class="dos">
      <div class="card mapa">
        @if (geo(); as g) { <app-mapa [geo]="g" [modo]="modo()" [provincia]="provincia()" (abrir)="ir($event)" /> }
        <p class="muted nota">Galápagos no aparece en el encuadre; está en la tabla. Haz clic en un cantón para ver su ficha.</p>
      </div>
      <div class="card">
        <h2>Mayor tasa pronosticada</h2>
        <ol class="top">
          @for (c of top(); track c.canton_id) {
            <li><a [href]="'/canton/' + c.canton_id" (click)="$event.preventDefault(); ir(c.canton_id)">{{ c.canton }}</a>
              <span class="muted">{{ c.provincia }}</span>
              <span class="r">{{ c.tasa_pronosticada != null ? f1(c.tasa_pronosticada) : '—' }}</span></li>
          }
        </ol>
        <p class="muted nota">Tasa anualizada por 100.000 habitantes, pronóstico del primer trimestre de 2026.</p>
      </div>
    </section>
  } @else {
    <section class="card tabla">
      <table>
        <caption class="muted" style="text-align:left;padding-bottom:6px">{{ filtrados().length }} cantones, ordenados por tasa pronosticada</caption>
        <thead><tr><th>Cantón</th><th>Provincia</th><th>Actual</th><th>Pronosticado</th><th class="num">Tasa 12 meses</th><th class="num">Tasa pronosticada</th><th class="num">Esperados 2026-T1</th></tr></thead>
        <tbody>
          @for (c of ordenados(); track c.canton_id) {
            <tr class="link" tabindex="0" (click)="ir(c.canton_id)" (keydown.enter)="ir(c.canton_id)">
              <td>{{ c.canton }}</td><td>{{ c.provincia }}</td>
              <td><app-estado [color]="c.color_actual" /></td><td><app-estado [color]="c.color_pronosticado" /></td>
              <td class="num">{{ c.tasa_obs_12m != null ? f1(c.tasa_obs_12m) : '—' }}</td>
              <td class="num">{{ c.tasa_pronosticada != null ? f1(c.tasa_pronosticada) : '—' }}</td>
              <td class="num">{{ c.homicidios_esperados != null ? f1(c.homicidios_esperados) : '—' }}</td>
            </tr>
          }
        </tbody>
      </table>
    </section>
  }

  <section class="card serie">
    <h2>Homicidios mensuales en todo el país</h2>
    <div class="alto"><app-serie-chart [datos]="nacional()" [series]="serieNac" etiqueta="Homicidios mensuales en el país, enero de 2014 a septiembre de 2026" /></div>
  </section>
  `,
  styles: [`
    .grupo { display: inline-flex; gap: 4px; } label { display: inline-flex; gap: 6px; align-items: center; color: var(--text-secondary); }
    .grid-kpi { margin-bottom: 14px; } .dos { display: grid; grid-template-columns: 2fr 1fr; gap: 14px; margin-bottom: 14px; }
    .mapa { display: flex; flex-direction: column; min-height: 540px; } .mapa app-mapa { flex: 1; min-height: 480px; }
    .nota { font-size: 12px; margin: 8px 0 0; } .top { margin: 0; padding-left: 20px; } .top li { padding: 3px 0; }
    .top .r { float: right; font-variant-numeric: tabular-nums; font-weight: 600; } .top .muted { margin-left: 6px; font-size: 12px; }
    .tabla { max-height: 640px; overflow: auto; margin-bottom: 14px; } .serie .alto { height: 300px; } .serie { margin-bottom: 14px; }
    @media (max-width: 900px) { .dos { grid-template-columns: 1fr; } }
  `]
})
export class Observatorio {
  private api = inject(Api); private router = inject(Router);
  cantones = signal<Canton[]>([]); geo = signal<any>(null); nacional = signal<Punto[]>([]); error = signal('');
  provincia = signal(''); modo = signal<Modo>('color_actual'); vista = signal<'mapa' | 'tabla'>('mapa');
  serieNac: SerieDef[] = [{ key: 'total', nombre: 'Homicidios', token: '--series-1' }];
  f0 = (x: number) => nf0.format(x); f1 = (x: number) => nf.format(x); mes = mesCorto;

  provincias = computed(() => {
    const m = new Map<string, string>(); for (const c of this.cantones()) if (c.provincia) m.set(c.provincia_id, c.provincia);
    return [...m].map(([id, nombre]) => ({ id, nombre })).sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'));
  });
  filtrados = computed(() => this.cantones().filter(c => !this.provincia() || c.provincia_id === this.provincia()));
  ordenados = computed(() => [...this.filtrados()].sort((a, b) => (b.tasa_pronosticada ?? -1) - (a.tasa_pronosticada ?? -1)));
  top = computed(() => this.ordenados().slice(0, 12));
  conteo = computed(() => { const r = { verde: 0, ambar: 0, rojo: 0 }; for (const c of this.filtrados()) { const k = c[this.modo()]; if (k) r[k]++; } return r; });
  ultimo = computed(() => this.nacional().at(-1)); previo = computed(() => this.nacional().at(-13));
  variacion = computed(() => { const u = this.ultimo(), p = this.previo(); if (!u || !p || !p.total) return '—'; const v = (u.total / p.total - 1) * 100; return (v > 0 ? '+' : '') + nf.format(v) + ' %'; });

  constructor() {
    const e = (x: any) => this.error.set(x?.message ?? 'error');
    this.api.cantones().subscribe({ next: x => this.cantones.set(x), error: e });
    this.api.geo().subscribe({ next: x => this.geo.set(x), error: e });
    this.api.serieNacional().subscribe({ next: x => this.nacional.set(x), error: e });
  }
  ir(id: string) { this.router.navigate(['/canton', id]); }
}