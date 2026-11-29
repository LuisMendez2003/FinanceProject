import { Component, HostListener, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api } from '../../core/api';
import { IncomeMonth } from '../../core/models';
import { errorMessage, money2, toNum } from '../../core/util';
import { MoneyPipe } from '../../shared/money.pipe';

interface Row {
  id: number;
  month: string;
  base: number;
  bonus: number;
  pct: number;
  eps: number;
  grat: number;
  cts: number;
  other: number;
  saving: boolean;
  snap: string;
}

const snapOf = (r: Row): string =>
  JSON.stringify([r.base, r.bonus, r.pct, r.eps, r.grat, r.cts, r.other]);

const toRow = (m: IncomeMonth): Row => {
  const row: Row = {
    id: m.id,
    month: m.month,
    base: toNum(m.base_salary),
    bonus: toNum(m.bonus),
    pct: Math.round(toNum(m.pension_rate) * 10000) / 100,
    eps: toNum(m.health_deduction),
    grat: toNum(m.gratification),
    cts: toNum(m.cts),
    other: toNum(m.other_income),
    saving: false,
    snap: '',
  };
  row.snap = snapOf(row);
  return row;
};

@Component({
  selector: 'app-income-page',
  imports: [FormsModule, MoneyPipe],
  templateUrl: './income.page.html', 
  styleUrl: './income.page.scss',
})


export class IncomePage {
  private readonly api = inject(Api);

  readonly year = signal(new Date().getFullYear());
  readonly rows = signal<Row[]>([]);
  readonly error = signal<string | null>(null);
  newYear = { base: null as number | null, bonus: 0, pct: null as number | null, eps: 0 };

  constructor() {
    void this.load();
  }

  async load(): Promise<void> {
    try {
      this.rows.set((await this.api.incomeYear(this.year())).map(toRow));
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  setYear(year: number): void {
    this.year.set(year);
    void this.load();
  }

  monthName(iso: string): string {
    const [y, m] = iso.split('-').map(Number);
    return new Date(y, m - 1, 1).toLocaleDateString('es-PE', { month: 'long' });
  }

  net(r: Row): number {
    const pension = Math.round(r.base * r.pct) / 100;
    return r.base + r.bonus - pension - r.eps + r.grat + r.other;
  }

  yearNet(): number {
    return this.rows().reduce((sum, r) => sum + this.net(r), 0);
  }

  isDirty(r: Row): boolean {
    return snapOf(r) !== r.snap;
  }

  hasUnsaved(): boolean {
    return this.rows().some((r) => this.isDirty(r));
  }

  @HostListener('window:beforeunload', ['$event'])
  warnBeforeUnload(event: BeforeUnloadEvent): void {
    if (this.hasUnsaved()) event.preventDefault();
  }

  async createYear(): Promise<void> {
    const n = this.newYear;
    if (n.base === null || n.pct === null) {
      this.error.set('Indica sueldo base y porcentaje de AFP');
      return;
    }
    try {
      await this.api.createIncomeYear({
        year: this.year(),
        base_salary: money2(n.base),
        bonus: money2(n.bonus ?? 0),
        pension_rate: (n.pct / 100).toFixed(4),
        health_deduction: money2(n.eps ?? 0),
      });
      this.error.set(null);
      await this.load();
    } catch (e) {
      this.error.set(errorMessage(e));
    }
  }

  async save(r: Row): Promise<void> {
    r.saving = true;
    try {
      const updated = await this.api.updateIncome(r.id, {
        base_salary: money2(r.base),
        bonus: money2(r.bonus),
        pension_rate: (r.pct / 100).toFixed(4),
        health_deduction: money2(r.eps),
        gratification: money2(r.grat),
        cts: money2(r.cts),
        other_income: money2(r.other),
      });
      this.error.set(null);
      this.rows.update((list) => list.map((x) => (x.id === r.id ? toRow(updated) : x)));
    } catch (e) {
      r.saving = false;
      this.error.set(errorMessage(e));
    }
  }

}