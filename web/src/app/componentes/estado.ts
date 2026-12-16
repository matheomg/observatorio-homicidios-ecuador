import { Component, computed, input } from '@angular/core';
import { Color, ETIQUETA } from '../api';

/** Etiqueta de semáforo: el color nunca va solo (forma distinta + texto). */
@Component({
  selector: 'app-estado',
  template: `<span class="b"><i class="dot" [class]="c()" aria-hidden="true"></i>{{ texto() }}</span>`,
  styles: [`
    .b { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
    .dot { width: 11px; height: 11px; display: inline-block; flex: none; }
    .verde { background: var(--st-good); border-radius: 50%; }
    .ambar { background: var(--st-warn); clip-path: polygon(50% 0, 100% 100%, 0 100%); }
    .rojo { background: var(--st-crit); border-radius: 2px; }
    .nd { background: var(--st-none); border-radius: 50%; }
  `]
})
export class Estado {
  color = input<Color | null | undefined>();
  c = computed(() => this.color() ?? 'nd');
  texto = computed(() => { const k = this.color(); return k ? ETIQUETA[k] : 'Sin dato'; });
}