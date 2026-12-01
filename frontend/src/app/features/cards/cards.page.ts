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
  templateUrl: './cards.page.html',
})
export class CardsPage {
  private readonly api = inject(Api);

  readonly cards = signal<Card[]>([]);
  readonly open = signal(false);
  readonly editingId = signal<number | null>(null);
  readonly error = signal<string | null>(null);
  readonly message = signal<string | null>(null);
  readonly importing = signal(false);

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

  async importFile(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    if (!confirm(`¿Importar "${file.name}" en esta cuenta? Solo funciona si la cuenta está vacía.`)) return;
    this.importing.set(true);
    this.error.set(null);
    this.message.set(null);
    try {
      const r = await this.api.importExcel(file);
      this.message.set(
        `Importado: ${r.cards} tarjetas, ${r.purchases} compras, ${r.installments} cuotas, ` +
          `${r.payments} pagos, ${r.income_months} meses de ingresos y ${r.fixed_expenses} gastos fijos.`,
      );
      await this.load();
    } catch (e) {
      this.error.set(errorMessage(e));
    } finally {
      this.importing.set(false);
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