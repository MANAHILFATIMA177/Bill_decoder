export interface Line { type: string; amount: number }

export interface Level1 {
  provider: "KE" | "LESCO" | "IESCO" | null;
  tariff: string | null;
  sanctioned_load_kw: number | null;
  bill_month: string | null;
  reading_date: string | null;
  issue_date: string | null;
  due_date: string | null;
  previous_reading: number | null;
  current_reading: number | null;
  units_consumed: number | null;
  charges: Line[];
  total_charges: number | null;
  taxes: Line[];
  total_taxes: number | null;
  current_bill: number | null;
  arrears: number | null;
  payable_within_due_date: number | null;
  payable_after_due_date: number | null;
}

export interface Issue { level: "error" | "warning"; code: string; message: string }
export interface UsagePoint { month: string; units: number }
export interface BillingRow { month: string; billed_amount: number | null; payment: number | null }

export interface Context {
  usage_history?: UsagePoint[];
  billing_history?: BillingRow[];
  current_month_in_history?: string | null;
  messages?: string | null;
}

export interface Stats {
  avg_excluding_current?: number;
  highest_month?: UsagePoint;
  lowest_month?: UsagePoint;
  difference_vs_previous_month?: number;
  pct_change_vs_previous_month?: number;
  late_payment_extra?: number;
  tax_pct_of_current_bill?: number;
  has_negative_values?: boolean;
  months_with_no_payment_recorded?: string[];
}

export interface QA { id: string; question: string; answer: string; created_at: string }

export type BillStatus = "processing" | "done" | "failed";

export interface Bill {
  id: string;
  filename: string;
  created_at: string;
  status: BillStatus;
  error: string | null;
  level1: Level1 | null; // null until the analysis has finished
  issues: Issue[];
  context: Context;
  stats: Stats;
  qa: QA[];
}

/** A bill whose analysis finished: the only kind the detail screens render. */
export type DoneBill = Bill & { level1: Level1 };

export interface BillSummary {
  id: string;
  filename: string;
  created_at: string;
  status: BillStatus;
  error: string | null;
  provider: string | null;
  bill_month: string | null;
  current_bill: number | null;
  units_consumed: number | null;
  warnings: number;
}

export interface Health { status: string; configured: boolean; version?: string; provider?: string; model?: string; detail?: string }
