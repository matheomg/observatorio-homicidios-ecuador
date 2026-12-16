import { Component, effect, inject, signal } from '@angular/core';
import { Api, RespuestaPuntos, nf0 } from '../api';
import { MapaPuntos } from '../componentes/mapa-puntos';
import { Filtros, FiltrosComp } from '../componentes/filtros';

@Component({
  selector: 'app-puntos',
  imports: [MapaPuntos, FiltrosComp],
  template: `
  <h1>Mapa de puntos de homicidios</h1>
  <p class="muted">Cada círculo es un punto o un grupo de homicidios, y su tamaño indica cuántos. Los homicidios del Ministerio del Interior llegan a septiembre de 2026.</p>

  @if (error()) { <p class="aviso">No se pudo leer la API ({{ error() }}). Inicia el servidor con <code>python -m uvicorn api.main:app --port 8000</code>.</p> }

  <app-filtros />
  <div class="filters">
    <span class="grupo" role="group" aria-label="Forma de mostrar los puntos">
      <button class="btn" [attr.aria-pressed]="!agrupar()" (click)="agrupar.set(false)">Puntos</button>
      <button class="btn" [attr.aria-pressed]="agrupar()" (click)="agrupar.set(true)">Agrupados</button>
    </span>
  </div>

  <section class="grid-kpi" aria-label="Indicadores">
    <div class="card kpi"><div class="v">{{ r() ? f0(r()!.total) : '—' }}</div><div class="l">homicidios con los filtros</div></div>
    <div class="card kpi"><div class="v">{{ r() ? f0(r()!.con_coordenada) : '—' }}</div><div class="l">ubicados en el mapa</div></div>
    <div class="card kpi"><div class="v">{{ r() ? f0(r()!.sin_coordenada) : '—' }}</div><div class="l">sin coordenada utilizable</div></div>
    <div class="card kpi"><div class="v">{{ r() ? f0(r()!.puntos_unicos) : '—' }}</div><div class="l">puntos distintos</div></div>
  </section>

  <section class="dos">
    <div class="card mapa">
      @if (cargando()) { <p class="muted nota">Cargando puntos…</p> }
      @if (geo(); as g) {
        @if (r(); as d) { <app-mapa-puntos [datos]="d.geojson" [contorno]="g" [agrupar]="agrupar()" [ajustar]="!!fil.provincia()" /> }
      }
    </div>
    <div class="card">
      <h2>Cómo leer el mapa</h2>
      <ul class="leyenda">
        <li><span class="c c1"></span> Un círculo pequeño es un punto con pocos homicidios.</li>
        <li><span class="c c2"></span> Un círculo grande es un grupo: su tamaño crece con el número de homicidios.</li>
      </ul>
      <p class="muted nota">«Puntos» muestra cada coordenada. «Agrupados» suma los homicidios cercanos: el número dentro del círculo es el total, y al hacer clic se acerca.</p>
      <h2>Sobre las coordenadas</h2>
      <ul class="notas">
        <li>Varios homicidios pueden compartir la misma coordenada exacta. Se dibujan como un solo punto y el tamaño indica cuántos.</li>
        <li>Los registros de 2017 a 2019 tienen muchas coordenadas en blanco (0, 0) que no se pueden ubicar. Por eso el mapa parte de 2025 y se recomienda mirar desde 2020.</li>
        <li>Los eventos sin coordenada siguen contando en el total, pero no aparecen en el mapa.</li>
      </ul>
    </div>
  </section>
  `,
  styles: [`
    .dos { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 14px; margin-top: 14px; }
    .mapa { padding: 8px; height: 640px; position: relative; }
    .mapa .nota { position: absolute; z-index: 2; top: 14px; left: 18px; margin: 0; background: var(--surface-1); padding: 3px 8px; border-radius: 3px; border: 1px solid var(--border); }
    .leyenda, .notas { padding-left: 18px; margin: 6px 0 10px; font-size: 13px; line-height: 1.45; }
    .leyenda { list-style: none; padding-left: 0; }
    .leyenda li { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
    .c { display: inline-block; border-radius: 50%; background: var(--series-1); opacity: .75; border: 1px solid #fff; flex: none; }
    .c1 { width: 10px; height: 10px; } .c2 { width: 24px; height: 24px; }
    h2 { font-size: 15px; margin: 8px 0 4px; }
    @media (max-width: 900px) { .dos { grid-template-columns: 1fr; } .mapa { height: 520px; } }
  `]
})
export class Puntos {
  private api = inject(Api);
  fil = inject(Filtros);
  f0 = (n: number) => nf0.format(n);
  agrupar = signal(false);
  r = signal<RespuestaPuntos | null>(null);
  geo = signal<any>(null);
  cargando = signal(false);
  error = signal('');
  private ultimo = 0;

  constructor() {
    this.api.geo().subscribe({ next: x => this.geo.set(x), error: e => this.error.set(e.message) });
    effect(() => {
      const q = this.fil.query();
      const id = ++this.ultimo;
      this.cargando.set(true);
      this.api.puntos(q).subscribe({
        next: x => { if (id === this.ultimo) { this.r.set(x); this.cargando.set(false); this.error.set(''); } },
        error: e => { if (id === this.ultimo) { this.cargando.set(false); this.error.set(e.message); } }
      });
    });
  }
}
