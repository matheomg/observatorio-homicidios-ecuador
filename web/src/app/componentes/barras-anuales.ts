import { Component, ElementRef, OnDestroy, afterNextRender, effect, input, viewChild } from '@angular/core';
import * as echarts from 'echarts/core';
import { BarChart } from 'echarts/charts';
import { GridComponent, TooltipComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import { nf0 } from '../api';
echarts.use([BarChart, GridComponent, TooltipComponent, CanvasRenderer]);

export interface BarraAnual { anio: number; valor: number; parcial?: boolean; }

@Component({
  selector: 'app-barras-anuales',
  template: `<div #el class="c" role="img" [attr.aria-label]="etiqueta()"></div>`,
  styles: [`.c { width: 100%; height: 100%; min-height: 260px; }`]
})
export class BarrasAnuales implements OnDestroy {
  datos = input.required<BarraAnual[]>();
  etiqueta = input('Homicidios registrados por año');
  nombre = input('Homicidios');
  private el = viewChild.required<ElementRef<HTMLDivElement>>('el');
  private chart?: echarts.ECharts; private ro?: ResizeObserver; private mq?: MediaQueryList; private cb = () => this.pintar();

  constructor() {
    afterNextRender(() => {
      this.chart = echarts.init(this.el().nativeElement, undefined, { renderer: 'canvas' });
      this.ro = new ResizeObserver(() => this.chart?.resize()); this.ro.observe(this.el().nativeElement);
      this.mq = matchMedia('(prefers-color-scheme: dark)'); this.mq.addEventListener('change', this.cb);
      this.pintar();
    });
    effect(() => { this.datos(); this.pintar(); });
  }
  private v(n: string, d: string) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim() || d; }

  private pintar() {
    if (!this.chart) return;
    const d = this.datos();
    const txt = this.v('--text-primary', '#191919'), txt2 = this.v('--text-secondary', '#5c5c5c'), borde = this.v('--border', '#dcdfe4'), grid = this.v('--grid', '#e6e8ec'), sup = this.v('--surface-1', '#fff'), c1 = this.v('--series-1', '#257de0');
    this.chart.setOption({
      animation: false, textStyle: { color: txt2 },
      grid: { left: 48, right: 10, top: 14, bottom: 26 },
      tooltip: {
        trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(128,128,128,.12)' } }, backgroundColor: sup, borderColor: borde, textStyle: { color: txt },
        formatter: (ps: any[]) => { const p = ps[0], b = d[p.dataIndex];
          return `<div style="color:${txt2};margin-bottom:2px">${b.anio}${b.parcial ? ' (enero a septiembre)' : ''}</div><b>${nf0.format(b.valor)}</b> <span style="color:${txt2}">${this.nombre()}</span>`; }
      },
      xAxis: { type: 'category', data: d.map(b => String(b.anio)), axisTick: { show: false }, axisLine: { lineStyle: { color: borde } }, axisLabel: { color: txt2, interval: 0, formatter: (v: string) => (this.el().nativeElement.clientWidth < 460 ? "'" + v.slice(2) : v) } },
      yAxis: { type: 'value', splitLine: { lineStyle: { color: grid } }, axisLabel: { color: txt2, formatter: (v: number) => nf0.format(v) } },
      series: [{ type: 'bar', barMaxWidth: 28, data: d.map(b => ({ value: b.valor, itemStyle: { color: c1, opacity: b.parcial ? 0.45 : 1, borderRadius: [4, 4, 0, 0] } })) }]
    }, true);
  }
  ngOnDestroy() { this.ro?.disconnect(); this.mq?.removeEventListener('change', this.cb); this.chart?.dispose(); }
}