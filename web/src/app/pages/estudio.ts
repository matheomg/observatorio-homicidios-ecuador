import { Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Api, Criterio, Resultado, Resumen, ValidacionFinal, nf0 } from '../api';
import { PICKS, pct } from './causal';

const SECCIONES: [string, string][] = [
  ['pregunta', 'Pregunta'], ['objetivos', 'Objetivos'], ['hipotesis', 'Hipótesis'], ['datos', 'Datos'],
  ['metodos', 'Métodos'], ['res-causal', 'Resultados causales'], ['res-pron', 'Resultados del pronóstico'],
  ['limites', 'Límites'], ['confirmacion', 'Confirmación pendiente']
];

@Component({
  selector: 'app-estudio',
  imports: [RouterLink],
  template: `
  <article class="doc">
    <header>
      <p class="muted kicker">Estudio</p>
      <h1>Violencia letal y toques de queda en Ecuador: pronóstico probabilístico y evidencia causal</h1>
      <p class="lead">Un estudio sobre los homicidios en Ecuador entre 2014 y 2026 que combina un pronóstico con incertidumbre
      y una evaluación causal de los toques de queda de 2024 a 2026. Las cifras de esta página se leen de la base de datos del
      observatorio, no están escritas a mano.</p>
      <nav class="indice" aria-label="Secciones del estudio">
        @for (s of secciones; track s[0]) { <button class="btn" (click)="ir(s[0])">{{ s[1] }}</button> }
      </nav>
    </header>

    <section id="pregunta">
      <h2>Pregunta de investigación</h2>
      <p>Entre 2024 y 2026 el gobierno decretó estados de excepción y toques de queda focalizados en provincias y cantones.
      Casi todo decreto se dicta después de un aumento de la violencia, de modo que comparar antes y después sin cuidado confunde
      el efecto de la medida con la regresión a la media.</p>
      <p class="pregunta"><strong>Pregunta principal.</strong> ¿Los toques de queda redujeron los homicidios en las horas en que
      rigieron, o la caída nocturna observada refleja un cambio en cómo se registra la hora del hecho?</p>
      <p class="pregunta"><strong>Pregunta secundaria.</strong> ¿Cuánto de la violencia homicida es predecible un mes adelante,
      a qué escala territorial y con qué información?</p>
    </section>

    <section id="objetivos">
      <h2>Objetivos</h2>
      <p><strong>Objetivo general.</strong> Estimar el efecto de los toques de queda sobre los homicidios y construir un sistema de
      pronóstico probabilístico, validado fuera de muestra, que sirva para monitorear la violencia letal.</p>
      <ol>
        <li>Construir una base de decretos verificada con fuentes primarias, con su territorio, vigencia y horario.</li>
        <li>Estimar el efecto sobre el total semanal de homicidios y sobre la razón noche/día con diferencias en diferencias
        apiladas y triple diferencia.</li>
        <li>Evaluar la robustez de esos efectos: quitar episodios, usar un control sintético, ajustar tendencias, buscar
        desplazamiento a cantones vecinos y probar placebos.</li>
        <li>Pronosticar los homicidios por subcircuito con intervalos y asignar un semáforo de riesgo a cada cantón, y medir qué
        tan bien funcionan fuera de muestra.</li>
        <li>Publicar todo en un observatorio trazable, donde cada cifra tiene su archivo de origen.</li>
      </ol>
    </section>

    <section id="hipotesis">
      <h2>Hipótesis</h2>
      <ul>
        <li><strong>H1.</strong> En los cantones con toque, los homicidios nocturnos caen más que los diurnos, de modo que la razón
        noche/día es menor que uno.</li>
        <li><strong>H2.</strong> Esa caída no se explica solo por un desplazamiento de la hora registrada hacia horas sin toque.</li>
      </ul>
      <p class="muted">Las hipótesis causales y sus criterios de decisión se fijaron en planes con huella digital (SHA-256) antes de
      estimar. Las desviaciones respecto de esos planes se declaran en el repositorio. El pronóstico se trata como una pregunta
      abierta y no como una hipótesis.</p>
    </section>

    <section id="datos">
      <h2>Datos</h2>
      @if (resumen(); as r) {
        <ul>
          <li><strong>{{ f0(r.eventos) }} homicidios</strong> intencionales, de {{ mes(r.desde) }} a {{ mes(r.hasta) }}, en {{ r.cantones }} cantones.
          Fuente: microdatos de muertes violentas del Ministerio del Interior.</li>
          <li><strong>{{ f0(r.subcircuitos_modelo) }} subcircuitos</strong> policiales en el universo del pronóstico, pronosticados mes a mes con origen móvil, de enero de 2023 a septiembre de 2026 ({{ r.origenes }} meses).</li>
          <li><strong>{{ r.decretos }} decretos</strong> de estado de excepción, agrupados en <strong>{{ r.episodios }} episodios</strong> de toque de queda.
          Cada decreto lleva su nivel de verificación: los textos oficiales se distinguen de lo que solo consta en prensa.</li>
          <li><strong>{{ r.estimaciones_causales }} estimaciones causales</strong> cargadas, cada una con el archivo y la línea de origen.</li>
        </ul>
      } @else { <p class="muted">Cargando datos de la API…</p> }
      <p><strong>Reserva sellada.</strong> Los homicidios de octubre a diciembre de 2026 no se usan en ningún modelo ni análisis. Octubre
      está en una tabla aparte que ningún modelo lee, y se reserva para la prueba confirmatoria.</p>
      <p><strong>Qué mide el total.</strong> Es un indicador de violencia letal, no de crimen organizado. Intentamos separar un
      subconjunto probable de crimen organizado a partir del registro y no mejoró el pronóstico, de modo que el estudio usa todos los homicidios.</p>
    </section>

    <section id="metodos">
      <h2>Métodos</h2>
      <h3>Pronóstico y semáforo</h3>
      <p>Conteos mensuales por subcircuito con modelos de conteo (binomial negativa, aprendizaje automático y un modelo de dos etapas), reajustados cada mes con
      origen móvil. La partición es temporal y no aleatoria, porque la violencia es muy persistente y mezclar meses al azar dejaría que el
      modelo viera el futuro. Los hiperparámetros se eligieron solo con el periodo de validación. El semáforo cantonal asigna riesgo bajo,
      medio o alto con reglas de umbral sobre la tasa de homicidios, suavizadas con un modelo de estados ocultos.</p>
      <h3>Diseño causal</h3>
      <p>Diferencias en diferencias apiladas por episodio, estimadas por Poisson de pseudo máxima verosimilitud. Una comparación (M1) contrasta
      cantones con toque frente a cantones con estado de excepción pero sin toque, de modo que el paquete de medidas se cancela. La triple
      diferencia compara la noche con el día. La robustez incluye quitar un episodio a la vez, diferencias en diferencias sintéticas,
      tendencia propia por episodio, desplazamiento a vecinos, sensibilidad a tendencias no paralelas, inferencia agrupada por provincia y placebos horarios.</p>
      <h3>Trazabilidad</h3>
      <p>Cada resultado se guarda con su archivo de origen, la línea y el SHA-256 del archivo. La documentación de la API está en
      <a routerLink="/datos">Datos y API</a>: documentación interactiva, diccionario de datos y descargas en CSV.</p>
    </section>

    <section id="res-causal">
      <h2>Resultados causales</h2>
      <p class="aviso"><strong>Nivel de evidencia: exploratorio o sugerente.</strong> Ninguna cifra es confirmatoria hasta la prueba con el Decreto 519.</p>
      <div class="grid-kpi">
        @for (t of titulares(); track t.etiqueta) {
          <div class="card kpi">
            <div class="v">{{ f1(t.est) }} %</div>
            <div class="l">{{ t.etiqueta }}</div>
            <div class="l muted">IC 95 %: {{ f1(t.lo) }} % a {{ f1(t.hi) }} % · {{ t.estatus }}</div>
          </div>
        }
      </div>
      <h3>Lo que se sostiene</h3>
      <ul>
        <li>El signo negativo del efecto sobre el total persiste al quitar cada episodio, con el control sintético y con tendencia propia por episodio.</li>
        <li>La caída es mucho mayor de noche que de día, y se mantiene frente a cantones con estado de excepción pero sin toque.</li>
      </ul>
      <h3>Lo que no se sostiene</h3>
      <ul>
        @if (fallan().length) { <li>No se cumplen los criterios fijados de antemano para: <strong>{{ fallan().join(', ') }}</strong> (desplazamiento a vecinos, sensibilidad a tendencias no paralelas e inferencia agrupada por provincia).</li> }
        <li>El efecto sobre el total se concentra en dos episodios de 2026, que comparten las provincias de Guayas, Los Ríos y El Oro, así que no son pruebas independientes.</li>
        <li>La magnitud depende del método y no conviene citar una cifra única.</li>
      </ul>
      <p><a routerLink="/modelos/causal">Ver todos los resultados, criterios y estimaciones →</a></p>
    </section>

    <section id="res-pron">
      <h2>Resultados del pronóstico</h2>
      <p>Validación fuera de muestra con origen móvil, por año objetivo: 2024 es el periodo de validación en que se eligió el modelo, 2025 la prueba y 2026 la confirmación (enero a septiembre).
      El modelo final promedia a partes iguales dos distribuciones del conteo mensual por subcircuito: una binomial negativa con la media del modelo de aprendizaje automático y un modelo de dos etapas
      (probabilidad de que haya algún homicidio y, si lo hay, cuántos). Los intervalos del 90 % son conformales por grupos de riesgo: se calibran con los errores de los 12 meses previos, por separado para tres niveles de riesgo.</p>
      @if (validacion().length) {
        <h3>Puntos y ranking</h3>
        <div class="scroll"><table>
          <caption class="muted" style="text-align:left;padding-bottom:6px">Sesgo positivo: el pronóstico esperó más homicidios de los ocurridos. Captura: porcentaje de los homicidios que cae en el 10 % de subcircuitos con mayor pronóstico (126 de {{ resumen() ? f0(resumen()!.subcircuitos_modelo) : '' }}).</caption>
          <thead><tr><th>Año</th><th class="num">Meses</th><th class="num">Homicidios</th><th class="num">Sesgo del modelo final</th><th class="num">Sesgo del promedio 12 m</th><th class="num">Captura del modelo final</th><th class="num">Captura del promedio 12 m</th></tr></thead>
          <tbody>
            @for (v of validacion(); track v.anio) {
              <tr><td>{{ v.anio }}</td><td class="num">{{ v.meses }}</td><td class="num">{{ f0(v.observados) }}</td>
                <td class="num">{{ sg(v.sesgo_final_pct) }}</td><td class="num">{{ sg(v.sesgo_media12m_pct) }}</td>
                <td class="num">{{ pc(v.captura_top10_final) }}</td><td class="num">{{ pc(v.captura_top10_media12m) }}</td></tr>
            }
          </tbody>
        </table></div>
        <h3>Probabilidades e intervalos</h3>
        <div class="scroll"><table>
          <caption class="muted" style="text-align:left;padding-bottom:6px">Brier de la probabilidad de al menos un homicidio (menor es mejor). Cobertura del intervalo del 90 %: porcentaje de celdas cuyo observado cae dentro.</caption>
          <thead><tr><th>Año</th><th class="num">Brier del modelo final</th><th class="num">Brier del modelo base</th><th class="num">Cobertura 90 % (todas las celdas)</th><th class="num">Cobertura 90 % (celdas con algún homicidio)</th></tr></thead>
          <tbody>
            @for (v of validacion(); track v.anio) {
              <tr><td>{{ v.anio }}</td><td class="num">{{ b4(v.brier_final) }}</td><td class="num">{{ b4(v.brier_base) }}</td>
                <td class="num">{{ pc(v.cobertura90_grupos_todas) }}</td><td class="num">{{ pc(v.cobertura90_grupos_con_evento) }}</td></tr>
            }
          </tbody>
        </table></div>
      }
      <h3>Cómo leerlo</h3>
      <ul>
        <li><strong>Ranking.</strong> Concentrar recursos en el 10 % de subcircuitos de mayor pronóstico cubre alrededor de {{ capturaRango() }} de los homicidios. El promedio simple de los
        últimos 12 meses captura casi lo mismo: la ventaja del modelo es de {{ ventajaRango() }} puntos porcentuales. Para decidir dónde mirar, una regla simple casi basta.</li>
        <li><strong>Sesgo.</strong> En los años con cambio de régimen el pronóstico sigue la tendencia previa y espera más homicidios de los ocurridos{{ sesgados() }}.</li>
        <li><strong>Probabilidades.</strong> El Brier del modelo final es menor que el del modelo base en {{ mejoraBrier() }}. La mejora es pequeña, pero se repite.</li>
        <li><strong>Intervalos.</strong> Sobre todas las celdas el intervalo del 90 % cubre entre {{ cobTodas() }} de los casos, cerca de lo nominal. Pero casi todas las celdas no tienen homicidios en un mes:
        en las que sí tuvieron al menos uno, la cobertura baja a {{ cobEvento() }}. El intervalo es correcto en promedio, pero se queda corto justo donde ocurre un hecho que el modelo no esperaba.</li>
        <li><strong>Dónde aporta.</strong> Lo más útil del modelo son las probabilidades y la incertidumbre por grupos de riesgo. Para el ranking, el promedio simple casi basta.</li>
      </ul>
    </section>
    <section id="limites">
      <h2>Límites</h2>
      <ul>
        <li>La evidencia causal es exploratoria: el análisis más informativo (la triple diferencia) nació de datos ya vistos y solo la prueba con el Decreto 519 la vuelve confirmatoria.</li>
        <li>No se descarta que parte de la caída nocturna sea un cambio en cómo se registra la hora. Además, los placebos de fecha y de tarde no son limpios.</li>
        <li>Se mide el paquete de medidas del estado de excepción en el territorio, no el toque aislado.</li>
        <li>Los efectos son de corto plazo, de dos semanas en la mayoría de los episodios, y no se mide el rebote al terminar el toque.</li>
        <li>El pronóstico sobreestima en los cambios de régimen y no mejora de forma apreciable el ranking frente al promedio de 12 meses.</li>
        <li>Se analizan seis años en un solo país, con un cambio de régimen dentro del periodo.</li>
        <li>Los homicidios totales no son crimen organizado: el estudio no identifica el efecto sobre las organizaciones criminales.</li>
      </ul>
    </section>

    <section id="confirmacion" style="margin-bottom:32px">
      <h2>Confirmación pendiente</h2>
      <p>El Decreto 519 estableció un toque de queda del 1 al 10 de noviembre de 2026. Cuando el Ministerio del Interior publique los homicidios
      de noviembre se aplicará, sin cambios, la regla de decisión fijada de antemano. Si el efecto nocturno se repite, el resultado pasa de sugerente
      a confirmado. Si no se repite, se reporta así.</p>
      <p><a routerLink="/modelos/semaforo">Ir al mapa y semáforo →</a></p>
    </section>
  </article>
  `,
  styles: [`
    .doc { max-width: 920px; margin: 0 auto; } .doc section { margin-top: 30px; } .doc p, .doc li { line-height: 1.6; }
    .kicker { text-transform: uppercase; letter-spacing: .08em; font-size: 12px; margin: 0 0 4px; } .lead { font-size: 17px; color: var(--text-secondary); }
    .indice { display: flex; flex-wrap: wrap; gap: 6px; margin: 14px 0 0; } .pregunta { border-left: 3px solid var(--accent); padding: 2px 0 2px 12px; }
    .scroll { overflow: auto; } h3 { margin: 18px 0 6px; font-size: 15px; } td, th { font-size: 13px; } .grid-kpi { margin: 12px 0; }
  `]
})
export class Estudio {
  private api = inject(Api);
  secciones = SECCIONES;
  resumen = signal<Resumen | null>(null); validacion = signal<ValidacionFinal[]>([]); res = signal<Resultado[]>([]); criterios = signal<Criterio[]>([]);
  f0 = (x: number) => nf0.format(x);
  f1 = (x: number) => x.toLocaleString('es-EC', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  b4 = (x: number) => x.toLocaleString('es-EC', { minimumFractionDigits: 4, maximumFractionDigits: 4 });
  mes = (s: string) => new Date(s + 'T00:00:00').toLocaleDateString('es-EC', { month: 'long', year: 'numeric' });
  pc = (x: number | null) => (x == null ? '—' : this.f1(x * 100) + ' %');
  sg = (x: number | null) => (x == null ? '—' : (x > 0 ? '+' : '') + this.f1(x) + ' %');
  private rango = (xs: number[], fmt: (x: number) => string, sep = ' a ') => (xs.length ? fmt(Math.min(...xs)) + sep + fmt(Math.max(...xs)) : '—');

  titulares = computed(() => PICKS.slice(0, 3).flatMap(p => {
    const r = this.res().find(x => x.grupo === p.grupo && x.analisis === p.analisis && x.subanalisis === p.sub);
    return r && r.estimador != null && r.ic95_lo != null && r.ic95_hi != null
      ? [{ etiqueta: p.etiqueta, est: pct(r, r.estimador), lo: pct(r, r.ic95_lo), hi: pct(r, r.ic95_hi), estatus: r.estatus }] : [];
  }));
  fallan = computed(() => this.criterios().filter(k => k.cumple === false).map(k => k.analisis));
  capturaRango = computed(() => this.rango(this.validacion().map(v => v.captura_top10_final * 100), x => nf0.format(x) + ' %'));
  ventajaRango = computed(() => this.rango(this.validacion().map(v => (v.captura_top10_final - v.captura_top10_media12m) * 100), x => this.f1(x)));
  sesgados = computed(() => {
    const s = this.validacion().filter(v => (v.sesgo_final_pct ?? 0) > 10);
    return s.length ? ' (' + s.map(v => v.anio + ': ' + this.sg(v.sesgo_final_pct)).join('; ') + ')' : '';
  });
  mejoraBrier = computed(() => {
    const v = this.validacion(); if (!v.length) return '—';
    const n = v.filter(x => x.brier_final < x.brier_base).length;
    return n + ' de ' + v.length + ' años, por ' + this.rango(v.map(x => (x.brier_base - x.brier_final) * 1000), x => this.f1(x)) + ' milésimas';
  });
  cobTodas = computed(() => this.rango(this.validacion().map(v => (v.cobertura90_grupos_todas ?? 0) * 100), x => this.f1(x) + ' %', ' y '));
  cobEvento = computed(() => this.rango(this.validacion().map(v => (v.cobertura90_grupos_con_evento ?? 0) * 100), x => this.f1(x) + ' %', ' a '));

  constructor() {
    this.api.resumen().subscribe(x => this.resumen.set(x));
    this.api.validacionFinal().subscribe(x => this.validacion.set(x));
    this.api.resultados().subscribe(x => this.res.set(x));
    this.api.criterios().subscribe(x => this.criterios.set(x));
  }
  ir(id: string) { document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
}