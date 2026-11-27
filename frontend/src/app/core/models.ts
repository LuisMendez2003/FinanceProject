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