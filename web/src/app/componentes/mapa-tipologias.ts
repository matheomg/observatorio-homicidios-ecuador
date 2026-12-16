import { Component, ElementRef, OnDestroy, afterNextRender, effect, input, untracked, viewChild } from '@angular/core';
import { Map as MapLibre, NavigationControl, Popup, setWorkerUrl } from 'maplibre-gl';

export const COLORES_TIPO = ['#257de0', '#f47230', '#00b894', '#8e6bbf', '#c9a227', '#d6336c'];

@Component({
  selector: 'app-mapa-tipologias',
  template: `<div #el class="map" role="img" aria-label="Mapa de cantones coloreado por tipología de violencia. La misma información está en la tabla de perfiles."></div>`,
  styles: [`.map { width: 100%; height: 100%; min-height: 480px; border-radius: 8px; overflow: hidden; }`]
})
export class MapaTipologias implements OnDestroy {
  geo = input.required<any>();
  /** canton_id -> tipo */
  asignacion = input.required<Record<string, number>>();
  detalle = input<Record<string, { homicidios: number; tasa: number }>>({});
  etiquetas = input<string[]>([]);
  private el = viewChild.required<ElementRef<HTMLDivElement>>('el');
  private map?: MapLibre; private listo = false;

  constructor() {
    afterNextRender(() => this.iniciar());
    effect(() => { this.asignacion(); if (this.listo) this.aplicar(); });
  }
  private css(v: string, def: string) { return getComputedStyle(document.documentElement).getPropertyValue(v).trim() || def; }

  private expr(): any {
    const a = this.asignacion(); const e: any[] = ['match', ['get', 'canton_id']];
    const por: Record<number, string[]> = {};
    for (const [id, t] of Object.entries(a)) (por[t] ??= []).push(id);
    for (const [t, ids] of Object.entries(por)) e.push(ids, COLORES_TIPO[+t % COLORES_TIPO.length]);
    e.push(this.css('--st-none', '#c9cdd4'));
    return Object.keys(a).length ? e : this.css('--st-none', '#c9cdd4');
  }

  private iniciar() {
    setWorkerUrl('/maplibre-gl-worker.mjs');
    const map = new MapLibre({
      container: this.el().nativeElement,
      style: { version: 8, sources: {}, layers: [{ id: 'fondo', type: 'background', paint: { 'background-color': this.css('--surface-2', '#eef0f3') } }] },
      bounds: [[-81.2, -5.1], [-75.1, 1.6]], fitBoundsOptions: { padding: 8 }, attributionControl: false
    });
    this.map = map;
    map.addControl(new NavigationControl({ showCompass: false }), 'top-right');
    const popup = new Popup({ closeButton: false, closeOnClick: false, offset: 8 });
    map.on('load', () => {
      map.addSource('cantones', { type: 'geojson', data: this.geo(), promoteId: 'canton_id' });
      map.addLayer({ id: 'relleno', type: 'fill', source: 'cantones', paint: { 'fill-color': this.expr(), 'fill-opacity': 0.92 } });
      map.addLayer({ id: 'borde', type: 'line', source: 'cantones', paint: { 'line-color': this.css('--surface-1', '#ffffff'), 'line-width': 0.6 } });
      map.on('mousemove', 'relleno', (e) => {
        const f = e.features?.[0]; if (!f) return;
        map.getCanvas().style.cursor = 'pointer';
        const id = String(f.id), t = this.asignacion()[id], d = this.detalle()[id];
        const box = document.createElement('div'); box.style.cssText = 'font:12px system-ui;color:#191919;line-height:1.4';
        const s = document.createElement('strong'); s.textContent = `${f.properties['canton']}${f.properties['provincia'] ? ' · ' + f.properties['provincia'] : ''}`; box.appendChild(s);
        const l = document.createElement('div');
        l.textContent = t == null ? 'Sin clasificar (pocos homicidios en el periodo)' : `Tipo ${t + 1}${this.etiquetas()[t] ? ': ' + this.etiquetas()[t] : ''}${d ? ` · ${d.homicidios} homicidios, ${d.tasa} por 100.000 al año` : ''}`;
        box.appendChild(l);
        popup.setLngLat(e.lngLat).setDOMContent(box).addTo(map);
      });
      map.on('mouseleave', 'relleno', () => { map.getCanvas().style.cursor = ''; popup.remove(); });
      this.listo = true; untracked(() => this.aplicar());
    });
  }
  private aplicar() { const m = this.map!; if (m.getLayer('relleno')) m.setPaintProperty('relleno', 'fill-color', this.expr()); }
  ngOnDestroy() { this.map?.remove(); }
}
