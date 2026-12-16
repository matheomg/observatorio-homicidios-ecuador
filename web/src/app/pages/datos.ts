import { Component, computed, inject, signal } from '@angular/core';
import { API, API_RAIZ, Api, Columna, Conjunto, nf0 } from '../api';

@Component({
  selector: 'app-datos',
  template: `
  <article class="doc">
    <h1>Datos y API</h1>
    <p class="lead">Los datos y resultados del estudio se pueden consultar por una API de lectura, documentada, y descargar completos en CSV. No hace falta pedirlos.</p>

    <section class="card">
      <h2>Dirección base</h2>
      <pre><code>{{ base }}</code></pre>
      <p class="muted">Los ejemplos de esta página usan la dirección desde la que abriste el sitio. Si la API está en otro servidor, solo cambia esa dirección.</p>
      <p>
        <a [href]="raiz + '/docs'" target="_blank" rel="noopener">Documentación interactiva (Swagger)</a> ·
        <a [href]="raiz + '/redoc'" target="_blank" rel="noopener">Documentación de referencia (ReDoc)</a> ·
        <a [href]="raiz + '/openapi.json'" target="_blank" rel="noopener">Especificación OpenAPI</a>
      </p>
      @if (salud(); as s) { <p class="muted">Versión {{ s.version }} · datos hasta {{ s.ultimo_mes }}</p> } @else if (error()) { <p class="aviso">No se pudo conectar con la API en {{ raiz }}.</p> }
    </section>

    <section class="card">
      <h2>Conjuntos de datos</h2>
      <div class="scroll"><table>
        <thead><tr><th>Conjunto</th><th>Descripción</th><th class="num">Filas</th><th class="num">Columnas</th><th>Descarga</th></tr></thead>
        <tbody>
          @for (c of conjuntos(); track c.conjunto) {
            <tr><td><button class="btn" (click)="elegir(c.conjunto)" [attr.aria-pressed]="sel() === c.conjunto">{{ c.conjunto }}</button></td>
              <td><strong>{{ c.titulo }}</strong><br /><span class="muted">{{ c.descripcion }}</span></td>
              <td class="num">{{ f0(c.filas) }}</td><td class="num">{{ c.columnas }}</td>
              <td><a [href]="raiz + c.csv" download>CSV</a></td></tr>
          }
        </tbody>
      </table></div>
    </section>

    <section class="card">
      <h2>Diccionario de datos: {{ sel() }}</h2>
      <p class="muted">Elige un conjunto en la tabla de arriba para ver sus columnas.</p>
      <div class="scroll"><table>
        <thead><tr><th>Columna</th><th>Tipo</th><th>Descripción</th></tr></thead>
        <tbody>@for (k of columnas(); track k.columna) { <tr><td><code>{{ k.columna }}</code></td><td class="muted">{{ k.tipo }}</td><td>{{ k.descripcion }}</td></tr> }</tbody>
      </table></div>
    </section>

    <section class="card">
      <h2>Ejemplos</h2>
      <h3>Línea de comandos</h3><pre><code>{{ ejCurl() }}</code></pre>
      <h3>Python</h3><pre><code>{{ ejPython() }}</code></pre>
      <h3>R</h3><pre><code>{{ ejR() }}</code></pre>
      <p class="muted">El CSV viene en UTF-8. En Excel usa Datos, Obtener datos, Desde texto o CSV, o agrega <code>?bom=true</code> a la dirección de descarga.</p>
    </section>

    <section class="card" style="margin-bottom:32px">
      <h2>Antes de usar una cifra</h2>
      <ul>
        <li>El total de homicidios es un indicador de violencia letal, no de crimen organizado.</li>
        <li>Las estimaciones causales de los toques de queda son exploratorias o sugerentes hasta la prueba confirmatoria con el Decreto 519.</li>
        <li>El pronóstico sobreestima en los cambios de régimen y mejora poco el ranking frente al promedio de 12 meses.</li>
        <li>Los homicidios de octubre a diciembre de 2026 son una reserva sellada y no se publican.</li>
        <li>Cada resultado trae su archivo de origen y su huella SHA-256 en <code>/v1/metodologia/corridas</code>.</li>
      </ul>
      <h3>Cómo citar</h3>
      <p>Observatorio de homicidios - Ecuador, API v1. Datos de muertes violentas del Ministerio del Interior, enero de 2014 a septiembre de 2026. Consulta: {{ hoy }}.</p>
    </section>
  </article>
  `,
  styles: [`
    .doc { max-width: 1000px; margin: 0 auto; } .lead { font-size: 16px; color: var(--text-secondary); max-width: 760px; } .card { margin-top: 16px; }
    pre { background: var(--surface-2); border: 1px solid var(--border); border-radius: 8px; padding: 12px 14px; overflow: auto; margin: 6px 0 10px; }
    code { font: 13px/1.5 ui-monospace, Consolas, 'Courier New', monospace; } h3 { margin: 14px 0 4px; font-size: 14px; }
    .scroll { max-height: 460px; overflow: auto; } td { font-size: 13px; }
  `]
})
export class Datos {
  private api = inject(Api);
  base = API; raiz = API_RAIZ;
  hoy = new Date().toLocaleDateString('es-EC', { day: 'numeric', month: 'long', year: 'numeric' });
  conjuntos = signal<Conjunto[]>([]); columnas = signal<Columna[]>([]); sel = signal('eventos'); error = signal(false);
  salud = signal<{ estado: string; version: string; ultimo_mes: string } | null>(null);
  f0 = (x: number) => nf0.format(x);
  ejCurl = computed(() => `curl "${this.base}/cantones?color=rojo"\ncurl "${this.base}/eventos?canton_id=0901&desde=2025-01-01&hasta=2025-12-31&limite=100"\ncurl -O "${this.base}/descargas/serie_canton_mes.csv"`);
  ejPython = computed(() => `import pandas as pd\n\ncantones = pd.read_json("${this.base}/cantones")\neventos = pd.read_csv("${this.base}/descargas/eventos.csv")\nserie = pd.read_csv("${this.base}/descargas/serie_canton_mes.csv", parse_dates=["mes"])`);
  ejR = computed(() => `cantones <- jsonlite::fromJSON("${this.base}/cantones")\neventos <- read.csv("${this.base}/descargas/eventos.csv", fileEncoding = "UTF-8")\nserie <- read.csv("${this.base}/descargas/serie_canton_mes.csv", fileEncoding = "UTF-8")`);
  constructor() {
    this.api.conjuntos().subscribe({ next: x => this.conjuntos.set(x), error: () => this.error.set(true) });
    this.api.salud().subscribe({ next: x => this.salud.set(x), error: () => this.error.set(true) });
    this.elegir('eventos');
  }
  elegir(c: string) { this.sel.set(c); this.api.diccionario(c).subscribe({ next: x => this.columnas.set(x), error: () => this.columnas.set([]) }); }
}