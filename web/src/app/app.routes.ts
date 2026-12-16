import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '', title: 'Inicio', loadComponent: () => import('./pages/portada').then(m => m.Portada) },
  { path: 'exploracion', title: 'Exploración', loadComponent: () => import('./pages/exploracion').then(m => m.Exploracion) },
  { path: 'puntos', title: 'Mapa de puntos', loadComponent: () => import('./pages/puntos').then(m => m.Puntos) },
  { path: 'agrupamiento', title: 'Agrupamiento', loadComponent: () => import('./pages/agrupamiento').then(m => m.Agrupamiento) },
  { path: 'tipologias', title: 'Tipologías de cantón', loadComponent: () => import('./pages/tipologias').then(m => m.Tipologias) },
  { path: 'modelos', title: 'Modelos del estudio', loadComponent: () => import('./pages/modelos').then(m => m.Modelos), children: [
    { path: '', title: 'El estudio', loadComponent: () => import('./pages/estudio').then(m => m.Estudio) },
    { path: 'semaforo', title: 'Mapa y semáforo', loadComponent: () => import('./pages/observatorio').then(m => m.Observatorio) },
    { path: 'alerta', title: 'Alerta trimestral', loadComponent: () => import('./pages/alerta').then(m => m.Alerta) },
    { path: 'alerta-subcircuito', title: 'Alerta por subcircuito', loadComponent: () => import('./pages/clasificacion').then(m => m.Clasificacion) },
    { path: 'causal', title: 'Resultados causales', loadComponent: () => import('./pages/causal').then(m => m.CausalPage) }
  ] },
  { path: 'estudio', redirectTo: 'modelos', pathMatch: 'full' },
  { path: 'observatorio', redirectTo: 'modelos/semaforo', pathMatch: 'full' },
  { path: 'clasificacion', redirectTo: 'modelos/alerta', pathMatch: 'full' },
  { path: 'causal', redirectTo: 'modelos/causal', pathMatch: 'full' },
  { path: 'canton/:id', title: 'Ficha de cantón', loadComponent: () => import('./pages/canton').then(m => m.CantonPage) },
  { path: 'datos', title: 'Datos y API', loadComponent: () => import('./pages/datos').then(m => m.Datos) },
  { path: '**', redirectTo: '' }
];