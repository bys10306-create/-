import { useCallback, useEffect, useState } from 'react';
import { AppHeader } from '../components/AppHeader';
import { Button } from '../components/Button';
import { Card, CardContent } from '../components/Card';
import { Badge } from '../components/Badge';
import { Modal } from '../components/Modal';
import { useAuth } from '../context/AuthContext';
import { billingApi } from '../services/api';
import type { AdminSubscription, BillingSummary, CurrentPlan, Invoice, Plan } from '../types/billing';
import { formatLimit, formatMoney } from '../types/billing';
import {
  AlertCircle, CheckCircle2, CreditCard, Gauge, Loader2,
  Receipt, ShieldCheck, Sparkles, TrendingUp,
} from 'lucide-react';
import toast from 'react-hot-toast';

const AUDIENCE_LABELS: Record<string, string> = {
  student: 'للطلاب',
  teacher: 'للمعلمين',
  school: 'للمدارس',
  parent: 'لأولياء الأمور',
};

const SUBSCRIPTION_LABELS: Record<string, string> = {
  pending: 'بانتظار الدفع',
  active: 'فعّال',
  expired: 'منتهي',
  canceled: 'ملغى',
};

const INVOICE_LABELS: Record<string, string> = {
  pending: 'قيد الدفع',
  paid: 'مدفوعة',
  failed: 'فاشلة',
  refunded: 'مسترجعة',
};

const INVOICE_VARIANTS: Record<string, 'default' | 'success' | 'warning' | 'danger' | 'info'> = {
  pending: 'warning',
  paid: 'success',
  failed: 'danger',
  refunded: 'info',
};

function formatDate(value: string | null): string {
  if (!value) return '—';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return '—';
  return parsed.toLocaleDateString('ar-EG', { dateStyle: 'medium' });
}

function planFeatures(plan: Plan): string[] {
  const features: string[] = [];
  features.push(plan.max_courses < 0 ? 'دورات غير محدودة' : `${plan.max_courses} دورة`);
  features.push(plan.max_enrolled_courses < 0 ? 'متابعة غير محدودة للدورات' : `${plan.max_enrolled_courses} دورة مسجَّل بها`);
  if (plan.max_students !== 0) {
    features.push(plan.max_students < 0 ? 'طلاب غير محدودين' : `${plan.max_students} طالب`);
  }
  features.push(
    plan.max_storage_mb < 0 ? 'تخزين غير محدود' : `تخزين ${plan.max_storage_mb} ميغابايت`,
  );
  features.push(
    plan.max_ai_generations_per_month < 0
      ? 'توليد ذكاء اصطناعي غير محدود'
      : `${plan.max_ai_generations_per_month} توليد ذكاء اصطناعي شهرياً`,
  );
  return features;
}

export function Billing() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';

  const [current, setCurrent] = useState<CurrentPlan | null>(null);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [summary, setSummary] = useState<BillingSummary | null>(null);
  const [adminSubscriptions, setAdminSubscriptions] = useState<AdminSubscription[]>([]);
  const [pendingInvoices, setPendingInvoices] = useState<Invoice[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyPlan, setBusyPlan] = useState<string | null>(null);
  const [checkout, setCheckout] = useState<{ number: string; amount: number; currency: string; instructions: string } | null>(null);

  const load = useCallback(async () => {
    try {
      setLoading(true);
      const [currentPlan, planList, invoiceList] = await Promise.all([
        billingApi.getSubscription(),
        billingApi.listPlans(),
        billingApi.listInvoices(),
      ]);
      setCurrent(currentPlan);
      setPlans(planList);
      setInvoices(invoiceList);

      if (isAdmin) {
        const [adminSummary, subs, adminInvoices] = await Promise.all([
          billingApi.adminSummary(),
          billingApi.adminListSubscriptions(),
          billingApi.adminListInvoices(),
        ]);
        setSummary(adminSummary);
        setAdminSubscriptions(subs);
        setPendingInvoices(adminInvoices.filter(invoice => invoice.status === 'pending'));
      }
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'فشل في تحميل بيانات الاشتراك');
    } finally {
      setLoading(false);
    }
  }, [isAdmin]);

  useEffect(() => {
    load();
  }, [load]);

  const handleSubscribe = async (plan: Plan) => {
    try {
      setBusyPlan(plan.code);
      const result = await billingApi.subscribe(plan.code, plan.audience === 'school' ? 10 : 1);
      setCheckout({
        number: result.invoice.number,
        amount: result.invoice.amount,
        currency: result.invoice.currency,
        instructions: result.instructions,
      });
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذّر إنشاء الفاتورة');
    } finally {
      setBusyPlan(null);
    }
  };

  const handleCancel = async () => {
    try {
      setBusyPlan('cancel');
      setCurrent(await billingApi.cancelSubscription());
      toast.success('تم إيقاف التجديد التلقائي');
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذّر إلغاء الاشتراك');
    } finally {
      setBusyPlan(null);
    }
  };

  const handleConfirmInvoice = async (invoice: Invoice) => {
    const reference = window.prompt(`رقم عملية التحويل للفاتورة ${invoice.number}:`) || undefined;
    try {
      setBusyPlan(`invoice-${invoice.id}`);
      await billingApi.adminConfirmInvoice(invoice.id, reference);
      toast.success('تم تأكيد الدفع وتفعيل الاشتراك');
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذّر تأكيد الفاتورة');
    } finally {
      setBusyPlan(null);
    }
  };

  const handleExtend = async (subscription: AdminSubscription) => {
    try {
      setBusyPlan(`sub-${subscription.id}`);
      await billingApi.adminExtendSubscription(subscription.id, 30, 'تمديد من لوحة الإدارة');
      toast.success('تم تمديد الاشتراك 30 يوماً');
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذّر التمديد');
    } finally {
      setBusyPlan(null);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-royal" />
      </div>
    );
  }

  const metrics = current?.usage.metrics ?? [];

  return (
    <div className="min-h-screen">
      <AppHeader active="billing" />
      <main className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10 space-y-4">
        {/* Hero */}
        <section className="rounded-3xl royal-academic-grid text-pure p-4 sm:p-5 shadow-royal-hero border border-gold/40 flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="px-2.5 py-0.5 rounded-full bg-gold/20 border border-gold/50 text-gold-light text-[10px] font-extrabold">
              الاشتراكات والفوترة
            </span>
            <h1 className="text-lg sm:text-xl font-black font-display mt-2">إدارة خطتك وبطاقات التفعيل</h1>
            <p className="text-[11px] text-blue-200 mt-1">تابع استهلاكك، جدّد اشتراكك، وفعّل البطاقات التعليمية.</p>
          </div>
          <div className="w-10 h-10 rounded-2xl bg-pure/10 border border-gold/40 text-gold-light flex items-center justify-center">
            <CreditCard className="w-5 h-5" />
          </div>
        </section>

        {/* Current plan */}
        {current && (
          <Card>
            <CardContent>
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="w-5 h-5 text-royal" />
                    <h2 className="text-xl font-bold text-royal-deep">{current.plan.name}</h2>
                    <Badge variant={current.plan.is_free ? 'default' : 'success'}>
                      {current.plan.is_free ? 'مجاني' : formatMoney(current.plan.price_monthly, current.plan.currency)}
                    </Badge>
                    {current.subscription && (
                      <Badge
                        variant={
                          current.subscription.status === 'active'
                            ? 'success'
                            : current.subscription.status === 'pending'
                              ? 'warning'
                              : 'default'
                        }
                      >
                        {SUBSCRIPTION_LABELS[current.subscription.status] || current.subscription.status}
                      </Badge>
                    )}
                  </div>
                  <p className="text-sm text-muted mt-1">
                    {current.subscription?.expires_at
                      ? `ينتهي في ${formatDate(current.subscription.expires_at)}`
                      : 'لا يوجد اشتراك مدفوع — أنت على الخطة المجانية'}
                  </p>
                  {current.days_remaining !== null && current.days_remaining <= 7 && (
                    <p className="text-sm text-amber-600 mt-1">
                      ينتهي الاشتراك بعد {current.days_remaining} يوم — جدّد الآن لتفادي فقدان المزايا.
                    </p>
                  )}
                </div>
                {current.subscription?.status === 'active' && current.subscription.auto_renew && (
                  <Button
                    variant="secondary"
                    size="sm"
                    loading={busyPlan === 'cancel'}
                    onClick={handleCancel}
                  >
                    إيقاف التجديد التلقائي
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>
        )}

        {/* Usage meters */}
        <Card>
          <CardContent>
            <div className="flex items-center gap-2 mb-4">
              <Gauge className="w-5 h-5 text-royal" />
              <h2 className="text-lg font-semibold text-royal-deep">استهلاكك هذا الشهر</h2>
              <span className="text-xs text-muted/70">({current?.usage.period})</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {metrics.map(metric => {
                const ratio = metric.unlimited ? 0 : Math.min(metric.used / Math.max(metric.limit, 1), 1);
                const tone = metric.unlimited
                  ? 'bg-royal'
                  : ratio >= 1
                    ? 'bg-red-500'
                    : ratio >= 0.8
                      ? 'bg-amber-500'
                      : 'bg-green-500';
                return (
                  <div key={metric.key} className="border border-royal-deep/10 rounded-lg p-3">
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-royal-deep/70">{metric.label}</span>
                      <span className="font-medium text-royal-deep">
                        {metric.unlimited ? 'غير محدود' : `${metric.used} / ${formatLimit(metric.limit)}`}
                      </span>
                    </div>
                    <div className="h-2 bg-ivoryWarm rounded-full mt-2 overflow-hidden">
                      <div
                        className={`h-full rounded-full ${tone}`}
                        style={{ width: `${metric.unlimited ? 100 : Math.max(ratio * 100, 3)}%` }}
                      />
                    </div>
                    {metric.limit === 0 && !metric.unlimited ? (
                      <p className="text-xs text-muted/70 mt-1">غير متاح في هذه الخطة</p>
                    ) : null}
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>

        {/* Admin: revenue + pending invoices */}
        {isAdmin && summary && (
          <Card>
            <CardContent>
              <div className="flex items-center gap-2 mb-4">
                <TrendingUp className="w-5 h-5 text-royal" />
                <h2 className="text-lg font-semibold text-royal-deep">ملخص الفوترة (إدارة)</h2>
              </div>
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
                <div className="border border-royal-deep/10 rounded-lg p-3">
                  <p className="text-xs text-muted">اشتراكات فعّالة</p>
                  <p className="text-xl font-bold text-royal-deep">{summary.active_subscriptions}</p>
                </div>
                <div className="border border-royal-deep/10 rounded-lg p-3">
                  <p className="text-xs text-muted">فواتير مدفوعة</p>
                  <p className="text-xl font-bold text-royal-deep">{summary.paid_invoices}</p>
                </div>
                <div className="border border-royal-deep/10 rounded-lg p-3">
                  <p className="text-xs text-muted">بانتظار الدفع</p>
                  <p className="text-xl font-bold text-amber-600">{summary.pending_invoices}</p>
                </div>
                <div className="border border-royal-deep/10 rounded-lg p-3">
                  <p className="text-xs text-muted">الإيرادات</p>
                  <p className="text-xl font-bold text-green-600">
                    {formatMoney(summary.revenue_total, summary.currency)}
                  </p>
                </div>
              </div>

              {pendingInvoices.length > 0 && (
                <div className="mb-4">
                  <h3 className="text-sm font-semibold text-royal-deep mb-2">فواتير بانتظار التأكيد</h3>
                  <div className="space-y-2">
                    {pendingInvoices.map(invoice => (
                      <div
                        key={invoice.id}
                        className="flex flex-wrap items-center justify-between gap-2 border border-amber-200 bg-amber-50 rounded-lg px-3 py-2"
                      >
                        <div className="text-sm text-royal-deep/80">
                          <span className="font-mono">{invoice.number}</span> —{' '}
                          {formatMoney(invoice.amount, invoice.currency)}
                        </div>
                        <Button
                          size="sm"
                          loading={busyPlan === `invoice-${invoice.id}`}
                          onClick={() => handleConfirmInvoice(invoice)}
                        >
                          <CheckCircle2 className="w-4 h-4" />
                          تأكيد الدفع
                        </Button>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <h3 className="text-sm font-semibold text-royal-deep mb-2">الاشتراكات</h3>
              <div className="overflow-x-auto">
                <table className="min-w-full text-sm">
                  <thead className="bg-ivory text-royal-deep/70">
                    <tr>
                      <th className="text-right px-3 py-2">المستخدم</th>
                      <th className="text-right px-3 py-2">الخطة</th>
                      <th className="text-right px-3 py-2">الحالة</th>
                      <th className="text-right px-3 py-2">ينتهي</th>
                      <th className="text-right px-3 py-2">إجراء</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-royal-deep/10">
                    {adminSubscriptions.map(subscription => (
                      <tr key={subscription.id}>
                        <td className="px-3 py-2 text-royal-deep">{subscription.username || `#${subscription.user_id}`}</td>
                        <td className="px-3 py-2 text-royal-deep/70">{subscription.plan_name}</td>
                        <td className="px-3 py-2">
                          <Badge variant={subscription.status === 'active' ? 'success' : 'default'}>
                            {SUBSCRIPTION_LABELS[subscription.status] || subscription.status}
                          </Badge>
                        </td>
                        <td className="px-3 py-2 text-royal-deep/70">{formatDate(subscription.expires_at)}</td>
                        <td className="px-3 py-2">
                          <Button
                            size="sm"
                            variant="secondary"
                            loading={busyPlan === `sub-${subscription.id}`}
                            onClick={() => handleExtend(subscription)}
                          >
                            +30 يوم
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        )}

        {/* Plans */}
        <section>
          <h2 className="text-lg font-semibold text-royal-deep mb-3">الخطط المتاحة</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {plans.map(plan => {
              const isCurrent = current?.plan.code === plan.code;
              return (
                <Card
                  key={plan.id}
                  className={isCurrent ? 'border-royal/30 ring-1 ring-royal/20' : undefined}
                >
                  <CardContent>
                    <div className="flex items-center justify-between">
                      <h3 className="font-bold text-royal-deep">{plan.name}</h3>
                      {isCurrent && <Badge variant="success">خطتك الحالية</Badge>}
                    </div>
                    <p className="text-xs text-muted mt-1">{AUDIENCE_LABELS[plan.audience] || plan.audience}</p>
                    <p className="text-2xl font-bold text-royal-deep mt-3">
                      {plan.is_free ? 'مجاناً' : formatMoney(plan.price_monthly, plan.currency)}
                      {!plan.is_free && (
                        <span className="text-sm font-normal text-muted"> / {plan.duration_days} يوم</span>
                      )}
                    </p>
                    {plan.description && <p className="text-sm text-royal-deep/70 mt-2">{plan.description}</p>}
                    <ul className="mt-3 space-y-1 text-sm text-royal-deep/70">
                      {planFeatures(plan).map(feature => (
                        <li key={feature} className="flex items-start gap-2">
                          <CheckCircle2 className="w-4 h-4 text-green-500 mt-0.5 shrink-0" />
                          <span>{feature}</span>
                        </li>
                      ))}
                    </ul>
                    <div className="mt-4">
                      {isCurrent ? (
                        <Button variant="secondary" size="sm" disabled className="w-full">
                          <Sparkles className="w-4 h-4" />
                          مفعّلة الآن
                        </Button>
                      ) : (
                        <Button
                          size="sm"
                          className="w-full"
                          loading={busyPlan === plan.code}
                          onClick={() => handleSubscribe(plan)}
                        >
                          <CreditCard className="w-4 h-4" />
                          {plan.is_free ? 'تفعيل مجاني' : 'اشترك الآن'}
                        </Button>
                      )}
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </section>

        {/* Invoices */}
        <Card>
          <CardContent>
            <div className="flex items-center gap-2 mb-4">
              <Receipt className="w-5 h-5 text-royal" />
              <h2 className="text-lg font-semibold text-royal-deep">فواتيري</h2>
            </div>
            {invoices.length === 0 ? (
              <p className="text-sm text-muted">لا توجد فواتير بعد.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full text-sm">
                  <thead className="bg-ivory text-royal-deep/70">
                    <tr>
                      <th className="text-right px-3 py-2">رقم الفاتورة</th>
                      <th className="text-right px-3 py-2">المبلغ</th>
                      <th className="text-right px-3 py-2">الحالة</th>
                      <th className="text-right px-3 py-2">التاريخ</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-royal-deep/10">
                    {invoices.map(invoice => (
                      <tr key={invoice.id}>
                        <td className="px-3 py-2 font-mono text-royal-deep/80">{invoice.number}</td>
                        <td className="px-3 py-2 text-royal-deep">{formatMoney(invoice.amount, invoice.currency)}</td>
                        <td className="px-3 py-2">
                          <Badge variant={INVOICE_VARIANTS[invoice.status] || 'default'}>
                            {INVOICE_LABELS[invoice.status] || invoice.status}
                          </Badge>
                        </td>
                        <td className="px-3 py-2 text-royal-deep/70">{formatDate(invoice.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      </main>

      <Modal
        isOpen={checkout !== null}
        onClose={() => setCheckout(null)}
        title="فاتورة جاهزة"
        description="حوّل المبلغ ثم أرسل رقم العملية لإدارة المنصة لتفعيل اشتراكك."
        size="md"
      >
        {checkout && (
          <div className="space-y-3 text-sm">
            <div className="flex justify-between">
              <span className="text-muted">رقم الفاتورة</span>
              <span className="font-mono text-royal-deep">{checkout.number}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted">المبلغ</span>
              <span className="font-bold text-royal-deep">{formatMoney(checkout.amount, checkout.currency)}</span>
            </div>
            <p className="bg-ivory border border-royal-deep/10 rounded-lg p-3 text-royal-deep/80 leading-6">
              {checkout.instructions}
            </p>
            {checkout.amount === 0 ? (
              <p className="text-green-700 flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4" />
                هذه خطة مجانية — يمكن تفعيلها مباشرة.
              </p>
            ) : (
              <p className="text-amber-700 flex items-start gap-2">
                <AlertCircle className="w-4 h-4 mt-0.5" />
                الاشتراك يبقى بانتظار الدفع حتى تؤكده الإدارة.
              </p>
            )}
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setCheckout(null)}>
                إغلاق
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
