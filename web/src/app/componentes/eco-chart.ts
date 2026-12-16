import { Component, ElementRef, OnDestroy, afterNextRender, effect, input, viewChild } from '@angular/core';
import * as echarts from 'echarts/core';
import { BarChart, LineChart, HeatmapChart } from 'echarts/charts';
import { GridComponent, TooltipComponent, VisualMapComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
echarts.use([BarChart, LineChart, HeatmapChart, GridComponent, TooltipComponent, VisualMapComponent, CanvasRenderer]);

export interface Tema { txt: string; txt2: string; borde: string; grid: string; sup: string; c1: string; c2: string; }

/** Grafico ECharts generico: la pagina entrega una funcion que arma la opcion a partir de los colores del tema. */
@Component({
  selector: 'app-eco-chart',
  template: `<div #el class="c" role="img" [attr.aria-label]="etiqueta()" [style.height.px]="alto()"></div>`,
  styles: [`.c { width: 100%; }`]
})
export class EcoChart implements OnDestroy {
  construir = input.required<(t: Tema) => any>();
  etiqueta = input('Gráfico');
  alto = input(260);
  private el = viewChild.required<ElementRef<HTMLDivElement>>('el');
  private chart?: echarts.ECharts; private ro?: ResizeObserver; private mq?: MediaQueryList; private cb = () => this.pintar();

  constructor() {
    afterNextRender(() => {
      this.chart = echarts.init(this.el().nativeElement, undefined, { renderer: 'canvas' });
      this.ro = new ResizeObserver(() => this.chart?.resize()); this.ro.observe(this.el().nativeElement);
      this.mq = matchMedia('(prefers-color-scheme: dark)'); this.mq.addEventListener('change', this.cb);
      this.pintar();
    });
    effect(() => { this.construir(); this.pintar(); });
  }
  private v(n: string, d: string) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim() || d; }
  private pintar() {
    if (!this.chart) return;
    const t: Tema = { txt: this.v('--text-primary', '#191919'), txt2: this.v('--text-secondary', '#5c5c5c'), borde: this.v('--border', '#dcdfe4'), grid: this.v('--grid', '#e6e8ec'),
      sup: this.v('--surface-1', '#fff'), c1: this.v('--series-1', '#257de0'), c2: this.v('--series-2', '#e07a25') };
    this.chart.setOption({ animation: false, textStyle: { color: t.txt2 }, ...this.construir()(t) }, true);
  }
  ngOnDestroy() { this.mq?.removeEventListener('change', this.cb); this.ro?.disconnect(); this.chart?.dispose(); }
}
