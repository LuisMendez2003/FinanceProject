import { Component, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { CardSummary, PendingMonth, PendingReport } from '../../core/models';
import { ReportsApi } from '../../core/reports.api';
import { monthLabel } from '../../core/util';
import { MoneyPipe } from '../../shared/money.pipe';
import { Router } from '@angular/router';

@Component({
  selector: 'app-dashboard-page',
  imports: [MoneyPipe],
  templateUrl: './dashboard.page.html',
  styleUrl: './dashboard.page.scss',
})
export class DashboardPage {
  private readonly api = inject(ReportsApi);
  private readonly router = inject(Router);
  readonly monthLabel = monthLabel;

  readonly cards = signal<CardSummary[]>([]);
  readonly pending = signal<PendingReport | null>(null);
  readonly selectedCard = signal<number | null>(null);
  readonly loading = signal(true);
  readonly error = signal<string | null>(null);

  // Las tarjetas cerradas solo aparecen si todavía tienen saldo.
  readonly visibleCards = computed(() =>
    this.cards().filter((c) => c.status === 'active' || Number(c.used) !== 0),
  );

  readonly selectedCardName = computed(
    () => this.cards().find((c) => c.id === this.selectedCard())?.name ?? null,
  );

  readonly shownTotal = computed(() => {
    const p = this.pending();
    const id = this.selectedCard();
    if (!p) return '0';
    if (id === null) return p.grand_total;
    return p.card_totals.find((c) => c.card_id === id)?.amount ?? '0';
  });

  readonly shownMonths = computed((): PendingMonth[] => {
    const p = this.pending();
    const id = this.selectedCard();
    if (!p) return [];
    if (id === null) return p.months;
    return p.months
      .map((m) => {
        const cells = m.cards.filter((c) => c.card_id === id);
        const total = cells.reduce((sum, c) => sum + Number(c.amount), 0).toFixed(2);
        return { ...m, cards: cells, total };
      })
      .filter((m) => m.cards.length > 0);
  });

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

  selectCard(id: number): void {
    this.selectedCard.set(this.selectedCard() === id ? null : id);
  }

  barWidth(card: CardSummary): number {
    return Math.min(100, Number(card.usage_pct ?? 0));
  }

  goPay(month: string, card: number | null = null): void {
    void this.router.navigate(['/pagos'], {
      queryParams: { month, ...(card !== null ? { card } : {}) },
    });
  }  
}