import { Component, ElementRef, OnDestroy, afterNextRender, effect, input, viewChild } from '@angular/core';
import * as echarts from 'echarts/core';
import { LineChart } from 'echarts/charts';
import { GridComponent, TooltipComponent, LegendComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import { Punto, mesCorto, nf0 } from '../api';
echarts.use([LineChart, GridComponent, TooltipComponent, LegendComponent, CanvasRenderer]);

export interface SerieDef { key: 'total' | 'fuego' | 'noche' | 'dia'; nombre: string; token: string; }

@Component({
  selector: 'app-serie-chart',
  template: `<div #el class="c" role="img" [attr.aria-label]="etiqueta()"></div>`,
  styles: [`.c { width: 100%; height: 100%; min-height: 280px; }`]
})
export class SerieChart implements OnDestroy {
  datos = input.required<Punto[]>();
  series = input.required<SerieDef[]>();
  etiqueta = input('Serie mensual de homicidios');
  private el = viewChild.required<ElementRef<HTMLDivElement>>('el');
  private chart?: echarts.ECharts; private ro?: ResizeObserver; private mq?: MediaQueryList; private cb = () => this.pintar();

  constructor() {
    afterNextRender(() => {
      this.chart = echarts.init(this.el().nativeElement, undefined, { renderer: 'canvas' });
      this.ro = new ResizeObserver(() => this.chart?.resize()); this.ro.observe(this.el().nativeElement);
      this.mq = matchMedia('(prefers-color-scheme: dark)'); this.mq.addEventListener('change', this.cb);
      this.pintar();
    });
    effect(() => { this.datos(); this.series(); this.pintar(); });
  }

  private v(n: string, d: string) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim() || d; }

  private pintar() {
    if (!this.chart) return;
    const d = this.datos(), S = this.series();
    const txt = this.v('--text-primary', '#191919'), txt2 = this.v('--text-secondary', '#5c5c5c'), borde = this.v('--border', '#dcdfe4'), grid = this.v('--grid', '#e6e8ec'), sup = this.v('--surface-1', '#fff');
    const col = S.map(s => this.v(s.token, '#257de0'));
    this.chart.setOption({
      animation: false, textStyle: { color: txt2 },
      grid: { left: 44, right: 16, top: S.length > 1 ? 34 : 12, bottom: 26 },
      legend: { show: S.length > 1, top: 0, left: 0, icon: 'roundRect', itemWidth: 16, itemHeight: 3, textStyle: { color: txt } },
      tooltip: {
        trigger: 'axis', backgroundColor: sup, borderColor: borde, textStyle: { color: txt }, axisPointer: { type: 'line', lineStyle: { color: txt2, width: 1 } },
        formatter: (ps: any[]) => `<div style="color:${txt2};margin-bottom:4px">${mesCorto(ps[0].axisValue + '-01')}</div>` +
          ps.map(p => `<div><span style="display:inline-block;width:14px;height:2px;background:${p.color};vertical-align:middle;margin-right:6px"></span><b>${nf0.format(p.value)}</b> <span style="color:${txt2}">${p.seriesName}</span></div>`).join('')
      },
      xAxis: { type: 'category', data: d.map(p => p.mes.slice(0, 7)), boundaryGap: false, axisTick: { show: false }, axisLine: { lineStyle: { color: borde } },
        axisLabel: { color: txt2, interval: (_i: number, v: string) => v.endsWith('-01'), formatter: (v: string) => v.slice(0, 4) } },
      yAxis: { type: 'value', splitLine: { lineStyle: { color: grid } }, axisLabel: { color: txt2 } },
      series: S.map((s, i) => ({ name: s.nombre, type: 'line', data: d.map(p => p[s.key]), showSymbol: false, symbolSize: 8, lineStyle: { width: 2, color: col[i] }, itemStyle: { color: col[i], borderColor: sup, borderWidth: 2 }, emphasis: { focus: 'none' } }))
    }, true);
  }

  ngOnDestroy() { this.ro?.disconnect(); this.mq?.removeEventListener('change', this.cb); this.chart?.dispose(); }
}