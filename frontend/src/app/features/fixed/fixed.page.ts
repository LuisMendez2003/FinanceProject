import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api } from '../../core/api';
import { FixedSummary } from '../../core/models';
import { errorMessage, money2, todayIso } from '../../core/util';
import { MoneyPipe } from '../../shared/money.pipe';

interface Row {
  id: number;
  name: string;
  kind: 'service' | 'subscription';
  estimated: number;
  real: number | null;
  origEstimated: number;
  origReal: number | null;
}

@Component({
  selector: 'app-fixed-page',
  imports: [FormsModule, MoneyPipe],
  templateUrl: './fixed.page.html',
})

export class FixedPage {
  private readonly api = inject(Api);

  readonly kinds = [
    { value: 'service' as const, label: 'Servicios' },
    { value: 'subscription' as const, label: 'Suscripciones' },
  ];
  readonly month = signal(todayIso().slice(0, 7));
  readonly summary = signal<FixedSummary | null>(null);
  readonly rows = signal<Row[]>([]);
  readonly error = signal<string | null>(null);

  newName = '';
  newKind: 'service' | 'subscription' = 'subscription';
  newAmount: number | null = null;

  constructor() {
    void this.load();
  }

  async load(): Promise<void> {
    try {
      const s = await this.api.fixedSummary(`${this.month()}-01`);
      this.summary.set(s);
      this.rows.set(
        s.items.map((i) => ({
          id: i.id,
          name: i.name,
          kind: i.kind,
          estimated: Number(i.estimated_amount),
          real: i.actual_amount === null ? null : Number(i.actual_amount),
          origEstimated: Number(i.estimated_amount),
          origReal: i.actual_amount === null ? null : Number(i.actual_amount),
        })),
      );
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  setMonth(value: string): void {
    if (!value) return;
    this.month.set(value);
    void this.load();
  }

  rowsOf(kind: string): Row[] {
    return this.rows().filter((r) => r.kind === kind);
  }

  async save(r: Row): Promise<void> {
    try {
      if (r.estimated !== r.origEstimated) {
        await this.api.updateFixed(r.id, { estimated_amount: money2(r.estimated ?? 0) });
      }
      if (r.real !== null && r.real !== r.origReal) {
        await this.api.saveFixedRecord(r.id, { month: `${this.month()}-01`, amount: money2(r.real) });
      }
      this.error.set(null);
      await this.load();
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  async remove(r: Row): Promise<void> {
    if (!confirm(`¿Quitar "${r.name}"? Su historial se conserva.`)) return;
    try {
      await this.api.deactivateFixed(r.id);
      await this.load();
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  async add(): Promise<void> {
    if (!this.newName.trim() || this.newAmount === null) {
      this.error.set('Indica nombre y monto estimado');
      return;
    }
    try {
      await this.api.createFixed({
        name: this.newName.trim(),
        kind: this.newKind,
        estimated_amount: money2(this.newAmount),
      });
      this.newName = '';
      this.newAmount = null;
      this.error.set(null);
      await this.load();
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }
}