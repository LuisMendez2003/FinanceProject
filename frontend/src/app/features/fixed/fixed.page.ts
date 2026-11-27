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
  template: `
    <div class="page-head">
      <h1>Gastos fijos</h1>
      <input class="plain" type="month" [ngModel]="month()" (ngModelChange)="setMonth($event)" />
    </div>

    @if (error()) { <p class="error">{{ error() }}</p> }

    @if (summary(); as s) {
      <section class="panel">
        <div class="actions">
          <span class="chip">Servicios {{ s.total_services | money }}</span>
          <span class="chip">Suscripciones {{ s.total_subscriptions | money }}</span>
          <strong>Total {{ s.total | money }}</strong>
        </div>
      </section>
    }

    @for (k of kinds; track k.value) {
      <h2>{{ k.label }}</h2>
      <section class="list">
        @for (r of rowsOf(k.value); track r.id) {
          <article class="item">
            <div>
              <div class="title">{{ r.name }}</div>
              <div class="fixed-inputs" style="margin-top: 8px">
                <label class="field">Estimado
                  <input class="num" type="number" step="0.01" [(ngModel)]="r.estimated" />
                </label>
                <label class="field">Este mes
                  <input class="num" type="number" step="0.01" [(ngModel)]="r.real" placeholder="—" />
                </label>
              </div>
            </div>
            <div class="actions">
              <button class="btn small" (click)="save(r)">Guardar</button>
              <button class="btn ghost small danger" (click)="remove(r)">Quitar</button>
            </div>
          </article>
        } @empty {
          <p class="muted">Sin elementos.</p>
        }
      </section>
    }

    <h2>Agregar</h2>
    <section class="panel form-grid">
      <label class="field">Nombre
        <input [(ngModel)]="newName" placeholder="Netflix, Luz…" />
      </label>
      <label class="field">Tipo
        <select [(ngModel)]="newKind">
          <option value="subscription">Suscripción</option>
          <option value="service">Servicio</option>
        </select>
      </label>
      <label class="field">Monto estimado (S/)
        <input type="number" inputmode="decimal" step="0.01" [(ngModel)]="newAmount" />
      </label>
      <button class="btn full" (click)="add()">Agregar</button>
    </section>
    <p class="muted">En los servicios que varían (luz, agua, gas) anota lo que pagaste este mes en “Este mes”.</p>
  `,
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