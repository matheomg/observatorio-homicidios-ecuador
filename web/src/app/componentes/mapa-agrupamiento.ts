import { Component, ElementRef, OnDestroy, afterNextRender, effect, input, untracked, viewChild } from '@angular/core';
import { Map as MapLibre, Marker, NavigationControl, Popup, LngLatBounds, setWorkerUrl, GeoJSONSource } from 'maplibre-gl';
import { GrupoAgrup, nf, nf0 } from '../api';

const ECUADOR: [[number, number], [number, number]] = [[-81.2, -5.1], [-75.1, 1.6]];
const INICIO: [[number, number], [number, number]] = [[-81.2, -4.7], [-77.3, 1.5]];   // costa y sierra, donde se concentran los grupos
const VACIO = { type: 'FeatureCollection', features: [] };

@Component({
  selector: 'app-mapa-agrupamiento',
  template: `<div #el class="map" role="img" aria-label="Mapa de homicidios agrupados. Cada grupo es un círculo azul cuyo tamaño crece con el número de homicidios, con un contorno naranja; los puntos grises son ruido."></div>`,
  styles: [`.map { width: 100%; height: 100%; min-height: 560px; border-radius: 4px; overflow: hidden; }`]
})
export class MapaAgrupamiento implements OnDestroy {
  puntos = input.required<any>();
  zonas = input.required<any>();
  grupos = input<GrupoAgrup[]>([]);
  contorno = input<any>(null);
  ajustar = input<boolean>(false);
  foco = input<{ id: number; t: number } | null>(null);
  private el = viewChild.required<ElementRef<HTMLDivElement>>('el');
  private map?: MapLibre;
  private listo = false;
  private popup = new Popup({ closeButton: false, closeOnClick: false, offset: 10 });
  private etiquetas: Marker[] = [];

  constructor() {
    afterNextRender(() => this.iniciar());
    effect(() => {
      const p = this.puntos(); const z = this.zonas(); const aj = this.ajustar(); this.grupos();
      if (this.listo) untracked(() => this.actualizar(p, z, aj));
    });
    effect(() => { const f = this.foco(); if (f && this.listo) untracked(() => this.enfocar(f.id)); });
  }

  private css(v: string, def: string) { return getComputedStyle(document.documentElement).getPropertyValue(v).trim() || def; }

  private iniciar() {
    setWorkerUrl('/maplibre-gl-worker.mjs');
    const map = new MapLibre({
      container: this.el().nativeElement,
      style: { version: 8, sources: {}, layers: [{ id: 'fondo', type: 'background', paint: { 'background-color': this.css('--surface-2', '#efede8') } }] },
      bounds: INICIO, fitBoundsOptions: { padding: 8 }, attributionControl: false
    });
    this.map = map;
    map.addControl(new NavigationControl({ showCompass: false }), 'top-right');
    map.on('load', () => {
      const c = this.contorno();
      if (c) {
        map.addSource('contorno', { type: 'geojson', data: c });
        map.addLayer({ id: 'contorno-relleno', type: 'fill', source: 'contorno', paint: { 'fill-color': this.css('--surface-1', '#ffffff'), 'fill-opacity': 1 } });
        map.addLayer({ id: 'contorno-borde', type: 'line', source: 'contorno', paint: { 'line-color': this.css('--border', '#d9d6cf'), 'line-width': 0.6 } });
      }
      const azul = this.css('--series-1', '#257de0'), naranja = this.css('--series-2', '#f47230');
      map.addSource('zonas', { type: 'geojson', data: VACIO as any });
      map.addSource('puntos', { type: 'geojson', data: VACIO as any });
      map.addSource('burbujas', { type: 'geojson', data: VACIO as any });
      map.addLayer({ id: 'zonas-relleno', type: 'fill', source: 'zonas', paint: { 'fill-color': naranja, 'fill-opacity': 0.16 } });
      map.addLayer({ id: 'zonas-borde', type: 'line', source: 'zonas', paint: { 'line-color': naranja, 'line-width': 2, 'line-opacity': 0.95 } });
      map.addLayer({
        id: 'burbujas', type: 'circle', source: 'burbujas',
        paint: {
          'circle-color': azul, 'circle-opacity': 0.38, 'circle-stroke-color': azul, 'circle-stroke-width': 1.6, 'circle-stroke-opacity': 0.95,
          'circle-radius': ['interpolate', ['linear'], ['sqrt', ['get', 'h']], 3.2, 6, 7, 10, 14, 17, 28, 28, 50, 42]
        }
      });
      map.addLayer({
        id: 'pts', type: 'circle', source: 'puntos',
        paint: {
          'circle-color': ['case', ['==', ['get', 'g'], -1], this.css('--st-none', '#c9c6bf'), azul],
          'circle-opacity': ['case', ['==', ['get', 'g'], -1], 0.4, 0.6],
          'circle-stroke-color': this.css('--surface-1', '#ffffff'), 'circle-stroke-width': 0.3,
          'circle-radius': ['interpolate', ['linear'], ['get', 'n'], 1, 1.8, 3, 3, 10, 5, 40, 8]
        }
      });
      this.hover();
      this.listo = true;
      untracked(() => this.actualizar(this.puntos(), this.zonas(), this.ajustar()));
    });
  }

  private hover() {
    const map = this.map!;
    const caja = (...l: [string, boolean?][]) => {
      const d = document.createElement('div'); d.style.cssText = 'font:12px system-ui;color:#191919;line-height:1.45';
      for (const [t, b] of l) { const x = document.createElement(b ? 'strong' : 'div'); x.textContent = t; d.appendChild(x); }
      return d;
    };
    map.on('mousemove', 'pts', (e) => {
      const f = e.features?.[0]; if (!f) return;
      map.getCanvas().style.cursor = 'pointer';
      const p = f.properties as any;
      this.popup.setLngLat((f.geometry as any).coordinates)
        .setDOMContent(caja([p.g === -1 ? 'Ruido: no pertenece a ningún grupo' : `Grupo ${p.g}`, true], [`${nf0.format(p.n)} ${p.n == 1 ? 'homicidio' : 'homicidios'} en este punto`])).addTo(map);
    });
    map.on('mouseleave', 'pts', () => { map.getCanvas().style.cursor = ''; this.popup.remove(); });
    map.on('mousemove', 'burbujas', (e) => {
      const f = e.features?.[0]; if (!f) return;
      map.getCanvas().style.cursor = 'pointer';
      const p = f.properties as any;
      this.popup.setLngLat(e.lngLat).setDOMContent(caja([`Grupo ${p.id}`, true], [`${nf0.format(p.h)} homicidios en ${nf0.format(p.puntos)} puntos`], [`Contorno de ${nf.format(p.area_km2)} km²`])).addTo(map);
    });
    map.on('mouseleave', 'burbujas', () => { map.getCanvas().style.cursor = ''; this.popup.remove(); });
    map.on('mousemove', 'zonas-relleno', (e) => {
      if (map.queryRenderedFeatures(e.point, { layers: ['pts', 'burbujas'] }).length) return;
      const f = e.features?.[0]; if (!f) return;
      const p = f.properties as any;
      this.popup.setLngLat(e.lngLat).setDOMContent(caja([`Grupo ${p.id}`, true], [`${nf0.format(p.homicidios)} homicidios en ${nf0.format(p.puntos)} puntos`], [`Contorno de ${nf.format(p.area_km2)} km²`])).addTo(map);
    });
    map.on('mouseleave', 'zonas-relleno', () => this.popup.remove());
  }

  private actualizar(p: any, z: any, ajustar: boolean) {
    const map = this.map!; this.popup.remove();
    (map.getSource('puntos') as GeoJSONSource).setData(p);
    (map.getSource('zonas') as GeoJSONSource).setData(z);
    this.dibujarBurbujas();
    const fs: any[] = p?.features ?? [];
    if (ajustar && fs.length) {
      const b = new LngLatBounds(); for (const f of fs) b.extend(f.geometry.coordinates);
      map.fitBounds(b, { padding: 50, duration: 500, maxZoom: 12 });
    } else map.fitBounds(INICIO, { padding: 8, duration: 500 });
  }

  /** Un circulo por grupo, con area proporcional a sus homicidios, y el numero escrito en los mayores. */
  private dibujarBurbujas() {
    const map = this.map!, gs = this.grupos();
    (map.getSource('burbujas') as GeoJSONSource).setData({ type: 'FeatureCollection', features: gs.map(g => ({ type: 'Feature', geometry: { type: 'Point', coordinates: [g.lon, g.lat] },
      properties: { id: g.id, h: g.homicidios, puntos: g.puntos, area_km2: g.area_km2 } })) } as any);
    for (const m of this.etiquetas) m.remove(); this.etiquetas = [];
    for (const g of [...gs].sort((a, b) => b.homicidios - a.homicidios).slice(0, 12)) {
      const d = document.createElement('div'); d.textContent = nf0.format(g.homicidios);
      d.style.cssText = 'font:600 12px system-ui;color:#0b2a52;text-shadow:0 0 3px #fff,0 0 3px #fff;pointer-events:none';
      this.etiquetas.push(new Marker({ element: d }).setLngLat([g.lon, g.lat]).addTo(map));
    }
  }

  private enfocar(id: number) {
    const f = (this.zonas()?.features ?? []).find((x: any) => x.properties.id === id);
    const b = new LngLatBounds(); let n = 0;
    if (f) for (const c of f.geometry.coordinates[0]) { b.extend(c); n++; }
    if (!n) {
      const g = (this.puntos()?.features ?? []).filter((x: any) => x.properties.g === id);
      for (const x of g) { b.extend(x.geometry.coordinates); n++; }
    }
    if (n) this.map!.fitBounds(b, { padding: 70, duration: 600, maxZoom: 14 });
  }

  ngOnDestroy() { for (const m of this.etiquetas) m.remove(); this.map?.remove(); }
}
