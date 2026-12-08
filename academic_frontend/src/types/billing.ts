export type SubscriptionStatus = 'pending' | 'active' | 'expired' | 'canceled';

export type InvoiceStatus = 'pending' | 'paid' | 'failed' | 'refunded';

export type PlanAudience = 'student' | 'teacher' | 'school' | 'parent';

export interface Plan {
  id: number;
  code: string;
  name: string;
  description: string | null;
  audience: PlanAudience;
  price_monthly: number;
  currency: string;
  duration_days: number;
  is_free: boolean;
  max_courses: number;
  max_enrolled_courses: number;
  max_students: number;
  max_storage_mb: number;
  max_ai_generations_per_month: number;
}

export interface UsageMetric {
  key: string;
  label: string;
  used: number;
  limit: number;
  remaining: number;
  unlimited: boolean;
}

export interface UsageSummary {
  period: string;
  metrics: UsageMetric[];
  ai_generations: number;
  storage_bytes: number;
}

export interface Subscription {
  id: number;
  user_id: number;
  plan_id: number;
  status: SubscriptionStatus;
  starts_at: string | null;
  expires_at: string | null;
  auto_renew: boolean;
  seats: number;
  provider: string;
  created_at: string;
}

export interface Invoice {
  id: number;
  number: string;
  user_id: number;
  subscription_id: number | null;
  plan_id: number | null;
  amount: number;
  currency: string;
  status: InvoiceStatus;
  provider: string;
  payment_method: string | null;
  period_start: string | null;
  period_end: string | null;
  paid_at: string | null;
  created_at: string;
}

export interface CurrentPlan {
  plan: Plan;
  subscription: Subscription | null;
  usage: UsageSummary;
  days_remaining: number | null;
  can_create_course: boolean;
  can_generate_ai: boolean;
}

export interface Checkout {
  invoice: Invoice;
  subscription: Subscription;
  checkout_url: string | null;
  instructions: string;
}

export interface AdminSubscription {
  id: number;
  user_id: number;
  username: string | null;
  plan_code: string;
  plan_name: string;
  status: SubscriptionStatus;
  starts_at: string | null;
  expires_at: string | null;
  auto_renew: boolean;
  seats: number;
  provider: string;
  created_at: string;
}

export interface BillingSummary {
  active_subscriptions: number;
  paid_invoices: number;
  pending_invoices: number;
  revenue_total: number;
  currency: string;
  subscriptions_by_plan: Record<string, number>;
}

export const formatLimit = (value: number): string => (value < 0 ? 'غير محدود' : String(value));

export const formatMoney = (amount: number, currency: string): string =>
  `${new Intl.NumberFormat('ar-EG').format(amount)} ${currency}`;
