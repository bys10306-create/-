import type { Invoice } from './billing';

export interface CoursePurchase {
  id: number;
  course_id: number;
  student_id: number;
  invoice_id: number | null;
  amount: number;
  currency: string;
  status: 'pending' | 'paid' | 'refunded' | 'failed';
  paid_at: string | null;
  created_at: string;
}

export interface PurchaseCheckout {
  purchase: CoursePurchase;
  invoice: Invoice;
  checkout_url: string | null;
  instructions: string;
}

export interface Earning {
  id: number;
  teacher_id: number;
  course_id: number | null;
  purchase_id: number | null;
  amount: number;
  platform_fee: number;
  net_amount: number;
  commission_percent: number;
  status: 'pending' | 'available' | 'reversed';
  available_at: string | null;
  created_at: string;
}

export interface EarningsSummary {
  pending_total: number;
  available_total: number;
  paid_out_total: number;
  reserved_total: number;
  balance: number;
  gross_total: number;
  platform_fee_total: number;
  net_total: number;
  currency: string;
}

export interface Payout {
  id: number;
  teacher_id: number;
  amount: number;
  status: 'requested' | 'approved' | 'paid' | 'rejected';
  method: string;
  reference: string | null;
  note: string | null;
  requested_at: string | null;
  processed_at: string | null;
  processed_by: number | null;
}
