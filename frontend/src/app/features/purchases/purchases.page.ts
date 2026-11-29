import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api } from '../../core/api';
import { Card, InstallmentOut, Purchase } from '../../core/models';
import { dayLabel, errorMessage, money2, todayIso } from '../../core/util';
import { MoneyPipe } from '../../shared/money.pipe';

interface Filters {
  card: number | null;
  category: string | null;
  q: string;
  month: string;
  sort: 'date_desc' | 'date_asc' | 'amount_desc' | 'amount_asc';
  deleted: boolean;
}

const DEFAULT_FILTERS: Filters = {
  card: null,
  category: null,
  q: '',
  month: '',
  sort: 'date_desc',
  deleted: false,
};

const PAGE = 50;


interface Draft {
  card_id: number | null;
  purchase_date: string;
  category: string;
  description: string;
  amount: number | null;
  installment_count: number;
  tea_pct: number | null;
  cashback: boolean;
}

@Component({
  selector: 'app-purchases-page',
  imports: [FormsModule, MoneyPipe],
  templateUrl: './purchases.page.html'
})

export class PurchasesPage {
  private readonly api = inject(Api);
  readonly dayLabel = dayLabel;

  readonly cards = signal<Card[]>([]);
  readonly purchases = signal<Purchase[]>([]);
  readonly mode = signal<'none' | 'single' | 'bulk' | 'edit'>('none');
  readonly f = signal<Filters>({ ...DEFAULT_FILTERS });
  readonly categories = signal<string[]>([]);
  readonly hasMore = signal(false);
  readonly hasFilters = computed(() => JSON.stringify(this.f()) !== JSON.stringify(DEFAULT_FILTERS));
  private timer: ReturnType<typeof setTimeout> | undefined;
  readonly expanded = signal<number | null>(null);
  readonly editInst = signal<number | null>(null);
  readonly editing = signal<Purchase | null>(null);
  readonly message = signal<string | null>(null);
  readonly error = signal<string | null>(null);

  readonly activeCards = computed(() => this.cards().filter((c) => c.status === 'active'));
  
  single: Draft = this.blank();
  rows: Draft[] = [this.blank()];
  editDraft: Draft = this.blank();
  editPrincipal: number | null = null;
  editInterest: number | null = null;

  constructor() {
    void this.init();
  }

  private blank(): Draft {
    return {
      card_id: this.activeCards()[0]?.id ?? null,
      purchase_date: todayIso(),
      category: '',
      description: '',
      amount: null,
      installment_count: 1,
      tea_pct: null,
      cashback: false,
    };
  }

  setMode(mode: 'single' | 'bulk'): void {
    this.mode.set(this.mode() === mode ? 'none' : mode);
    this.message.set(null);
    this.error.set(null);
  }

 
  private async init(): Promise<void> {
    try {
      this.cards.set(await this.api.listCards());
      const first = this.activeCards()[0]?.id ?? null;
      this.single.card_id ??= first;
      this.rows.forEach((r) => (r.card_id ??= first));
      await this.refresh();
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  async refresh(): Promise<void> {
    await Promise.all([this.reload(), this.loadCategories()]);
  }

  private async loadCategories(): Promise<void> {
    try {
      this.categories.set(await this.api.listCategories());
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  private query(offset: number): Record<string, string | number | boolean | null> {
    const f = this.f();
    let dateFrom: string | null = null;
    let dateTo: string | null = null;
    if (f.month) {
      const [y, m] = f.month.split('-').map(Number);
      const lastDay = new Date(y, m, 0).getDate();
      dateFrom = `${f.month}-01`;
      dateTo = `${f.month}-${String(lastDay).padStart(2, '0')}`;
    }
    return {
      card_id: f.card,
      category: f.category,
      q: f.q.trim() || null,
      date_from: dateFrom,
      date_to: dateTo,
      sort: f.sort,
      include_deleted: f.deleted,
      limit: PAGE,
      offset,
    };
  }

  async reload(): Promise<void> {
    try {
      const rows = await this.api.listPurchases(this.query(0));
      this.purchases.set(rows);
      this.hasMore.set(rows.length === PAGE);
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  async loadMore(): Promise<void> {
    try {
      const rows = await this.api.listPurchases(this.query(this.purchases().length));
      this.purchases.update((list) => [...list, ...rows]);
      this.hasMore.set(rows.length === PAGE);
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  patch(partial: Partial<Filters>, delay = 0): void {
    this.f.update((v) => ({ ...v, ...partial }));
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.reload(), delay);
  }

  clearFilters(): void {
    this.f.set({ ...DEFAULT_FILTERS });
    void this.reload();
  }  

  cardName(id: number): string {
    return this.cards().find((c) => c.id === id)?.name ?? '';
  }

  toggle(id: number): void {
    this.expanded.set(this.expanded() === id ? null : id);
    this.editInst.set(null);
  }

  private valid(d: Draft): boolean {
    return !!(d.card_id && d.purchase_date && d.category.trim() && d.description.trim() && d.amount);
  }

  private payload(d: Draft): object {
    const amount = Math.abs(d.amount ?? 0) * (d.cashback ? -1 : 1);
    return {
      card_id: d.card_id,
      purchase_date: d.purchase_date,
      category: d.category.trim(),
      description: d.description.trim(),
      amount: money2(amount),
      installment_count: d.cashback ? 1 : d.installment_count || 1,
      entry_type: d.cashback ? 'cashback' : 'purchase',
      ...(!d.cashback && d.tea_pct !== null ? { tea: (d.tea_pct / 100).toFixed(4) } : {}),
    };
  }

  async saveSingle(): Promise<void> {
    this.message.set(null);
    if (!this.valid(this.single)) {
      this.error.set('Completa tarjeta, fecha, categoría, descripción y monto');
      return;
    }
    try {
      await this.api.createPurchase(this.payload(this.single));
      this.single = { ...this.single, description: '', amount: null };
      this.error.set(null);
      this.message.set('Compra registrada');
      await this.refresh();
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  addRow(): void {
    const last = this.rows[this.rows.length - 1];
    this.rows.push({ ...last, description: '', amount: null });
  }

  duplicateRow(i: number): void {
    this.rows.splice(i + 1, 0, { ...this.rows[i] });
  }

  removeRow(i: number): void {
    this.rows.splice(i, 1);
    if (!this.rows.length) this.rows.push(this.blank());
  }

  async saveBulk(): Promise<void> {
    this.message.set(null);
    const used = this.rows.filter((r) => r.description.trim() || r.amount);
    if (!used.length) {
      this.error.set('No hay filas para registrar');
      return;
    }
    const bad = used.findIndex((r) => !this.valid(r));
    if (bad >= 0) {
      this.error.set(`La fila ${bad + 1} está incompleta`);
      return;
    }
    try {
      await this.api.createPurchases(used.map((r) => this.payload(r)));
      this.rows = [this.blank()];
      this.error.set(null);
      this.message.set(`${used.length} compras registradas`);
      await this.refresh();
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }


  startEditPurchase(p: Purchase): void {
    this.editDraft = {
      card_id: p.card_id,
      purchase_date: p.purchase_date,
      category: p.category,
      description: p.description,
      amount: Math.abs(Number(p.amount)),
      installment_count: p.installment_count,
      tea_pct: Number(p.tea) > 0 ? Math.round(Number(p.tea) * 10000) / 100 : null,
      cashback: p.entry_type === 'cashback',
    };
    this.editing.set(p);
    this.mode.set('edit');
    this.message.set(null);
    this.error.set(null);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  cancelEdit(): void {
    this.editing.set(null);
    this.mode.set('none');
  }

  async saveEdit(): Promise<void> {
    const p = this.editing();
    if (!p) return;
    const d = this.editDraft;
    if (!d.card_id || !d.purchase_date || !d.category.trim() || !d.description.trim() || !d.amount) {
      this.error.set('Completa tarjeta, fecha, categoría, descripción y monto');
      return;
    }

    // Solo se envía lo que cambió, para no recalcular las cuotas sin necesidad.
    const body: Record<string, unknown> = {};
    if (d.card_id !== p.card_id) body['card_id'] = d.card_id;
    if (d.purchase_date !== p.purchase_date) body['purchase_date'] = d.purchase_date;
    if (d.category.trim() !== p.category) body['category'] = d.category.trim();
    if (d.description.trim() !== p.description) body['description'] = d.description.trim();
    const amount = money2(Math.abs(d.amount) * (d.cashback ? -1 : 1));
    if (Number(amount) !== Number(p.amount)) body['amount'] = amount;
    if (!d.cashback && d.installment_count !== p.installment_count) {
      body['installment_count'] = d.installment_count;
    }
    const originalTea = Number(p.tea) > 0 ? Math.round(Number(p.tea) * 10000) / 100 : 0;
    if (!d.cashback && (d.tea_pct ?? 0) !== originalTea) {
      body['tea'] = ((d.tea_pct ?? 0) / 100).toFixed(4);
    }
    if (!Object.keys(body).length) {
      this.message.set('No hay cambios');
      this.cancelEdit();
      return;
    }

    try {
      try {
        await this.api.updatePurchase(p.id, body, false);
      } catch (e) {
        const text = errorMessage(e);
        if (e instanceof HttpErrorResponse && e.status === 409 && text.includes('force=true') &&
            confirm(`${text}\n\n¿Sobrescribir esos ajustes?`)) {
          await this.api.updatePurchase(p.id, body, true);
        } else {
          throw e;
        }
      }
      this.cancelEdit();
      this.error.set(null);
      this.message.set('Compra actualizada');
      await this.refresh();
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }


  async annul(p: Purchase): Promise<void> {
    if (!confirm(`¿Anular "${p.description}"?`)) return;
    try {
      await this.api.annulPurchase(p.id, false);
    } catch (e) {
      if (e instanceof HttpErrorResponse && e.status === 409 && confirm(`${errorMessage(e)}\n\n¿Anular igual?`)) {
        try {
          await this.api.annulPurchase(p.id, true);
        } catch (e2) {
          this.error.set(errorMessage(e2));
          return;
        }
      } else {
        this.error.set(errorMessage(e));
        return;
      }
    }
    await this.reload();
  }

  async restore(p: Purchase): Promise<void> {
    try {
      await this.api.restorePurchase(p.id);
      await this.reload();
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  startEdit(i: InstallmentOut): void {
    this.editPrincipal = Number(i.principal);
    this.editInterest = Number(i.interest);
    this.editInst.set(i.id);
  }

  async saveInst(): Promise<void> {
    const id = this.editInst();
    if (id === null) return;
    try {
      await this.api.updateInstallment(id, {
        principal: money2(this.editPrincipal ?? 0),
        interest: money2(this.editInterest ?? 0),
      });
      this.editInst.set(null);
      this.error.set(null);
      await this.reload();
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }
}