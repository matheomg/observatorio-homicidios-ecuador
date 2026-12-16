import { Component } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

@Component({
  selector: 'app-modelos',
  imports: [RouterLink, RouterLinkActive, RouterOutlet],
  template: `
  <nav class="tabs" aria-label="Modelos del estudio">
    <a routerLink="/modelos" routerLinkActive="on" [routerLinkActiveOptions]="{exact: true}">El estudio</a>
    <a routerLink="/modelos/semaforo" routerLinkActive="on">Mapa y semáforo</a>
    <a routerLink="/modelos/alerta" routerLinkActive="on">Alerta por cantón</a>
    <a routerLink="/modelos/causal" routerLinkActive="on">Resultados causales</a>
  </nav>
  <router-outlet />
  `,
  styles: [`
    .tabs { display: flex; flex-wrap: wrap; gap: 4px; border-bottom: 1px solid var(--border); margin: 0 0 16px; }
    .tabs a { padding: 8px 14px; font-size: 14px; color: var(--text-secondary); text-decoration: none; border-bottom: 2px solid transparent; margin-bottom: -1px; }
    .tabs a:hover { color: var(--text-primary); }
    .tabs a.on { color: var(--text-primary); font-weight: 600; border-bottom-color: var(--accent); }
  `]
})
export class Modelos {}
