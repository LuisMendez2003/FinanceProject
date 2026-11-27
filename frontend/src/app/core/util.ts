import { HttpErrorResponse } from '@angular/common/http';

export function errorMessage(e: unknown): string {
  if (e instanceof HttpErrorResponse) {
    const detail = e.error?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((d: { loc?: unknown[]; msg: string }) => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}`)
        .join(' · ');
    }
    if (e.status === 0) return 'No se pudo conectar con el servidor';
  }
  return 'Ocurrió un error inesperado';
}

// Fecha local (no UTC), para no saltar de día en las noches de Lima.
export function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

export function dayLabel(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d).toLocaleDateString('es-PE', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

export function monthLabel(iso: string): string {
  const [y, m] = iso.split('-').map(Number);
  const name = new Date(y, m - 1, 1).toLocaleDateString('es-PE', { month: 'long' });
  return `${name.charAt(0).toUpperCase()}${name.slice(1)} ${y}`;
}

export const toNum = (value: string | null | undefined): number => Number(value ?? 0);
export const money2 = (n: number): string => n.toFixed(2);