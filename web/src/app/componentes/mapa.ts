import { Component, ElementRef, OnDestroy, afterNextRender, effect, input, output, untracked, viewChild } from '@angular/core';
import { Map as MapLibre, NavigationControl, Popup, LngLatBounds, setWorkerUrl } from 'maplibre-gl';
import { COLOR_ESTADO, ETIQUETA, Color, nf } from '../api';

type Modo = 'color_actual' | 'color_pronosticado';
const SIMBOLO: Record<string, string> = { verde: '●', ambar: '▲', rojo: '■' };

@Component({
  selector: 'app-mapa',
  template: `<div #el class="map" role="img" aria-label="Mapa de cantones coloreado por nivel de riesgo. La misma información está disponible en la vista de tabla."></div>`,
  styles: [`.map { width: 100%; height: 100%; min-height: 480px; border-radius: 8px; overflow: hidden; }`]
})
export class Mapa implements OnDestroy {
  geo = input.required<any>();
  modo = input<Modo>('color_actual');
  provincia = input<string>('');
  abrir = output<string>();
  private el = viewChild.required<ElementRef<HTMLDivElement>>('el');
  private map?: MapLibre;
  private listo = false;
  private hover: string | null = null;

  constructor() {
    afterNextRender(() => this.iniciar());
    effect(() => { const m = this.modo(); const p = this.provincia(); if (this.listo) this.aplicar(m, p); });
  }

  private css(v: string, def: string) { return getComputedStyle(document.documentElement).getPropertyValue(v).trim() || def; }

  private expr(modo: Modo): any {
    return ['match', ['get', modo], 'verde', COLOR_ESTADO.verde, 'ambar', COLOR_ESTADO.ambar, 'rojo', COLOR_ESTADO.rojo, this.css('--st-none', '#c9cdd4')];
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
      map.addLayer({ id: 'relleno', type: 'fill', source: 'cantones', paint: { 'fill-color': this.expr('color_actual'), 'fill-opacity': 0.9 } });
      map.addLayer({ id: 'borde', type: 'line', source: 'cantones', paint: { 'line-color': this.css('--surface-1', '#ffffff'), 'line-width': 0.6 } });
      map.addLayer({ id: 'resalte', type: 'line', source: 'cantones', paint: { 'line-color': this.css('--text-primary', '#191919'), 'line-width': ['case', ['boolean', ['feature-state', 'hover'], false], 2.2, 0] } });
      map.on('mousemove', 'relleno', (e) => {
        const f = e.features?.[0]; if (!f) return;
        map.getCanvas().style.cursor = 'pointer';
        const id = String(f.id);
        if (this.hover !== id) {
          if (this.hover) map.setFeatureState({ source: 'cantones', id: this.hover }, { hover: false });
          this.hover = id; map.setFeatureState({ source: 'cantones', id }, { hover: true });
        }
        popup.setLngLat(e.lngLat).setDOMContent(this.contenido(f.properties)).addTo(map);
      });
      map.on('mouseleave', 'relleno', () => {
        map.getCanvas().style.cursor = '';
        if (this.hover) map.setFeatureState({ source: 'cantones', id: this.hover }, { hover: false });
        this.hover = null; popup.remove();
      });
      map.on('click', 'relleno', (e) => { const f = e.features?.[0]; if (f) this.abrir.emit(String(f.id)); });
      this.listo = true;
      untracked(() => this.aplicar(this.modo(), this.provincia()));
    });
  }

  private contenido(p: any): HTMLElement {
    const d = document.createElement('div'); d.style.cssText = 'font:12px system-ui;color:#191919;line-height:1.4';
    const l = (t: string, b = false) => { const x = document.createElement(b ? 'strong' : 'div'); x.textContent = t; d.appendChild(x); if (b) d.appendChild(document.createElement('br')); };
    l(`${p.canton}${p.provincia ? ' · ' + p.provincia : ''}`, true);
    const et = (k: Color | null) => (k ? `${SIMBOLO[k]} ${ETIQUETA[k]}` : 'Sin dato');
    l(`Actual: ${et(p.color_actual)}`); l(`Pronosticado: ${et(p.color_pronosticado)}`);
    if (p.tasa_obs_12m != null) l(`Tasa 12 meses: ${nf.format(p.tasa_obs_12m)} por 100.000`);
    return d;
  }

  private aplicar(modo: Modo, prov: string) {
    const map = this.map!; if (!map.getLayer('relleno')) return;
    map.setPaintProperty('relleno', 'fill-color', this.expr(modo));
    map.setPaintProperty('relleno', 'fill-opacity', prov ? ['case', ['==', ['get', 'provincia_id'], prov], 0.95, 0.14] : 0.9);
    const b = new LngLatBounds(); let n = 0;
    const rec = (c: any) => { if (typeof c[0] === 'number') { b.extend([c[0], c[1]]); n++; } else c.forEach(rec); };
    for (const f of this.geo().features) if (!prov ? false : f.properties.provincia_id === prov) rec(f.geometry.coordinates);
    if (prov && n) map.fitBounds(b, { padding: 30, duration: 500, maxZoom: 9 });
    else map.fitBounds([[-81.2, -5.1], [-75.1, 1.6]], { padding: 8, duration: 500 });
  }

  ngOnDestroy() { this.map?.remove(); }
}