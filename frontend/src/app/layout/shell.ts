import { Component, inject } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { AuthService } from '../core/auth.service';

@Component({
  selector: 'app-shell',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, MatIconModule],
  templateUrl: './shell.html',
  styleUrl: './shell.scss',
})
export class Shell {
  readonly auth = inject(AuthService);
  // Se irán sumando secciones aquí a medida que las construyamos.
  readonly items = [
    { path: '/dashboard', label: 'Resumen', icon: 'dashboard' },
    { path: '/compras', label: 'Compras', icon: 'shopping_cart' },
    { path: '/pagos', label: 'Pagos', icon: 'payments' },
    { path: '/ingresos', label: 'Ingresos', icon: 'trending_up' },
    { path: '/gastos-fijos', label: 'Fijos', icon: 'receipt_long' },
    { path: '/tarjetas', label: 'Tarjetas', icon: 'credit_card' },
  ];
}