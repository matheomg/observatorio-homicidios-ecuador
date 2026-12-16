import { Component, ElementRef, OnDestroy, afterNextRender, effect, input, untracked, viewChild } from '@angular/core';
import { Map as MapLibre, Marker, NavigationControl, Popup, LngLatBounds, setWorkerUrl, GeoJSONSource } from 'maplibre-gl';
import { nf0 } from '../api';

const ECUADOR: [[number, number], [number, number]] = [[-81.2, -5.1], [-75.1, 1.6]];

@Component({
  selector: 'app-mapa-puntos',
  template: `<div #el class="map" role="img" aria-label="Mapa de puntos de homicidios. Cada círculo es un punto o un grupo de homicidios y su tamaño indica cuántos."></div>`,
  styles: [`.map { width: 100%; height: 100%; min-height: 560px; border-radius: 4px; overflow: hidden; }`]
})
export class MapaPuntos implements OnDestroy {
  datos = input.required<any>();
  contorno = input<any>(null);
  agrupar = input<boolean>(true);
  ajustar = input<boolean>(false);
  private el = viewChild.required<ElementRef<HTMLDivElement>>('el');
  private map?: MapLibre;
  private listo = false;
  private popup = new Popup({ closeButton: false, closeOnClick: false, offset: 10 });
  private registrados = new Set<string>();
  private marcas = new Map<number, Marker>();

  constructor() {
    afterNextRender(() => this.iniciar());
    effect(() => {
      const d = this.datos(); const g = this.agrupar(); const aj = this.ajustar();
      if (this.listo) untracked(() => this.actualizar(d, g, aj));
    });
  }

  private css(v: string, def: string) { return getComputedStyle(document.documentElement).getPropertyValue(v).trim() || def; }

  private iniciar() {
    setWorkerUrl('/maplibre-gl-worker.mjs');
    const map = new MapLibre({
      container: this.el().nativeElement,
      style: { version: 8, sources: {}, layers: [{ id: 'fondo', type: 'background', paint: { 'background-color': this.css('--surface-2', '#efede8') } }] },
      bounds: ECUADOR, fitBoundsOptions: { padding: 8 }, attributionControl: false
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
      this.listo = true;
      map.on('idle', () => this.etiquetas());
      untracked(() => this.actualizar(this.datos(), this.agrupar(), this.ajustar()));
    });
  }

  /** Número de homicidios dentro de cada grupo (MapLibre no trae tipografías propias, así que se dibujan como marcas HTML). */
  private etiquetas() {
    const map = this.map!; const vistos = new Set<number>();
    if (map.getLayer('p-grupos')) {
      for (const f of map.queryRenderedFeatures({ layers: ['p-grupos'] })) {
        const id = Number(f.properties['cluster_id']); if (vistos.has(id)) continue; vistos.add(id);
        if (this.marcas.has(id)) continue;
        const el = document.createElement('div'); el.textContent = nf0.format(f.properties['suma']);
        el.style.cssText = 'font:600 11px system-ui;color:#fff;text-shadow:0 0 3px #14263d,0 0 3px #14263d;pointer-events:none;white-space:nowrap';
        this.marcas.set(id, new Marker({ element: el }).setLngLat((f.geometry as any).coordinates).addTo(map));
      }
    }
    for (const [id, m] of this.marcas) if (!vistos.has(id)) { m.remove(); this.marcas.delete(id); }
  }

  private actualizar(d: any, agrupar: boolean, ajustar: boolean) {
    const map = this.map!;
    this.popup.remove();
    for (const m of this.marcas.values()) m.remove(); this.marcas.clear();
    for (const id of ['p-grupos', 'p-sueltos']) if (map.getLayer(id)) map.removeLayer(id);
    if (map.getSource('puntos')) map.removeSource('puntos');

    const col = this.css('--series-1', '#257de0');
    const blanco = this.css('--surface-1', '#ffffff');
    map.addSource('puntos', {
      type: 'geojson', data: d, cluster: agrupar, clusterRadius: 45, clusterMaxZoom: 11,
      clusterProperties: { suma: ['+', ['get', 'n']] }
    });
    if (agrupar) {
      map.addLayer({
        id: 'p-grupos', type: 'circle', source: 'puntos', filter: ['has', 'point_count'],
        paint: {
          'circle-color': col, 'circle-opacity': 0.7, 'circle-stroke-color': blanco, 'circle-stroke-width': 1,
          'circle-radius': ['interpolate', ['linear'], ['get', 'suma'], 2, 8, 20, 11, 100, 15, 500, 21, 2000, 30, 6000, 40]
        }
      });
    }
    map.addLayer({
      id: 'p-sueltos', type: 'circle', source: 'puntos', ...(agrupar ? { filter: ['!', ['has', 'point_count']] } : {}),
      paint: {
        'circle-color': col, 'circle-opacity': agrupar ? 0.85 : 0.55, 'circle-stroke-color': blanco, 'circle-stroke-width': agrupar ? 1 : 0.4,
        'circle-radius': ['interpolate', ['linear'], ['get', 'n'], 1, agrupar ? 4 : 2.6, 3, agrupar ? 6 : 4.2, 10, agrupar ? 9 : 7, 40, agrupar ? 14 : 12]
      }
    });
    this.eventos(agrupar);
    this.encuadrar(d, ajustar);
  }

  private eventos(agrupar: boolean) {
    const map = this.map!;
    const fila = (t: string, b = false) => { const x = document.createElement(b ? 'strong' : 'div'); x.textContent = t; return x; };
    const caja = () => { const d = document.createElement('div'); d.style.cssText = 'font:12px system-ui;color:#191919;line-height:1.45'; return d; };
    if (agrupar && !this.registrados.has('p-grupos')) {
      this.registrados.add('p-grupos');
      map.on('mousemove', 'p-grupos', (e) => {
        const f = e.features?.[0]; if (!f) return;
        map.getCanvas().style.cursor = 'zoom-in';
        const d = caja(); d.appendChild(fila(`${nf0.format(f.properties['suma'])} homicidios`, true));
        d.appendChild(fila('Haz clic para acercar'));
        this.popup.setLngLat(e.lngLat).setDOMContent(d).addTo(map);
      });
      map.on('mouseleave', 'p-grupos', () => { map.getCanvas().style.cursor = ''; this.popup.remove(); });
      map.on('click', 'p-grupos', async (e) => {
        const f = e.features?.[0]; if (!f) return;
        const src = map.getSource('puntos') as GeoJSONSource;
        const z = await src.getClusterExpansionZoom(Number(f.properties['cluster_id']));
        map.easeTo({ center: (f.geometry as any).coordinates, zoom: z + 0.3, duration: 450 });
      });
    }
    if (this.registrados.has('p-sueltos')) return;
    this.registrados.add('p-sueltos');
    map.on('mousemove', 'p-sueltos', (e) => {
      const f = e.features?.[0]; if (!f) return;
      map.getCanvas().style.cursor = 'pointer';
      const p = f.properties as any;
      const d = caja();
      d.appendChild(fila(`${nf0.format(p.n)} ${p.n == 1 ? 'homicidio' : 'homicidios'} en este punto`, true));
      d.appendChild(fila(p.f_min === p.f_max ? p.f_min : `${p.f_min} a ${p.f_max}`));
      d.appendChild(fila(`Con arma de fuego: ${nf0.format(p.n_fuego)} · De noche: ${nf0.format(p.n_noche)}`));
      this.popup.setLngLat((f.geometry as any).coordinates).setDOMContent(d).addTo(map);
    });
    map.on('mouseleave', 'p-sueltos', () => { map.getCanvas().style.cursor = ''; this.popup.remove(); });
  }

  private encuadrar(d: any, ajustar: boolean) {
    const map = this.map!;
    const fs: any[] = d?.features ?? [];
    if (ajustar && fs.length) {
      const b = new LngLatBounds();
      for (const f of fs) b.extend(f.geometry.coordinates);
      map.fitBounds(b, { padding: 50, duration: 500, maxZoom: 12 });
    } else {
      map.fitBounds(ECUADOR, { padding: 8, duration: 500 });
    }
  }

  ngOnDestroy() { this.map?.remove(); }
}
