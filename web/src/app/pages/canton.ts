import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Api, Canton, Punto, mesCorto, nf, nf0 } from '../api';
import { SerieChart, SerieDef } from '../componentes/serie-chart';
import { Estado } from '../componentes/estado';

@Component({
  selector: 'app-canton',
  imports: [RouterLink, SerieChart, Estado],
  template: `
  <p><a routerLink="/modelos/semaforo">← Volver al mapa</a></p>
  @if (c(); as k) {
    <h1>{{ k.canton }}</h1>
    <p class="muted">{{ k.provincia }} · población 2025: {{ k.poblacion_2025 != null ? f0(k.poblacion_2025) : '—' }}</p>
    <section class="grid-kpi">
      <div class="card kpi"><div class="v"><app-estado [color]="k.color_actual" /></div><div class="l">Color actual (corte dic-2025)</div></div>
      <div class="card kpi"><div class="v"><app-estado [color]="k.color_pronosticado" /></div><div class="l">Color pronosticado 2026-T1</div></div>
      <div class="card kpi"><div class="v">{{ k.tasa_obs_12m != null ? f1(k.tasa_obs_12m) : '—' }}</div><div class="l">Tasa observada, 12 meses (por 100.000)</div></div>
      <div class="card kpi"><div class="v">{{ k.tasa_pronosticada != null ? f1(k.tasa_pronosticada) : '—' }}</div><div class="l">Tasa pronosticada 2026-T1 (anualizada)</div></div>
      <div class="card kpi"><div class="v">{{ k.homicidios_esperados != null ? f1(k.homicidios_esperados) : '—' }}</div><div class="l">Homicidios esperados en 2026-T1</div></div>
      <div class="card kpi"><div class="v">{{ k.alerta_ascenso ? 'Sí' : 'No' }}</div><div class="l">Alerta de ascenso de color</div></div>
    </section>
    <p class="muted" style="font-size:12px">Puerto: {{ k.puerto ? 'sí' : 'no' }} · distancia a la frontera: {{ k.dist_frontera_km != null ? f1(k.dist_frontera_km) + ' km' : 'sin dato' }}</p>
  } @else if (error()) { <p class="aviso">{{ error() }}</p> }

  <div class="filters" role="group" aria-label="Filtros de la serie">
    <label>Periodo
      <select (change)="periodo.set($any($event.target).value)">
        <option value="24">Últimos 24 meses</option><option value="2020" selected>Desde 2020</option><option value="todo">Todo (desde 2014)</option>
      </select></label>
    <span class="grupo">
      <button class="btn" [attr.aria-pressed]="vista() === 'grafico'" (click)="vista.set('grafico')">Gráfico</button>
      <button class="btn" [attr.aria-pressed]="vista() === 'tabla'" (click)="vista.set('tabla')">Tabla</button>
    </span>
  </div>

  <section class="card">
    <h2>Homicidios mensuales</h2>
    @if (vista() === 'grafico') {
      <div class="alto"><app-serie-chart [datos]="datos()" [series]="series" [etiqueta]="'Homicidios mensuales de ' + (c()?.canton ?? '')" /></div>
    } @else {
      <div class="scroll"><table>
        <thead><tr><th>Mes</th><th class="num">Total</th><th class="num">Arma de fuego</th><th class="num">Noche (23:00 a 04:59)</th></tr></thead>
        <tbody>@for (p of datos().slice().reverse(); track p.mes) { <tr><td>{{ mes(p.mes) }}</td><td class="num">{{ p.total }}</td><td class="num">{{ p.fuego }}</td><td class="num">{{ p.noche }}</td></tr> }</tbody>
      </table></div>
    }
  </section>
  `,
  styles: [`.grid-kpi { margin: 12px 0; } .alto { height: 340px; } .scroll { max-height: 420px; overflow: auto; } .grupo { display: inline-flex; gap: 4px; } label { color: var(--text-secondary); display: inline-flex; gap: 6px; align-items: center; }`]
})
export class CantonPage {
  id = input.required<string>();
  private api = inject(Api);
  c = signal<Canton | null>(null); serie = signal<Punto[]>([]); error = signal('');
  periodo = signal('2020'); vista = signal<'grafico' | 'tabla'>('grafico');
  series: SerieDef[] = [
    { key: 'total', nombre: 'Total', token: '--series-1' }, { key: 'fuego', nombre: 'Arma de fuego', token: '--series-2' }, { key: 'noche', nombre: 'Noche', token: '--series-3' }];
  f0 = (x: number) => nf0.format(x); f1 = (x: number) => nf.format(x); mes = mesCorto;
  datos = computed(() => { const s = this.serie(), p = this.periodo(); return p === '24' ? s.slice(-24) : p === '2020' ? s.filter(x => x.mes >= '2020-01') : s; });
  constructor() {
    effect(() => {
      const id = this.id(); this.error.set('');
      this.api.canton(id).subscribe({ next: x => this.c.set(x), error: () => this.error.set('Cantón no encontrado') });
      this.api.serieCanton(id).subscribe({ next: x => this.serie.set(x), error: () => this.serie.set([]) });
    });
  }
}