import { Component, ElementRef, OnDestroy, afterNextRender, effect, input, viewChild } from '@angular/core';
import * as echarts from 'echarts/core';
import { CustomChart } from 'echarts/charts';
import { GridComponent, TooltipComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import { nf } from '../api';
echarts.use([CustomChart, GridComponent, TooltipComponent, CanvasRenderer]);

export interface Fila { etiqueta: string; est: number; lo: number; hi: number; }

/** Efectos en % con IC95; la línea vertical marca "sin efecto" (0 %). */
@Component({
  selector: 'app-forest-chart',
  template: `<div #el class="c" role="img" [attr.aria-label]="'Efectos estimados con intervalo de confianza del 95 %. Los valores están en la tabla.'" [style.height.px]="filas().length * 54 + 56"></div>`,
  styles: [`.c { width: 100%; }`]
})
export class ForestChart implements OnDestroy {
  filas = input.required<Fila[]>();
  private el = viewChild.required<ElementRef<HTMLDivElement>>('el');
  private chart?: echarts.ECharts; private ro?: ResizeObserver; private mq?: MediaQueryList; private cb = () => this.pintar();

  constructor() {
    afterNextRender(() => {
      this.chart = echarts.init(this.el().nativeElement);
      this.ro = new ResizeObserver(() => this.chart?.resize()); this.ro.observe(this.el().nativeElement);
      this.mq = matchMedia('(prefers-color-scheme: dark)'); this.mq.addEventListener('change', this.cb); this.pintar();
    });
    effect(() => { this.filas(); this.pintar(); });
  }
  private v(n: string, d: string) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim() || d; }

  private pintar() {
    if (!this.chart) return;
    const F = this.filas(); const c = this.v('--series-1', '#257de0'), txt = this.v('--text-primary', '#191919'), txt2 = this.v('--text-secondary', '#5c5c5c'), borde = this.v('--border', '#dcdfe4'), grid = this.v('--grid', '#e6e8ec'), sup = this.v('--surface-1', '#fff');
    const lo = Math.min(...F.map(f => f.lo), -10), hi = Math.max(...F.map(f => f.hi), 10);
    this.chart.setOption({
      animation: false, textStyle: { color: txt2 },
      grid: { left: 290, right: 24, top: 8, bottom: 30 },
      tooltip: { trigger: 'item', backgroundColor: sup, borderColor: borde, textStyle: { color: txt },
        formatter: (p: any) => { const f = F[p.value[0]]; return `<div style="color:${txt2}">${f.etiqueta}</div><b>${nf.format(f.est)} %</b> <span style="color:${txt2}">IC95 ${nf.format(f.lo)} % a ${nf.format(f.hi)} %</span>`; } },
      xAxis: { type: 'value', min: Math.floor(lo / 20) * 20, max: Math.ceil(hi / 20) * 20, interval: 20, splitLine: { lineStyle: { color: grid } }, axisLabel: { color: txt2, formatter: '{value} %' } },
      yAxis: { type: 'category', inverse: true, data: F.map(f => f.etiqueta), axisTick: { show: false }, axisLine: { show: false, onZero: false }, axisLabel: { color: txt, width: 270, overflow: 'break', lineHeight: 15 } },
      series: [{ type: 'custom', data: F.map((f, i) => [i, f.est, f.lo, f.hi]),
        renderItem: (params: any, api: any) => {
          const i = api.value(0), y = api.coord([api.value(1), i])[1], x0 = api.coord([api.value(2), i])[0], x1 = api.coord([api.value(3), i])[0], xm = api.coord([api.value(1), i])[0];
          const ch: any[] = [
            { type: 'line', shape: { x1: x0, y1: y, x2: x1, y2: y }, style: { stroke: c, lineWidth: 2 } },
            { type: 'circle', shape: { cx: xm, cy: y, r: 5 }, style: { fill: c, stroke: sup, lineWidth: 2 } }];
          if (params.dataIndex === 0) { const z = api.coord([0, 0])[0], cs = params.coordSys; ch.unshift({ type: 'line', shape: { x1: z, y1: cs.y, x2: z, y2: cs.y + cs.height }, style: { stroke: txt2, lineWidth: 1, lineDash: [4, 3] } }); }
          return { type: 'group', children: ch };
        } }]
    }, true);
  }
  ngOnDestroy() { this.ro?.disconnect(); this.mq?.removeEventListener('change', this.cb); this.chart?.dispose(); }
}