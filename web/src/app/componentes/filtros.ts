import { Component, Injectable, computed, inject, signal } from '@angular/core';
import { Api, Canton } from '../api';

export const GRUPOS_MOTIVO: { v: string; t: string }[] = [
  { v: 'A', t: 'A · microtráfico, tráfico, secuestro, trata' },
  { v: 'B', t: 'B · amenaza' },
  { v: 'C', t: 'C · robo y similares' },
  { v: 'D', t: 'D · riñas, deudas, linchamiento' },
  { v: 'E', t: 'E · sentimental, maltrato, violación' },
  { v: 'F', t: 'F · trastornos mentales, evasión, sin dato' },
  { v: 'SIN_GRUPO', t: 'Sin grupo' }
];

/** Filtros compartidos entre el mapa de puntos y el agrupamiento: se conservan al cambiar de página. */
@Injectable({ providedIn: 'root' })
export class Filtros {
  private api = inject(Api);
  desde = signal('2025-01-01');
  hasta = signal('2025-12-31');
  provincia = signal('');
  canton = signal('');
  arma = signal('');
  noche = signal('');
  grupo = signal('');
  cantones = signal<Canton[]>([]);
  private cargado = false;

  provincias = computed(() => {
    const m = new Map<string, string>();
    for (const c of this.cantones()) if (c.provincia) m.set(c.provincia_id, c.provincia);
    return [...m].map(([id, nombre]) => ({ id, nombre })).sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'));
  });
  cantonesProv = computed(() => this.cantones().filter(c => c.provincia_id === this.provincia()).sort((a, b) => a.canton.localeCompare(b.canton, 'es')));

  query = computed(() => {
    const q: Record<string, string> = {};
    if (this.desde()) q['desde'] = this.desde();
    if (this.hasta()) q['hasta'] = this.hasta();
    if (this.provincia()) q['provincia_id'] = this.provincia();
    if (this.canton()) q['canton_id'] = this.canton();
    if (this.arma()) q['arma_fuego'] = this.arma();
    if (this.noche()) q['noche'] = this.noche();
    if (this.grupo()) q['grupo_motivo'] = this.grupo();
    return q;
  });

  cargarCantones() { if (this.cargado) return; this.cargado = true; this.api.cantones().subscribe({ next: x => this.cantones.set(x), error: () => (this.cargado = false) }); }
  periodo(d: string, h: string) { this.desde.set(d); this.hasta.set(h); }
  cambiaProvincia(p: string) { this.provincia.set(p); this.canton.set(''); }
}

@Component({
  selector: 'app-filtros',
  template: `
  <div class="filters" role="group" aria-label="Periodo">
    <label>Desde <input type="date" [value]="f.desde()" min="2014-01-01" max="2026-09-30" (change)="f.desde.set($any($event.target).value)"></label>
    <label>Hasta <input type="date" [value]="f.hasta()" min="2014-01-01" max="2026-09-30" (change)="f.hasta.set($any($event.target).value)"></label>
    <span class="grupo" role="group" aria-label="Periodos rápidos">
      <button class="btn" (click)="f.periodo('2025-10-01', '')">Último año</button>
      <button class="btn" (click)="f.periodo('2025-01-01', '2025-12-31')">2025</button>
      <button class="btn" (click)="f.periodo('2020-01-01', '')">Desde 2020</button>
    </span>
  </div>
  <div class="filters" role="group" aria-label="Lugar y tipo de hecho">
    <label>Provincia
      <select [value]="f.provincia()" (change)="f.cambiaProvincia($any($event.target).value)">
        <option value="">Todo el país</option>
        @for (p of f.provincias(); track p.id) { <option [value]="p.id" [selected]="p.id === f.provincia()">{{ p.nombre }}</option> }
      </select></label>
    <label>Cantón
      <select [disabled]="!f.provincia()" (change)="f.canton.set($any($event.target).value)">
        <option value="">Todos</option>
        @for (c of f.cantonesProv(); track c.canton_id) { <option [value]="c.canton_id" [selected]="c.canton_id === f.canton()">{{ c.canton }}</option> }
      </select></label>
    <label>Arma
      <select (change)="f.arma.set($any($event.target).value)">
        <option value="" [selected]="f.arma() === ''">Todas</option>
        <option value="true" [selected]="f.arma() === 'true'">Con arma de fuego</option>
        <option value="false" [selected]="f.arma() === 'false'">Sin arma de fuego</option>
      </select></label>
    <label>Horario
      <select (change)="f.noche.set($any($event.target).value)">
        <option value="" [selected]="f.noche() === ''">Todo el día</option>
        <option value="true" [selected]="f.noche() === 'true'">De noche (23:00 a 04:59)</option>
        <option value="false" [selected]="f.noche() === 'false'">Fuera de la noche</option>
      </select></label>
    <label>Motivo
      <select (change)="f.grupo.set($any($event.target).value)">
        <option value="" [selected]="f.grupo() === ''">Todos</option>
        @for (g of grupos; track g.v) { <option [value]="g.v" [selected]="g.v === f.grupo()">{{ g.t }}</option> }
      </select></label>
  </div>`,
  styles: [`
    .filters label { display: inline-flex; gap: 6px; align-items: center; font-size: 13px; color: var(--text-secondary); }
    .filters input, .filters select { font: inherit; padding: 4px 6px; border: 1px solid var(--border); border-radius: 3px; background: var(--surface-1); color: var(--text-primary); }
  `]
})
export class FiltrosComp {
  f = inject(Filtros);
  grupos = GRUPOS_MOTIVO;
  constructor() { this.f.cargarCantones(); }
}
