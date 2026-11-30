import { Routes } from '@angular/router';
import { authGuard } from './core/auth.guard';
import { unsavedGuard } from './core/unsaved.guard';

export const routes: Routes = [
  {
    path: 'login',
    loadComponent: () => import('./features/login/login.page').then((m) => m.LoginPage),
  },
  {
    path: 'register',
    loadComponent: () => import('./features/register/register.page').then((m) => m.RegisterPage),
  },
  {
    path: '',
    canActivate: [authGuard],
    loadComponent: () => import('./layout/shell').then((m) => m.Shell),
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'dashboard' },
      {
        path: 'dashboard',
        loadComponent: () => import('./features/dashboard/dashboard.page').then((m) => m.DashboardPage),
      },
      {
        path: 'compras',
        loadComponent: () => import('./features/purchases/purchases.page').then((m) => m.PurchasesPage),
      },
      {
        path: 'pagos',
        loadComponent: () => import('./features/payments/payments.page').then((m) => m.PaymentsPage),
      },
      {
        path: 'ingresos',
        loadComponent: () => import('./features/income/income.page').then((m) => m.IncomePage),
      },
      {
        path: 'gastos-fijos',
        loadComponent: () => import('./features/fixed/fixed.page').then((m) => m.FixedPage),
      },
      {
        path: 'tarjetas',
        loadComponent: () => import('./features/cards/cards.page').then((m) => m.CardsPage),
      },
      {
        path: 'ingresos',
        canDeactivate: [unsavedGuard],
        loadComponent: () => import('./features/income/income.page').then((m) => m.IncomePage),
      },
      {
        path: 'cuenta',
        loadComponent: () => import('./features/account/account.page').then((m) => m.AccountPage),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];