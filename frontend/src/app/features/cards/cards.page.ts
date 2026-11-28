import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api } from '../../core/api';
import { Card } from '../../core/models';
import { errorMessage, money2, todayIso } from '../../core/util';
import { MoneyPipe } from '../../shared/money.pipe';

interface CardForm {
  name: string;
  credit_limit: number | null;
  cutoff_day: number | null;
  payment_day: number | null;
  utilization_basis: 'principal' | 'total';
  tea_pct: number | null;
  status: 'active' | 'closed';
}

const blank = (): CardForm => ({
  name: '',
  credit_limit: null,
  cutoff_day: 25,
  payment_day: null,
  utilization_basis: 'total',
  tea_pct: 0,
  status: 'active',
});

@Component({
  selector: 'app-cards-page',
  imports: [FormsModule, MoneyPipe],
  template: `
    <div class="page-head">
      <h1>Tarjetas</h1>
      <button class="btn" (click)="startNew()">Nueva tarjeta</button>
    </div>

    @if (error()) { <p class="error">{{ error() }}</p> }

    @if (open()) {
      <section class="panel form-grid">
        <label class="field full">Nombre
          <input [(ngModel)]="form.name" placeholder="Visa Light" />
        </label>
        <label class="field">Línea de crédito (S/)
          <input type="number" inputmode="decimal" step="0.01" [(ngModel)]="form.credit_limit" />
        </label>
        <label class="field">Día de corte
          <input type="number" inputmode="numeric" min="1" max="31" [(ngModel)]="form.cutoff_day" />
        </label>
        <label class="field">Día de pago
          <input type="number" inputmode="numeric" min="1" max="31" [(ngModel)]="form.payment_day" />
        </label>
        <label class="field">TEA por defecto (%)
          <input type="number" inputmode="decimal" step="0.01" [(ngModel)]="form.tea_pct" />
        </label>
        <label class="field">Cuenta como utilizado
          <select [(ngModel)]="form.utilization_basis">
            <option value="total">Total a pagar</option>
            <option value="principal">Solo el capital</option>
          </select>
        </label>
        @if (editingId() !== null) {
          <label class="field">Estado
            <select [(ngModel)]="form.status">
              <option value="active">Activa</option>
              <option value="closed">Cerrada</option>
            </select>
          </label>
        }
        <div class="actions full">
          <button class="btn" (click)="save()">Guardar</button>
          <button class="btn tonal" (click)="open.set(false)">Cancelar</button>
        </div>
      </section>
    }

    <section class="list">
      @for (c of cards(); track c.id) {
        <article class="item" [class.dim]="c.status === 'closed'">
          <div>
            <div class="title">
              {{ c.name }}
              @if (c.status === 'closed') { <span class="chip">Cerrada</span> }
            </div>
            <div class="muted">
              Línea {{ c.credit_limit | money }} · corte día {{ c.cutoff_day }} · paga día {{ c.payment_day }}
            </div>
          </div>
          <button class="btn ghost" (click)="edit(c)">Editar</button>
        </article>
      }
    </section>

    <h2>Exportar datos</h2>
    <section class="panel">
      <p class="muted">Descarga tu información para respaldarla o abrirla en Excel.</p>
      <div class="actions" style="margin-top: 12px">
        <button class="btn" (click)="exportFile('/export/excel', 'xlsx')">Excel completo (.xlsx)</button>
        <button class="btn tonal" (click)="exportFile('/export/csv/compras', 'csv', 'compras')">Compras (CSV)</button>
        <button class="btn tonal" (click)="exportFile('/export/csv/cuotas', 'csv', 'cuotas')">Cuotas (CSV)</button>
        <button class="btn tonal" (click)="exportFile('/export/csv/pagos', 'csv', 'pagos')">Pagos (CSV)</button>
        <button class="btn tonal" (click)="exportFile('/export/csv/tarjetas', 'csv', 'tarjetas')">Tarjetas (CSV)</button>
      </div>
    </section>

    <p class="muted note">
      Cambiar el día de corte o de pago no modifica las cuotas ya creadas, solo las compras nuevas.
    </p>
  `,
})
export class CardsPage {
  private readonly api = inject(Api);

  readonly cards = signal<Card[]>([]);
  readonly open = signal(false);
  readonly editingId = signal<number | null>(null);
  readonly error = signal<string | null>(null);
  form: CardForm = blank();

  constructor() {
    void this.load();
  }

  async exportFile(path: string, ext: string, name = 'finanzas'): Promise<void> {
    try {
      await this.api.download(path, `${name}-${todayIso()}.${ext}`);
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  async load(): Promise<void> {
    try {
      this.cards.set(await this.api.listCards());
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  startNew(): void {
    this.form = blank();
    this.editingId.set(null);
    this.error.set(null);
    this.open.set(true);
  }

  edit(card: Card): void {
    this.form = {
      name: card.name,
      credit_limit: Number(card.credit_limit),
      cutoff_day: card.cutoff_day,
      payment_day: card.payment_day,
      utilization_basis: card.utilization_basis,
      tea_pct: Math.round(Number(card.default_tea) * 10000) / 100,
      status: card.status,
    };
    this.editingId.set(card.id);
    this.error.set(null);
    this.open.set(true);
  }

  async save(): Promise<void> {
    const f = this.form;
    if (!f.name.trim() || f.credit_limit === null || !f.cutoff_day || !f.payment_day) {
      this.error.set('Completa nombre, línea, día de corte y día de pago');
      return;
    }
    const body = {
      name: f.name.trim(),
      credit_limit: money2(f.credit_limit),
      cutoff_day: f.cutoff_day,
      payment_day: f.payment_day,
      utilization_basis: f.utilization_basis,
      default_tea: ((f.tea_pct ?? 0) / 100).toFixed(4),
    };
    try {
      const id = this.editingId();
      if (id === null) await this.api.createCard(body);
      else await this.api.updateCard(id, { ...body, status: f.status });
      this.open.set(false);
      this.error.set(null);
      await this.load();
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }
}