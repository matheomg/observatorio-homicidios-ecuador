import { Component, computed, effect, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { API, nf, nf0 } from '../api';
import { EcoChart, Tema } from '../componentes/eco-chart';
import { Filtros, FiltrosComp, GRUPOS_MOTIVO } from '../componentes/filtros';

interface Resp {
  total: number; desde: string; hasta: string;
  kpi: { pct_fuego: number; pct_hombres: number; pct_urbano: number | null; edad_mediana: number | null };
  serie: { mes: string; n: number }[];
  cantones: { canton_id: string; canton: string; provincia: string; n: number; tasa_anual: number | null }[];
  dia_hora: { matriz: number[][]; excluidos: number };
  edad: { grupo: string; n: number }[]; motivo: { grupo: string; n: number }[]; arma: { arma: string; n: number }[];
  calidad: { campo: string; n: number; pct: number; nota: string }[];
}
const DIAS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'];

@Component({
  selector: 'app-exploracion',
  imports: [EcoChart, FiltrosComp],
  template: `
  <h1>Exploración de los homicidios</h1>
  <p class="muted">Cómo se distribuyen los homicidios en el tiempo, el territorio y sus características. Todo responde a los filtros de arriba, los mismos del mapa de puntos.</p>
  @if (error()) { <p class="aviso">{{ error() }}</p> }
  <app-filtros />

  @if (r(); as d) {
    <section class="grid-kpi" aria-label="Indicadores">
      <div class="card kpi"><div class="v">{{ f0(d.total) }}</div><div class="l">homicidios entre {{ fecha(d.desde) }} y {{ fecha(d.hasta) }}</div></div>
      <div class="card kpi"><div class="v">{{ nf1(d.kpi.pct_fuego) }} %</div><div class="l">con arma de fuego</div></div>
      <div class="card kpi"><div class="v">{{ nf1(d.kpi.pct_hombres) }} %</div><div class="l">de las víctimas son hombres</div></div>
      <div class="card kpi"><div class="v">{{ d.kpi.edad_mediana ?? '—' }} años</div><div class="l">edad mediana de la víctima</div></div>
    </section>

    <div class="card">
      <h2>Evolución mensual</h2>
      <app-eco-chart [construir]="gSerie()" etiqueta="Homicidios por mes" [alto]="260" />
    </div>

    <section class="dos">
      <div class="card">
        <h2>Cantones con más homicidios</h2>
        <app-eco-chart [construir]="gCantones()" etiqueta="Diez cantones con más homicidios" [alto]="320" />
        <p class="muted nota">La barra es el número de homicidios; al pasar el cursor se ve la tasa anual por 100.000 habitantes (población de 2025). Con tasa, el orden cambia: Durán y Machala superan a Guayaquil.</p>
      </div>
      <div class="card">
        <h2>Día de la semana y hora</h2>
        <app-eco-chart [construir]="gDiaHora()" etiqueta="Homicidios por día de la semana y hora" [alto]="320" />
        <p class="muted nota">Se excluyen {{ f0(d.dia_hora.excluidos) }} homicidios con hora registrada como 00:00 por defecto. La hora está redondeada a múltiplos de 5 minutos en casi todos los casos, así que se lee por franjas, no por minuto.</p>
      </div>
    </section>

    <section class="tres">
      <div class="card"><h2>Edad de la víctima</h2><app-eco-chart [construir]="gEdad()" etiqueta="Homicidios por grupo de edad" [alto]="240" /></div>
      <div class="card"><h2>Tipo de arma</h2><app-eco-chart [construir]="gArma()" etiqueta="Homicidios por tipo de arma" [alto]="240" /></div>
      <div class="card"><h2>Motivo (grupo)</h2><app-eco-chart [construir]="gMotivo()" etiqueta="Homicidios por grupo de motivo" [alto]="240" />
        <p class="muted nota">El criterio de las etiquetas de motivo cambió en enero de 2020: no compares años de antes y después sin cuidado.</p></div>
    </section>

    <div class="card">
      <h2>Calidad de los datos</h2>
      <div class="tabla-wrap"><table>
        <thead><tr><th>Problema</th><th class="n">Casos</th><th class="n">% del total</th><th>Efecto</th></tr></thead>
        <tbody>@for (q of d.calidad; track q.campo) { <tr><td>{{ q.campo }}</td><td class="n">{{ f0(q.n) }}</td><td class="n">{{ nf1(q.pct) }} %</td><td class="muted">{{ q.nota }}</td></tr> }</tbody>
      </table></div>
    </div>
  } @else if (!error()) { <p class="muted">Calculando…</p> }
  `,
  styles: [`
    h2 { font-size: 15px; margin: 0 0 8px; }
    .card + .card { margin-top: 14px; }
    .dos { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 14px; margin: 14px 0; } .dos .card + .card, .tres .card + .card { margin-top: 0; }
    .tres { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin: 14px 0; }
    .tabla-wrap { overflow: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
    th { text-align: left; font-weight: 600; color: var(--text-secondary); border-bottom: 1px solid var(--border); padding: 5px 8px; }
    td { padding: 5px 8px; border-bottom: 1px solid var(--grid); } .n { text-align: right; }
    @media (max-width: 1000px) { .dos, .tres { grid-template-columns: 1fr; } }
  `]
})
export class Exploracion {
  private http = inject(HttpClient);
  private fil = inject(Filtros);
  f0 = (n: number) => nf0.format(n); nf1 = (n: number) => nf.format(n);
  fecha = (s: string) => new Date(s + 'T00:00:00').toLocaleDateString('es-EC', { month: 'short', year: 'numeric' });
  r = signal<Resp | null>(null);
  error = signal('');
  private ultimo = 0; private espera: any;

  constructor() {
    effect(() => {
      const q = this.fil.query(); clearTimeout(this.espera);
      this.espera = setTimeout(() => this.pedir(q), 250);
    });
  }
  private pedir(q: Record<string, string>) {
    const id = ++this.ultimo;
    this.http.get<Resp>(`${API}/exploracion`, { params: q }).subscribe({
      next: x => { if (id === this.ultimo) { this.r.set(x); this.error.set(''); } },
      error: e => { if (id === this.ultimo) { this.r.set(null); this.error.set(e?.error?.detail && typeof e.error.detail === 'string' ? e.error.detail : `No se pudo cargar la exploración (${e.message}).`); } }
    });
  }

  private eje = (t: Tema) => ({ axisLine: { lineStyle: { color: t.borde } }, axisTick: { show: false }, axisLabel: { color: t.txt2 }, splitLine: { lineStyle: { color: t.grid } } });
  private tip = (t: Tema) => ({ backgroundColor: t.sup, borderColor: t.borde, textStyle: { color: t.txt } });

  gSerie = computed(() => { const d = this.r()?.serie ?? []; return (t: Tema) => ({
    grid: { left: 46, right: 14, top: 12, bottom: 26 }, tooltip: { trigger: 'axis', ...this.tip(t), valueFormatter: (v: number) => nf0.format(v) + ' homicidios' },
    xAxis: { type: 'category', data: d.map(x => x.mes), boundaryGap: false, ...this.eje(t), splitLine: { show: false }, axisLabel: { color: t.txt2, formatter: (v: string) => (d.length > 30 ? (v.endsWith('-01') ? v.slice(0, 4) : '') : v) } },
    yAxis: { type: 'value', ...this.eje(t), axisLine: { show: false } },
    series: [{ type: 'line', data: d.map(x => x.n), showSymbol: false, lineStyle: { width: 2, color: t.c1 }, itemStyle: { color: t.c1 } }] }); });

  gCantones = computed(() => { const d = [...(this.r()?.cantones ?? [])].reverse(); return (t: Tema) => ({
    grid: { left: 96, right: 24, top: 6, bottom: 22 },
    tooltip: { trigger: 'item', ...this.tip(t), formatter: (p: any) => { const c = d[p.dataIndex]; return `<b>${c.canton}</b> (${c.provincia})<br>${nf0.format(c.n)} homicidios<br>Tasa anual: ${c.tasa_anual == null ? '—' : nf.format(c.tasa_anual) + ' por 100.000'}`; } },
    xAxis: { type: 'value', ...this.eje(t), axisLine: { show: false } },
    yAxis: { type: 'category', data: d.map(c => c.canton.charAt(0) + c.canton.slice(1).toLowerCase()), ...this.eje(t), splitLine: { show: false }, axisLabel: { color: t.txt, fontSize: 12 } },
    series: [{ type: 'bar', data: d.map(c => c.n), barMaxWidth: 16, itemStyle: { color: t.c1, borderRadius: [0, 3, 3, 0] } }] }); });

  gDiaHora = computed(() => { const m = this.r()?.dia_hora.matriz ?? []; const datos: number[][] = []; let mx = 1;
    m.forEach((fila, y) => fila.forEach((v, x) => { datos.push([x, y, v]); mx = Math.max(mx, v); }));
    return (t: Tema) => ({
      grid: { left: 70, right: 14, top: 8, bottom: 56 },
      tooltip: { position: 'top', ...this.tip(t), formatter: (p: any) => `${DIAS[p.value[1]]}, ${String(p.value[0]).padStart(2, '0')}:00 a ${String(p.value[0]).padStart(2, '0')}:59<br><b>${nf0.format(p.value[2])}</b> homicidios` },
      xAxis: { type: 'category', data: Array.from({ length: 24 }, (_, h) => String(h)), splitArea: { show: false }, ...this.eje(t), splitLine: { show: false }, axisLabel: { color: t.txt2, interval: 2 } },
      yAxis: { type: 'category', data: DIAS, inverse: true, ...this.eje(t), splitLine: { show: false }, axisLabel: { color: t.txt } },
      visualMap: { min: 0, max: mx, calculable: false, orient: 'horizontal', left: 'center', bottom: 0, itemWidth: 12, itemHeight: 160, text: ['más', 'menos'], textStyle: { color: t.txt2 }, inRange: { color: [t.sup, t.c1] } },
      series: [{ type: 'heatmap', data: datos, itemStyle: { borderColor: t.sup, borderWidth: 1 } }] }); });

  private barras = (nombre: string, cat: string[], val: number[], total: number, horizontal: boolean) => (t: Tema) => ({
    grid: { left: horizontal ? 110 : 40, right: 16, top: 8, bottom: horizontal ? 22 : 48 },
    tooltip: { trigger: 'item', ...this.tip(t), formatter: (p: any) => `${p.name}<br><b>${nf0.format(p.value)}</b> (${nf.format(100 * p.value / Math.max(1, total))} %)` },
    xAxis: horizontal ? { type: 'value', ...this.eje(t), axisLine: { show: false } } : { type: 'category', data: cat, ...this.eje(t), splitLine: { show: false }, axisLabel: { color: t.txt2, rotate: 40 } },
    yAxis: horizontal ? { type: 'category', data: cat, inverse: true, ...this.eje(t), splitLine: { show: false }, axisLabel: { color: t.txt, fontSize: 12 } } : { type: 'value', ...this.eje(t), axisLine: { show: false } },
    series: [{ name: nombre, type: 'bar', data: val, barMaxWidth: horizontal ? 16 : 28, itemStyle: { color: t.c1, borderRadius: horizontal ? [0, 3, 3, 0] : [3, 3, 0, 0] } }] });

  gEdad = computed(() => { const d = this.r()?.edad ?? []; return this.barras('Edad', d.map(x => x.grupo), d.map(x => x.n), this.r()?.total ?? 1, false); });
  gArma = computed(() => { const d = this.r()?.arma ?? []; return this.barras('Arma', d.map(x => x.arma), d.map(x => x.n), this.r()?.total ?? 1, true); });
  gMotivo = computed(() => { const d = (this.r()?.motivo ?? []).filter(x => x.n > 0); return this.barras('Motivo', d.map(x => x.grupo === 'SIN_GRUPO' ? 'Sin grupo' : (GRUPOS_MOTIVO.find(g => g.v === x.grupo)?.t.split(' · ')[1].split(',')[0] ?? x.grupo)), d.map(x => x.n), this.r()?.total ?? 1, true); });
}
