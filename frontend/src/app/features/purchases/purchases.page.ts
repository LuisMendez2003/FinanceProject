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
  template: `
    <div class="page-head">
      <h1>Compras</h1>
      <div class="actions">
        <button class="btn" (click)="setMode('single')">Nueva compra</button>
        <button class="btn tonal" (click)="setMode('bulk')">Varias a la vez</button>
      </div>
    </div>

    @if (message()) { <p class="ok">{{ message() }}</p> }
    @if (error()) { <p class="error">{{ error() }}</p> }

    <datalist id="categories">
      @for (c of categories(); track c) { <option [value]="c"></option> }
    </datalist>

    @if (mode() === 'single') {
      <section class="panel form-grid">
        <label class="field">Tarjeta
          <select [(ngModel)]="single.card_id">
            @for (c of activeCards(); track c.id) { <option [ngValue]="c.id">{{ c.name }}</option> }
          </select>
        </label>
        <label class="field">Fecha
          <input type="date" [(ngModel)]="single.purchase_date" />
        </label>
        <label class="field">Categoría
          <input list="categories" [(ngModel)]="single.category" placeholder="Comida, Uber…" />
        </label>
        <label class="field full">Descripción
          <input [(ngModel)]="single.description" />
        </label>
        <label class="field">Monto (S/)
          <input type="number" inputmode="decimal" step="0.01" [(ngModel)]="single.amount" />
        </label>
        <label class="field">Cuotas
          <input type="number" inputmode="numeric" min="1" [(ngModel)]="single.installment_count"
                 [disabled]="single.cashback" />
        </label>
        <label class="field">TEA % (vacío = la de la tarjeta)
          <input type="number" inputmode="decimal" step="0.01" [(ngModel)]="single.tea_pct"
                 [disabled]="single.cashback" />
        </label>
        <label class="check full">
          <input type="checkbox" [(ngModel)]="single.cashback" /> Es un cashback / abono (resta de lo que debes)
        </label>
        <button class="btn full" (click)="saveSingle()">Registrar</button>
      </section>
    }

    @if (mode() === 'bulk') {
      <section class="panel">
        <div class="bulk-head">
          <span>Tarjeta</span><span>Fecha</span><span>Categoría</span><span>Descripción</span>
          <span>Monto</span><span>Cuotas</span><span>TEA %</span><span></span>
        </div>
        @for (r of rows; track $index; let i = $index) {
          <div class="bulk-row">
            <select [(ngModel)]="r.card_id" aria-label="Tarjeta">
              @for (c of activeCards(); track c.id) { <option [ngValue]="c.id">{{ c.name }}</option> }
            </select>
            <input type="date" [(ngModel)]="r.purchase_date" aria-label="Fecha" />
            <input list="categories" [(ngModel)]="r.category" placeholder="Categoría" />
            <input class="wide" [(ngModel)]="r.description" placeholder="Descripción" />
            <input type="number" inputmode="decimal" step="0.01" [(ngModel)]="r.amount" placeholder="Monto" />
            <input type="number" inputmode="numeric" min="1" [(ngModel)]="r.installment_count" placeholder="Cuotas" />
            <input type="number" inputmode="decimal" step="0.01" [(ngModel)]="r.tea_pct" placeholder="TEA %" />
            <div class="actions">
              <button class="btn ghost small" (click)="duplicateRow(i)">Duplicar</button>
              <button class="btn ghost small danger" (click)="removeRow(i)">Quitar</button>
            </div>
          </div>
        }
        <div class="actions" style="margin-top: 12px">
          <button class="btn tonal" (click)="addRow()">Agregar fila</button>
          <button class="btn" (click)="saveBulk()">Registrar todas</button>
        </div>
        <p class="muted note">Se guardan todas o ninguna. Si una falla, se indica el número de fila.</p>
      </section>
    }

    <section class="filters">
      <input class="plain search" type="search" placeholder="Buscar por descripción…"
             [ngModel]="f().q" (ngModelChange)="patch({ q: $event }, 300)" />
      <select class="plain" [ngModel]="f().card" (ngModelChange)="patch({ card: $event })">
        <option [ngValue]="null">Todas las tarjetas</option>
        @for (c of cards(); track c.id) { <option [ngValue]="c.id">{{ c.name }}</option> }
      </select>
      <select class="plain" [ngModel]="f().category" (ngModelChange)="patch({ category: $event })">
        <option [ngValue]="null">Todas las categorías</option>
        @for (c of categories(); track c) { <option [ngValue]="c">{{ c }}</option> }
      </select>
      <input class="plain" type="month" [ngModel]="f().month" (ngModelChange)="patch({ month: $event })" />
      <select class="plain" [ngModel]="f().sort" (ngModelChange)="patch({ sort: $event })">
        <option value="date_desc">Más recientes</option>
        <option value="date_asc">Más antiguas</option>
        <option value="amount_desc">Mayor monto</option>
        <option value="amount_asc">Menor monto</option>
      </select>
      <label class="check">
        <input type="checkbox" [ngModel]="f().deleted" (ngModelChange)="patch({ deleted: $event })" /> Ver anuladas
      </label>
      @if (hasFilters()) {
        <button class="btn ghost small" (click)="clearFilters()">Limpiar filtros</button>
      }
    </section>

        @if (hasMore()) {
      <div class="actions" style="justify-content: center; margin-top: 16px">
        <button class="btn tonal" (click)="loadMore()">Cargar más</button>
      </div>
    }

    <section class="list">
      @for (p of purchases(); track p.id) {
        <article class="item" [class.dim]="p.deleted_at">
          <div class="item-main" (click)="toggle(p.id)">
            <div class="title">
              {{ p.description }}
              @if (p.installment_count > 1) { <span class="chip">{{ p.installment_count }} cuotas</span> }
              @if (p.entry_type === 'cashback') { <span class="chip">Cashback</span> }
              @if (p.deleted_at) { <span class="chip">Anulada</span> }
            </div>
            <div class="muted">{{ dayLabel(p.purchase_date) }} · {{ p.category }} · {{ cardName(p.card_id) }}</div>
          </div>
          <div class="item-side">
            <strong>{{ p.amount | money }}</strong>
            <div>
              @if (p.deleted_at) {
                <button class="btn ghost small" (click)="restore(p)">Restaurar</button>
              } @else {
                <button class="btn ghost small danger" (click)="annul(p)">Anular</button>
              }
            </div>
          </div>

          @if (expanded() === p.id) {
            <div class="sub">
              @for (i of p.installments; track i.id) {
                <div class="sub-row">
                  <span>
                    Cuota {{ i.number }} · vence {{ dayLabel(i.due_date) }}
                    @if (i.adjusted_manually) { <span class="chip">Ajustada</span> }
                  </span>
                  @if (editInst() === i.id) {
                    <span class="actions">
                      <input class="num" type="number" step="0.01" [(ngModel)]="editPrincipal" placeholder="Capital" />
                      <input class="num" type="number" step="0.01" [(ngModel)]="editInterest" placeholder="Interés" />
                      <button class="btn small" (click)="saveInst()">Guardar</button>
                      <button class="btn small tonal" (click)="editInst.set(null)">Cancelar</button>
                    </span>
                  } @else {
                    <span class="actions">
                      <strong>{{ i.total | money }}</strong>
                      @if (!p.deleted_at) {
                        <button class="btn ghost small" (click)="startEdit(i)">Ajustar</button>
                      }
                    </span>
                  }
                </div>
              }
            </div>
          }
        </article>
      }
    </section>
  `,
})
export class PurchasesPage {
  private readonly api = inject(Api);
  readonly dayLabel = dayLabel;

  readonly cards = signal<Card[]>([]);
  readonly purchases = signal<Purchase[]>([]);
  readonly mode = signal<'none' | 'single' | 'bulk'>('none');
  readonly f = signal<Filters>({ ...DEFAULT_FILTERS });
  readonly categories = signal<string[]>([]);
  readonly hasMore = signal(false);
  readonly hasFilters = computed(() => JSON.stringify(this.f()) !== JSON.stringify(DEFAULT_FILTERS));
  private timer: ReturnType<typeof setTimeout> | undefined;
  readonly expanded = signal<number | null>(null);
  readonly editInst = signal<number | null>(null);
  readonly message = signal<string | null>(null);
  readonly error = signal<string | null>(null);

  readonly activeCards = computed(() => this.cards().filter((c) => c.status === 'active'));
  
  single: Draft = this.blank();
  rows: Draft[] = [this.blank()];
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