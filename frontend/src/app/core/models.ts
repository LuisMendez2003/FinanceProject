export interface CardSummary {
  id: number;
  name: string;
  status: string;
  credit_limit: string;
  used: string;
  available: string;
  usage_pct: string | null;
  over_recommended: boolean;
}

export interface PendingCell {
  card_id: number;
  card_name: string;
  amount: string;
}

export interface PendingMonth {
  billing_month: string;
  cards: PendingCell[];
  total: string;
}

export interface PendingReport {
  months: PendingMonth[];
  card_totals: PendingCell[];
  grand_total: string;
}

export interface Card {
  id: number;
  name: string;
  credit_limit: string;
  cutoff_day: number;
  payment_day: number;
  utilization_basis: 'principal' | 'total';
  default_tea: string;
  status: 'active' | 'closed';
}

export interface InstallmentOut {
  id: number;
  number: number;
  principal: string;
  interest: string;
  total: string;
  cutoff_date: string;
  billing_month: string;
  due_date: string;
  adjusted_manually: boolean;
}

export interface Purchase {
  id: number;
  card_id: number;
  purchase_date: string;
  category: string;
  description: string;
  amount: string;
  installment_count: number;
  tea: string;
  entry_type: 'purchase' | 'cashback';
  deleted_at: string | null;
  installments: InstallmentOut[];
}

export interface InstallmentRow {
  id: number;
  purchase_id: number;
  description: string;
  installment_count: number;
  card_id: number;
  card_name: string;
  number: number;
  principal: string;
  interest: string;
  total: string;
  paid_amount: string;
  pending_amount: string;
  status: 'pending' | 'partial' | 'paid';
  cutoff_date: string;
  billing_month: string;
  due_date: string;
  adjusted_manually: boolean;
}

export interface Allocation {
  id: number;
  payment_id: number;
  installment_id: number;
  amount: string;
}

export interface Payment {
  id: number;
  card_id: number;
  amount: string;
  paid_on: string;
  note: string | null;
  allocated: string;
  excess: string;
  allocations: Allocation[];
}

export interface IncomeMonth {
  id: number;
  month: string;
  base_salary: string;
  bonus: string;
  pension_rate: string;
  health_deduction: string;
  gratification: string;
  cts: string;
  other_income: string;
  gross: string;
  pension: string;
  net: string;
}

export interface FixedItem {
  id: number;
  name: string;
  kind: 'service' | 'subscription';
  estimated_amount: string;
  actual_amount: string | null;
  amount: string;
}

export interface FixedSummary {
  month: string;
  items: FixedItem[];
  total_services: string;
  total_subscriptions: string;
  total: string;
}

export interface ImportSummary {
  cards: number;
  purchases: number;
  installments: number;
  payments: number;
  allocations: number;
  income_months: number;
  fixed_expenses: number;
}