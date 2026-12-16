import { Component, ElementRef, OnDestroy, afterNextRender, effect, input, viewChild } from '@angular/core';
import * as echarts from 'echarts/core';
import { LineChart } from 'echarts/charts';
import { GridComponent, TooltipComponent, LegendComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
echarts.use([LineChart, GridComponent, TooltipComponent, LegendComponent, CanvasRenderer]);

export interface CurvaRoc { nombre: string; puntos: number[][]; }

@Component({
  selector: 'app-roc-chart',
  template: `<div #el class="c" role="img" aria-label="Curva ROC: tasa de aciertos frente a tasa de falsas alarmas"></div>`,
  styles: [`.c { width: 100%; height: 100%; min-height: 320px; }`]
})
export class RocChart implements OnDestroy {
  curvas = input.required<CurvaRoc[]>();
  private el = viewChild.required<ElementRef<HTMLDivElement>>('el');
  private chart?: echarts.ECharts; private ro?: ResizeObserver;

  constructor() {
    afterNextRender(() => {
      this.chart = echarts.init(this.el().nativeElement, undefined, { renderer: 'canvas' });
      this.ro = new ResizeObserver(() => this.chart?.resize()); this.ro.observe(this.el().nativeElement);
      this.pintar();
    });
    effect(() => { this.curvas(); this.pintar(); });
  }
  private v(n: string, d: string) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim() || d; }

  private pintar() {
    if (!this.chart) return;
    const txt = this.v('--text-primary', '#191919'), txt2 = this.v('--text-secondary', '#5c5c5c'), borde = this.v('--border', '#dcdfe4'), grid = this.v('--grid', '#e6e8ec'), sup = this.v('--surface-1', '#fff');
    const cols = [this.v('--series-1', '#257de0'), this.v('--series-2', '#e07a25')];
    const pct = (x: number) => (x * 100).toLocaleString('es-EC', { maximumFractionDigits: 0 }) + ' %';
    this.chart.setOption({
      animation: false, textStyle: { color: txt2 },
      grid: { left: 52, right: 14, top: 30, bottom: 44 },
      legend: { top: 0, textStyle: { color: txt2 } },
      tooltip: { trigger: 'axis', backgroundColor: sup, borderColor: borde, textStyle: { color: txt },
        formatter: (ps: any[]) => `Falsas alarmas ${pct(ps[0].value[0])}<br>` + ps.filter(p => p.seriesName !== 'Al azar').map(p => `${p.marker}${p.seriesName}: aciertos ${pct(p.value[1])}`).join('<br>') },
      xAxis: { type: 'value', min: 0, max: 1, name: 'Falsas alarmas (de los casos que no cumplieron el evento)', nameLocation: 'middle', nameGap: 28, nameTextStyle: { color: txt2 },
        axisLabel: { color: txt2, formatter: (v: number) => pct(v) }, splitLine: { lineStyle: { color: grid } }, axisLine: { lineStyle: { color: borde } } },
      yAxis: { type: 'value', min: 0, max: 1, name: 'Aciertos', nameTextStyle: { color: txt2 }, axisLabel: { color: txt2, formatter: (v: number) => pct(v) }, splitLine: { lineStyle: { color: grid } } },
      series: [
        ...this.curvas().map((c, i) => ({ name: c.nombre, type: 'line', data: c.puntos, showSymbol: false, smooth: false, lineStyle: { width: 2, color: cols[i % 2] }, itemStyle: { color: cols[i % 2] } })),
        { name: 'Al azar', type: 'line', data: [[0, 0], [1, 1]], showSymbol: false, silent: true, lineStyle: { width: 1, type: 'dashed', color: txt2 }, itemStyle: { color: txt2 } }
      ]
    }, true);
  }
  ngOnDestroy() { this.ro?.disconnect(); this.chart?.dispose(); }
}
