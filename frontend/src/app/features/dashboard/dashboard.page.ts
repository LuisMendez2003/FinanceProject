import { Component, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { CardSummary, PendingReport } from '../../core/models';
import { ReportsApi } from '../../core/reports.api';
import { MoneyPipe } from '../../shared/money.pipe';

@Component({
  selector: 'app-dashboard-page',
  imports: [MoneyPipe],
  templateUrl: './dashboard.page.html',
  styleUrl: './dashboard.page.scss',
})
export class DashboardPage {
  private readonly api = inject(ReportsApi);

  readonly cards = signal<CardSummary[]>([]);
  readonly pending = signal<PendingReport | null>(null);
  readonly loading = signal(true);
  readonly error = signal<string | null>(null);

  // Las tarjetas cerradas solo aparecen si todavía tienen saldo.
  readonly visibleCards = computed(() =>
    this.cards().filter((c) => c.status === 'active' || Number(c.used) !== 0),
  );

  constructor() {
    this.load();
  }

  private async load(): Promise<void> {
    try {
      const [cards, pending] = await Promise.all([
        firstValueFrom(this.api.cards()),
        firstValueFrom(this.api.pending()),
      ]);
      this.cards.set(cards);
      this.pending.set(pending);
    } catch {
      this.error.set('No se pudieron cargar los datos');
    } finally {
      this.loading.set(false);
    }
  }

  barWidth(card: CardSummary): number {
    return Math.min(100, Number(card.usage_pct ?? 0));
  }

  dayLabel(iso: string): string {
    const [year, month, day] = iso.split('-').map(Number);
    return new Date(year, month - 1, day).toLocaleDateString('es-PE', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  }
}