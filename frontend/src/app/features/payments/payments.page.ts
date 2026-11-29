import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api } from '../../core/api';
import { Card, InstallmentRow, Payment } from '../../core/models';
import { dayLabel, errorMessage, money2, toNum, todayIso, monthLabel } from '../../core/util';
import { MoneyPipe } from '../../shared/money.pipe';
import { ActivatedRoute } from '@angular/router';

interface Group {
  key: string;
  billing_month: string;
  card_id: number;
  card_name: string;
  rows: InstallmentRow[];
  total: number;
}

@Component({
  selector: 'app-payments-page',
  
  imports: [FormsModule, MoneyPipe],
  templateUrl: './payments.page.html'
})


export class PaymentsPage {
  private readonly api = inject(Api);
  private readonly route = inject(ActivatedRoute);
  readonly filterMonth = signal<string | null>(null);  
  readonly dayLabel = dayLabel;
  readonly toNum = toNum;
  readonly monthLabel = monthLabel;

  cuotaLabel(r: InstallmentRow): string {
    return r.installment_count > 1 ? `Cuota ${r.number} de ${r.installment_count}` : 'Pago único';
  }  

  readonly cards = signal<Card[]>([]);
  readonly rows = signal<InstallmentRow[]>([]);
  readonly payments = signal<Payment[]>([]);
  readonly selected = signal<ReadonlySet<number>>(new Set());
  readonly filterCard = signal<number | null>(null);
  readonly partialRows = signal<InstallmentRow[] | null>(null);
  readonly busy = signal(false);
  readonly message = signal<string | null>(null);
  readonly error = signal<string | null>(null);

  alloc: Record<number, number> = {};
  payAmount: number | null = null;
  payDate = todayIso();
  payNote = '';
  useExcess = false;

  readonly visibleRows = computed(() => {
    const card = this.filterCard();
    const month = this.filterMonth();
    return this.rows().filter(
      (r) => (card === null || r.card_id === card) && (month === null || r.billing_month === month),
    );
  });

  readonly months = computed(() =>
    [...new Set(this.rows().map((r) => r.billing_month))]
      .sort()
      .map((value) => ({ value, label: monthLabel(value) })),
  );

  readonly groups = computed(() => {
    const map = new Map<string, Group>();
    for (const r of this.visibleRows()) {
      const key = `${r.billing_month}|${r.card_id}`;
      let g = map.get(key);
      if (!g) {
        g = { key, billing_month: r.billing_month, card_id: r.card_id, card_name: r.card_name, rows: [], total: 0 };
        map.set(key, g);
      }
      g.rows.push(r);
      g.total += toNum(r.pending_amount);
    }
    return [...map.values()].sort(
      (a, b) => a.billing_month.localeCompare(b.billing_month) || a.card_name.localeCompare(b.card_name),
    );
  });

  readonly selectedRows = computed(() => this.rows().filter((r) => this.selected().has(r.id)));
  readonly selectedTotal = computed(() =>
    this.selectedRows().reduce((sum, r) => sum + toNum(r.pending_amount), 0),
  );
  readonly totalPending = computed(() =>
    this.visibleRows().reduce((sum, r) => sum + toNum(r.pending_amount), 0),
  );
  readonly totalExcess = computed(() => this.payments().reduce((sum, p) => sum + toNum(p.excess), 0));

  constructor() {
    const params = this.route.snapshot.queryParamMap;
    if (params.has('card')) this.filterCard.set(Number(params.get('card')));
    if (params.has('month')) this.filterMonth.set(params.get('month'));
    void this.load();
  }

  setCard(value: number | null): void {
    this.filterCard.set(value);
    this.selected.set(new Set());
  }

  setMonth(value: string | null): void {
    this.filterMonth.set(value);
    this.selected.set(new Set());
  }

  async load(): Promise<void> {
    try {
      const [cards, rows, payments] = await Promise.all([
        this.api.listCards(),
        this.api.listInstallments({ status: 'open' }),
        this.api.listPayments(),
      ]);
      this.cards.set(cards);
      this.rows.set(rows);
      this.payments.set(payments);
      this.selected.set(new Set());
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  private async run(action: () => Promise<unknown>, ok: string): Promise<void> {
    this.busy.set(true);
    this.error.set(null);
    this.message.set(null);
    try {
      await action();
      this.message.set(ok);
      await this.load();
    } catch (e) {
      this.error.set(errorMessage(e));
    } finally {
      this.busy.set(false);
    }
  }

  cardName(id: number): string {
    return this.cards().find((c) => c.id === id)?.name ?? '';
  }

  toggle(id: number): void {
    const next = new Set(this.selected());
    if (next.has(id)) next.delete(id);
    else next.add(id);
    this.selected.set(next);
  }

  isGroupSelected(g: Group): boolean {
    return g.rows.every((r) => this.selected().has(r.id));
  }

  toggleGroup(g: Group): void {
    const next = new Set(this.selected());
    const all = this.isGroupSelected(g);
    g.rows.forEach((r) => (all ? next.delete(r.id) : next.add(r.id)));
    this.selected.set(next);
  }

  payMonth(g: Group): void {
    if (!confirm(`¿Pagar ${g.total.toFixed(2)} de ${g.card_name} (${dayLabel(g.billing_month)})?`)) return;
    void this.run(
      () => this.api.payMonth({ card_id: g.card_id, billing_month: g.billing_month, paid_on: todayIso() }),
      'Pago del mes registrado',
    );
  }

  paySelected(): void {
    void this.run(
      () => this.api.payInstallments({ installment_ids: [...this.selected()], paid_on: todayIso() }),
      'Pago registrado',
    );
  }

  openPartial(): void {
    const rows = this.selectedRows();
    this.alloc = Object.fromEntries(rows.map((r) => [r.id, toNum(r.pending_amount)]));
    this.payAmount = Math.max(0, rows.reduce((sum, r) => sum + toNum(r.pending_amount), 0));
    this.payDate = todayIso();
    this.payNote = '';
    this.useExcess = false;
    this.partialRows.set(rows);
  }

  allocTotal(): number {
    return (this.partialRows() ?? []).reduce((sum, r) => sum + (Number(this.alloc[r.id]) || 0), 0);
  }

  difference(): number {
    return Math.round(((this.payAmount ?? 0) - this.allocTotal()) * 100) / 100;
  }

  submitPartial(): void {
    const rows = this.partialRows();
    if (!rows?.length || !this.payAmount || this.payAmount <= 0) {
      this.error.set('Indica el monto que pagas');
      return;
    }
    const body = {
      card_id: rows[0].card_id,
      amount: money2(this.payAmount),
      paid_on: this.payDate,
      note: this.payNote.trim() || null,
      use_excess: this.useExcess,
      allocations: rows
        .filter((r) => Number(this.alloc[r.id]))
        .map((r) => ({ installment_id: r.id, amount: money2(Number(this.alloc[r.id])) })),
    };
    void this.run(async () => {
      await this.api.createPayment(body);
      this.partialRows.set(null);
    }, 'Pago registrado');
  }

  deletePayment(p: Payment): void {
    if (!confirm('¿Deshacer este pago? Sus cuotas volverán a quedar pendientes.')) return;
    void this.run(() => this.api.deletePayment(p.id), 'Pago deshecho');
  }
}