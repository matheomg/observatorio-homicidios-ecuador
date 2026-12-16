import { Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Api, Perfil, PerfilCategoria, nf0 } from '../api';
import { BarrasAnuales } from '../componentes/barras-anuales';

const NOMBRES: Record<string, Record<string, string>> = {
  arma: { 'ARMA DE FUEGO': 'Arma de fuego', 'ARMA BLANCA': 'Arma blanca', 'OTROS': 'Otros', 'ARMA CONTUNDENTE': 'Arma contundente', 'CONSTRICTORA': 'Constrictora', 'SUSTANCIAS': 'Sustancias' },
  sexo: { 'HOMBRE': 'Hombre', 'MUJER': 'Mujer', 'NO DETERMINADO': 'No determinado' },
  area_hecho: { 'URBANO': 'Urbano', 'RURAL': 'Rural' },
  tipo_muerte: { 'ASESINATO': 'Asesinato', 'HOMICIDIO': 'Homicidio', 'FEMICIDIO': 'Femicidio', 'SICARIATO': 'Sicariato' }
};
const TITULOS: [string, string][] = [['arma', 'Arma'], ['sexo', 'Sexo de la víctima'], ['area_hecho', 'Área del hecho'], ['tipo_muerte', 'Tipo de muerte']];

@Component({
  selector: 'app-portada',
  imports: [RouterLink, BarrasAnuales],
  template: `
  <div class="portada">
    <header class="hero">
      <p class="kicker">Estudio y observatorio</p>
      <h1>Violencia letal y toques de queda en Ecuador</h1>
      <p class="lead">Los homicidios intencionales registrados por el Ministerio del Interior entre 2014 y 2026, un pronóstico por subcircuito con su incertidumbre
        y una evaluación de los toques de queda. Esta página resume cómo son los datos antes de entrar a cada parte.</p>
      <p class="acciones">
        <a class="btn-link primario" routerLink="/modelos/semaforo">Ver el mapa y el semáforo</a>
        <a class="btn-link" routerLink="/modelos">Leer el estudio</a>
      </p>
    </header>

    @if (p(); as d) {
      <section aria-labelledby="t-perfil">
        <h2 id="t-perfil">Perfil de los datos</h2>
        <div class="grid-kpi">
          <div class="card kpi"><div class="v">{{ f0(d.general.eventos) }}</div><div class="l">homicidios registrados</div></div>
          <div class="card kpi"><div class="v periodo">{{ periodo() }}</div><div class="l">periodo cubierto (2026 hasta septiembre)</div></div>
          <div class="card kpi"><div class="v">{{ d.general.cantones }}</div><div class="l">cantones con registros, en {{ d.general.provincias }} provincias</div></div>
          <div class="card kpi"><div class="v">{{ f0(d.general.subcircuitos) }}</div><div class="l">subcircuitos, {{ f0(d.general.subcircuitos_modelo) }} en los modelos</div></div>
          <div class="card kpi"><div class="v">{{ d.general.coord_valida_pct.toString().replace('.', ',') }} %</div><div class="l">con coordenada válida</div></div>
        </div>

        <div class="dos">
          <div class="card">
            <h3>Homicidios registrados por año</h3>
            <div class="alto"><app-barras-anuales [datos]="barras()" /></div>
            <p class="muted nota">2026 cubre solo enero a septiembre (barra más clara). Octubre a diciembre de 2026 es una reserva sellada y no se publica.</p>
          </div>
          <div class="card">
            <h3>Lo que muestran los datos</h3>
            <ul class="hallazgos">
              @for (h of hallazgos(); track h) { <li>{{ h }}</li> }
            </ul>
            <p class="muted nota">Son descripciones del registro, no explicaciones: un cambio en el registro o en cómo se clasifica también movería estas cifras.</p>
          </div>
        </div>

        <div class="card">
          <h3>Calidad del registro por año</h3>
          <details open>
            <summary>Ver la tabla por año</summary>
            <div class="scroll"><table>
              <thead><tr><th>Año</th><th class="num">Homicidios</th><th class="num">Coordenada válida</th><th class="num">Minuto múltiplo de 5</th><th class="num">Arma de fuego</th><th class="num">Entre 23:00 y 04:59</th><th class="num">Edad registrada</th></tr></thead>
              <tbody>
                @for (a of d.anual; track a.anio) {
                  <tr><td>{{ a.anio }}@if (a.anio === ultimoAnio()) { <span class="muted"> (ene-sep)</span> }</td><td class="num">{{ f0(a.eventos) }}</td>
                    <td class="num">@if (a.coord_valida_pct < 90) { <span class="alerta" title="Menos de 90 %">▲ </span> }{{ pc(a.coord_valida_pct) }}</td>
                    <td class="num">{{ pc(a.hora_multiplo5_pct) }}</td><td class="num">{{ pc(a.arma_fuego_pct) }}</td><td class="num">{{ pc(a.noche_pct) }}</td><td class="num">{{ pc(a.edad_pct) }}</td></tr>
                }
              </tbody>
            </table></div>
            <p class="muted nota">▲ marca los años con menos de 90 % de coordenadas válidas.</p>
          </details>
        </div>

        <div class="dos">
          <div class="card">
            <h3>Qué tan completo viene cada campo</h3>
            <ul class="barras">
              @for (c of d.completitud; track c.campo) {
                <li><span class="et">{{ c.etiqueta }}</span>
                  <span class="pista" role="img" [attr.aria-label]="c.etiqueta + ': ' + pc(c.pct)"><span class="relleno" [style.width.%]="c.pct"></span></span>
                  <span class="val">@if (c.pct < 90) { <span class="alerta">▲ </span> }{{ pc(c.pct) }}</span></li>
              }
            </ul>
            <p class="muted nota">▲ marca los campos con menos de 90 % completo. Las filas idénticas ({{ f0(d.general.filas_duplicadas) }}) se conservan: pueden ser víctimas distintas del mismo hecho.</p>
          </div>
          <div class="card">
            <h3>De qué están hechos los registros</h3>
            @for (t of titulos; track t[0]) {
              <h4>{{ t[1] }}</h4>
              <ul class="barras corta">
                @for (c of top(t[0]); track c.categoria) {
                  <li><span class="et">{{ nombre(t[0], c.categoria) }}</span>
                    <span class="pista" role="img" [attr.aria-label]="nombre(t[0], c.categoria) + ': ' + pc(100 * c.n / d.general.eventos)"><span class="relleno" [style.width.%]="100 * c.n / d.general.eventos"></span></span>
                    <span class="val">{{ pc(100 * c.n / d.general.eventos) }}</span></li>
                }
              </ul>
            }
          </div>
        </div>
      </section>
    } @else if (error()) {
      <p class="aviso">No se pudo leer el perfil de los datos. Revisa que la API esté activa.</p>
    }

    <section aria-labelledby="t-nav">
      <h2 id="t-nav">Dónde seguir</h2>
      <div class="secciones">
        <a class="card sec" routerLink="/modelos"><span class="n">1</span><h3>El estudio</h3><p>Pregunta de investigación, objetivos, hipótesis, datos, métodos, resultados y límites.</p></a>
        <a class="card sec" routerLink="/modelos/semaforo"><span class="n">2</span><h3>Mapa y semáforo</h3><p>Semáforo de riesgo por cantón, pronóstico del primer trimestre de 2026 y ficha de cada cantón.</p></a>
        <a class="card sec" routerLink="/causal"><span class="n">3</span><h3>Resultados causales</h3><p>El efecto estimado de los toques de queda, con los criterios que se cumplieron y los que no.</p></a>
        <a class="card sec" routerLink="/datos"><span class="n">4</span><h3>Datos y API</h3><p>Catálogo, diccionario de datos, descargas en CSV y ejemplos para consumirlos.</p></a>
      </div>
    </section>
  </div>
  `,
  styles: [`
    .portada { max-width: 1100px; margin: 0 auto; padding-bottom: 32px; }
    .kicker { margin: 0 0 8px; font-size: 11px; text-transform: uppercase; letter-spacing: .12em; color: var(--accent); font-weight: 600; }
    .hero { background: var(--surface-1); margin: -18px 0 0; padding: 34px 0 24px; box-shadow: 0 0 0 100vmax var(--surface-1); clip-path: inset(0 -100vmax); border-bottom: 1px solid var(--border); }
    h1 { font-size: 38px; line-height: 1.12; margin: 0 0 10px; } h2 { font-size: 22px; margin: 34px 0 12px; } h3 { font-family: var(--serif); font-size: 16px; font-weight: 600; margin: 0 0 8px; } h4 { font-size: 13px; margin: 14px 0 4px; color: var(--text-secondary); }
    .lead { font-size: 16px; color: var(--text-secondary); max-width: 780px; margin: 0 0 16px; }
    .acciones { display: flex; gap: 10px; flex-wrap: wrap; margin: 0 0 8px; }
    .btn-link { display: inline-block; padding: 9px 16px; border: 1px solid var(--border); border-radius: 4px; text-decoration: none; color: var(--text-primary); background: var(--surface-1); font-weight: 600; }
    .btn-link.primario { background: var(--banda); border-color: var(--banda); color: #fff; } .btn-link:hover { outline: 1px solid var(--accent); }
    .dos { display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: 12px; margin-top: 12px; } .card { margin-top: 0; } .dos + .card, .card + .dos { margin-top: 12px; }
    section > .card { margin-top: 12px; }
    .periodo { white-space: nowrap; } .alto { height: 280px; } .nota { font-size: 12px; margin: 8px 0 0; }
    .hallazgos { margin: 0; padding-left: 18px; display: grid; gap: 8px; } .hallazgos li { line-height: 1.45; }
    .barras { list-style: none; margin: 0; padding: 0; display: grid; gap: 7px; }
    .barras li { display: grid; grid-template-columns: 150px 1fr 64px; gap: 10px; align-items: center; font-size: 13px; } .barras.corta li { grid-template-columns: 130px 1fr 56px; }
    .pista { display: block; height: 8px; background: var(--surface-2); border-radius: 4px; overflow: hidden; } .relleno { display: block; height: 100%; background: var(--series-1); border-radius: 4px; }
    .val { text-align: right; font-variant-numeric: tabular-nums; } .alerta { color: var(--text-primary); font-weight: 700; }
    summary { cursor: pointer; color: var(--accent); margin-bottom: 8px; } .scroll { overflow-x: auto; } .num { text-align: right; font-variant-numeric: tabular-nums; }
    .secciones { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }
    .sec { display: block; text-decoration: none; color: inherit; position: relative; padding: 16px 16px 18px; } .sec:hover { border-color: var(--accent); }
    .sec .n { display: inline-flex; width: 24px; height: 24px; align-items: center; justify-content: center; border-radius: 50%; background: var(--banda); color: #fff; font-size: 12px; font-weight: 700; margin-bottom: 8px; }
    .sec h3 { font-size: 16px; } .sec p { margin: 0; color: var(--text-secondary); font-size: 13px; line-height: 1.45; }
    @media (max-width: 720px) { h1 { font-size: 28px; } .dos { grid-template-columns: 1fr; } .barras li, .barras.corta li { grid-template-columns: 110px 1fr 56px; } }
  `]
})
export class Portada {
  private api = inject(Api);
  titulos = TITULOS;
  p = signal<Perfil | null>(null); error = signal(false);
  f0 = (x: number) => nf0.format(x);
  pc = (x: number) => x.toFixed(1).replace('.', ',') + ' %';
  ultimoAnio = computed(() => this.p()?.anual.at(-1)?.anio ?? 0);
  periodo = computed(() => { const g = this.p()?.general; return g ? `${g.desde.slice(0, 4)}–${g.hasta.slice(0, 4)}` : ''; });
  barras = computed(() => { const a = this.p()?.anual ?? []; const u = a.at(-1)?.anio; return a.map(x => ({ anio: x.anio, valor: x.eventos, parcial: x.anio === u })); });
  hallazgos = computed(() => {
    const a = this.p()?.anual ?? []; if (!a.length) return [];
    const g = (y: number) => a.find(x => x.anio === y);
    const a20 = g(2020), a25 = g(2025); const out: string[] = [];
    if (a20 && a25) {
      out.push(`El registro pasa de ${nf0.format(a20.eventos)} homicidios en 2020 a ${nf0.format(a25.eventos)} en 2025, unas ${(a25.eventos / a20.eventos).toFixed(1).replace('.', ',')} veces el nivel de 2020.`);
      out.push(`La proporción con arma de fuego sube de ${this.pc(a20.arma_fuego_pct)} en 2020 a ${this.pc(a25.arma_fuego_pct)} en 2025.`);
    }
    const malas = a.filter(x => x.coord_valida_pct < 90).map(x => x.anio);
    if (malas.length) out.push(`En ${malas.join(', ')} menos de 90 % de los registros tienen coordenada válida; por eso los análisis con coordenadas parten en 2020.`);
    const m5 = a.map(x => x.hora_multiplo5_pct);
    out.push(`El minuto del hecho es múltiplo de 5 en ${this.pc(Math.min(...m5))} a ${this.pc(Math.max(...m5))} de los registros: la hora es aproximada, y por eso la evaluación de los toques de queda usa bloques horarios.`);
    return out;
  });
  top(v: string): PerfilCategoria[] { return (this.p()?.categorias ?? []).filter(c => c.variable === v && c.n / (this.p()?.general.eventos ?? 1) >= 0.001).slice(0, v === 'arma' ? 4 : 5); }
  nombre(v: string, c: string) { return NOMBRES[v]?.[c] ?? c; }
  constructor() { this.api.perfil().subscribe({ next: x => this.p.set(x), error: () => this.error.set(true) }); }
}