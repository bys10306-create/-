import { useCallback, useEffect, useState } from 'react';
import { AppHeader } from '../components/AppHeader';
import { Button } from '../components/Button';
import { Card, CardContent } from '../components/Card';
import { Badge } from '../components/Badge';
import { Modal } from '../components/Modal';
import { Input } from '../components/Input';
import { useAuth } from '../context/AuthContext';
import { billingApi, coursesApi } from '../services/api';
import type { AdminSubscription, BillingSummary, CurrentPlan, Invoice, Plan } from '../types/billing';
import type { Payout } from '../types/marketplace';
import type { ActivationCode, CodeBatch, CodeBatchPayload } from '../types/activation';
import type { Course } from '../types/course';
import { formatLimit, formatMoney } from '../types/billing';
import {
  AlertCircle, CheckCircle2, Copy, CreditCard, Gauge, KeyRound, Loader2,
  Receipt, ShieldCheck, Sparkles, Ticket, TrendingUp, Wallet,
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

const PAYOUT_LABELS: Record<string, string> = {
  requested: 'مطلوب',
  approved: 'معتمد',
  paid: 'مدفوع',
  rejected: 'مرفوض',
};

const PAYOUT_VARIANTS: Record<string, 'default' | 'success' | 'warning' | 'danger' | 'info'> = {
  requested: 'warning',
  approved: 'info',
  paid: 'success',
  rejected: 'danger',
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
  const [payouts, setPayouts] = useState<Payout[]>([]);
  const [activationCodes, setActivationCodes] = useState<ActivationCode[]>([]);
  const [adminCourses, setAdminCourses] = useState<Course[]>([]);
  const [generatedBatch, setGeneratedBatch] = useState<CodeBatch | null>(null);
  const [redeemText, setRedeemText] = useState('');
  const [redeeming, setRedeeming] = useState(false);
  const [codeForm, setCodeForm] = useState({
    kind: 'plan' as 'plan' | 'course',
    planId: '',
    courseId: '',
    count: 10,
    faceValue: 0,
    durationDays: '',
    expiresAt: '',
    maxUses: 1,
  });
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
        const [adminSummary, subs, adminInvoices, adminPayouts, codesList, courseList] = await Promise.all([
          billingApi.adminSummary(),
          billingApi.adminListSubscriptions(),
          billingApi.adminListInvoices(),
          billingApi.adminListPayouts(),
          billingApi.adminListCodes(),
          coursesApi.list({ mine_only: true }),
        ]);
        setSummary(adminSummary);
        setAdminSubscriptions(subs);
        setPendingInvoices(adminInvoices.filter(invoice => invoice.status === 'pending'));
        setPayouts(adminPayouts);
        setActivationCodes(codesList);
        setAdminCourses(courseList);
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

  const handlePayoutAction = async (payout: Payout, action: 'approve' | 'reject' | 'mark-paid') => {
    let reference: string | undefined;
    if (action === 'mark-paid') {
      const entered = window.prompt(`رقم عملية التحويل للطلب #${payout.id}:`);
      if (!entered) return;
      reference = entered;
    }
    try {
      setBusyPlan(`payout-${payout.id}`);
      await billingApi.adminPayoutAction(payout.id, action, { reference });
      toast.success('تم تحديث طلب السحب');
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذّر تحديث طلب السحب');
    } finally {
      setBusyPlan(null);
    }
  };

  const handleRedeem = async () => {
    const code = redeemText.trim();
    if (!code) {
      toast.error('أدخل كود التفعيل أولاً');
      return;
    }
    try {
      setRedeeming(true);
      const result = await billingApi.redeemCode(code);
      toast.success(result.message);
      setRedeemText('');
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذّر تفعيل الكود');
    } finally {
      setRedeeming(false);
    }
  };

  const handleGenerateCodes = async () => {
    if (codeForm.kind === 'plan' && !codeForm.planId) {
      toast.error('اختر الخطة');
      return;
    }
    if (codeForm.kind === 'course' && !codeForm.courseId) {
      toast.error('اختر الدورة');
      return;
    }
    try {
      setBusyPlan('codes');
      const payload: CodeBatchPayload = {
        kind: codeForm.kind,
        count: Number(codeForm.count) || 1,
        face_value: Number(codeForm.faceValue) || 0,
        max_uses: Number(codeForm.maxUses) || 1,
        plan_id: codeForm.kind === 'plan' ? Number(codeForm.planId) : null,
        course_id: codeForm.kind === 'course' ? Number(codeForm.courseId) : null,
        duration_days: codeForm.durationDays ? Number(codeForm.durationDays) : null,
        expires_at: codeForm.expiresAt ? new Date(codeForm.expiresAt).toISOString() : null,
      };
      const batch = await billingApi.adminCreateCodes(payload);
      setGeneratedBatch(batch);
      toast.success(`تم توليد ${batch.codes.length} كوداً`);
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذّر توليد الكروت');
    } finally {
      setBusyPlan(null);
    }
  };

  const handleDisableCode = async (code: ActivationCode) => {
    try {
      setBusyPlan(`code-${code.id}`);
      await billingApi.adminDisableCode(code.id);
      toast.success('تم تعطيل الكود');
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذّر تعطيل الكود');
    } finally {
      setBusyPlan(null);
    }
  };

  const handleCopyCodes = async () => {
    if (!generatedBatch) return;
    try {
      await navigator.clipboard.writeText(generatedBatch.codes.join('\n'));
      toast.success('تم نسخ الأكواد');
    } catch {
      toast.error('تعذّر النسخ، حدّد النص يدوياً');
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

        {/* Redeem a prepaid card */}
        <Card>
          <CardContent>
            <div className="flex items-center gap-2 mb-3">
              <KeyRound className="w-5 h-5 text-royal" />
              <h2 className="text-lg font-semibold text-royal-deep">لدي كود اشتراك</h2>
            </div>
            <div className="flex flex-wrap items-end gap-2">
              <div className="flex-1 min-w-[220px]">
                <Input
                  label="كود التفعيل"
                  placeholder="XXXX-XXXX-XXXX-XXXX"
                  value={redeemText}
                  onChange={event => setRedeemText(event.target.value)}
                />
              </div>
              <Button onClick={handleRedeem} loading={redeeming}>
                تفعيل الكود
              </Button>
            </div>
            <p className="text-[10px] text-muted mt-2">
              تُباع الكروت عبر المكاتب والوكلاء المعتمدين، وكل كود يُستخدم مرة واحدة حسب نوعه.
            </p>
          </CardContent>
        </Card>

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

        {/* Admin: teacher payouts */}
        {isAdmin && (
          <Card>
            <CardContent>
              <div className="flex items-center gap-2 mb-4">
                <Wallet className="w-5 h-5 text-royal" />
                <h2 className="text-lg font-semibold text-royal-deep">طلبات سحب الأرباح (إدارة)</h2>
              </div>
              {payouts.length === 0 ? (
                <p className="text-sm text-muted">لا توجد طلبات سحب من المعلمين.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead className="bg-ivory text-royal-deep/70">
                      <tr>
                        <th className="text-right px-3 py-2">#</th>
                        <th className="text-right px-3 py-2">المعلم</th>
                        <th className="text-right px-3 py-2">المبلغ</th>
                        <th className="text-right px-3 py-2">الحالة</th>
                        <th className="text-right px-3 py-2">المرجع</th>
                        <th className="text-right px-3 py-2">إجراء</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-royal-deep/10">
                      {payouts.map(payout => (
                        <tr key={payout.id}>
                          <td className="px-3 py-2 text-royal-deep">{payout.id}</td>
                          <td className="px-3 py-2 text-royal-deep/70">#{payout.teacher_id}</td>
                          <td className="px-3 py-2 font-semibold text-royal-deep">
                            {formatMoney(payout.amount, summary?.currency || 'IQD')}
                          </td>
                          <td className="px-3 py-2">
                            <Badge variant={PAYOUT_VARIANTS[payout.status] || 'default'}>
                              {PAYOUT_LABELS[payout.status] || payout.status}
                            </Badge>
                          </td>
                          <td className="px-3 py-2 text-royal-deep/70 font-mono text-xs">{payout.reference || '—'}</td>
                          <td className="px-3 py-2">
                            <div className="flex flex-wrap gap-1">
                              {payout.status === 'requested' && (
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  loading={busyPlan === `payout-${payout.id}`}
                                  onClick={() => handlePayoutAction(payout, 'approve')}
                                >
                                  اعتماد
                                </Button>
                              )}
                              {(payout.status === 'requested' || payout.status === 'approved') && (
                                <>
                                  <Button
                                    size="sm"
                                    loading={busyPlan === `payout-${payout.id}`}
                                    onClick={() => handlePayoutAction(payout, 'mark-paid')}
                                  >
                                    تم التحويل
                                  </Button>
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    loading={busyPlan === `payout-${payout.id}`}
                                    onClick={() => handlePayoutAction(payout, 'reject')}
                                  >
                                    رفض
                                  </Button>
                                </>
                              )}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        )}

        {/* Admin: activation codes */}
        {isAdmin && (
          <Card>
            <CardContent>
              <div className="flex items-center gap-2 mb-4">
                <Ticket className="w-5 h-5 text-royal" />
                <h2 className="text-lg font-semibold text-royal-deep">كروت التفعيل (إدارة)</h2>
              </div>

              <div className="grid gap-3 md:grid-cols-3 mb-4">
                <div>
                  <label className="block text-xs font-bold text-royal-deep mb-1.5">نوع الكرت</label>
                  <select
                    className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
                    value={codeForm.kind}
                    onChange={event => setCodeForm({ ...codeForm, kind: event.target.value as 'plan' | 'course' })}
                  >
                    <option value="plan">اشتراك خطة</option>
                    <option value="course">فتح دورة</option>
                  </select>
                </div>

                {codeForm.kind === 'plan' ? (
                  <div>
                    <label className="block text-xs font-bold text-royal-deep mb-1.5">الخطة</label>
                    <select
                      className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
                      value={codeForm.planId}
                      onChange={event => setCodeForm({ ...codeForm, planId: event.target.value })}
                    >
                      <option value="">اختر الخطة</option>
                      {plans.map(plan => (
                        <option key={plan.id} value={plan.id}>{plan.name}</option>
                      ))}
                    </select>
                  </div>
                ) : (
                  <div>
                    <label className="block text-xs font-bold text-royal-deep mb-1.5">الدورة</label>
                    <select
                      className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
                      value={codeForm.courseId}
                      onChange={event => setCodeForm({ ...codeForm, courseId: event.target.value })}
                    >
                      <option value="">اختر الدورة</option>
                      {adminCourses.map(course => (
                        <option key={course.id} value={course.id}>{course.title}</option>
                      ))}
                    </select>
                  </div>
                )}

                <Input
                  type="number"
                  min={1}
                  label="عدد الكروت"
                  value={codeForm.count}
                  onChange={event => setCodeForm({ ...codeForm, count: Number(event.target.value) })}
                />
                <Input
                  type="number"
                  min={0}
                  label="قيمة الكرت (د.ع)"
                  value={codeForm.faceValue}
                  onChange={event => setCodeForm({ ...codeForm, faceValue: Number(event.target.value) })}
                />
                {codeForm.kind === 'plan' && (
                  <Input
                    type="number"
                    min={1}
                    label="مدة مخصّصة بالأيام (اختياري)"
                    value={codeForm.durationDays}
                    onChange={event => setCodeForm({ ...codeForm, durationDays: event.target.value })}
                  />
                )}
                <Input
                  type="date"
                  label="ينتهي في (اختياري)"
                  value={codeForm.expiresAt}
                  onChange={event => setCodeForm({ ...codeForm, expiresAt: event.target.value })}
                />
                <div className="flex items-end">
                  <Button onClick={handleGenerateCodes} loading={busyPlan === 'codes'} className="w-full">
                    توليد الكروت
                  </Button>
                </div>
              </div>

              {generatedBatch && (
                <div className="border border-emerald-200 bg-emerald-50 rounded-lg p-3 mb-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                    <span className="text-xs font-bold text-emerald-800">
                      تم توليد {generatedBatch.codes.length} كوداً في الدفعة {generatedBatch.batch_label} — تظهر مرة واحدة فقط، احفظها الآن
                    </span>
                    <Button size="sm" variant="secondary" onClick={handleCopyCodes}>
                      <Copy className="w-4 h-4" />
                      نسخ
                    </Button>
                  </div>
                  <pre className="text-[11px] font-mono whitespace-pre-wrap max-h-40 overflow-auto bg-pure/70 rounded p-2">
                    {generatedBatch.codes.join('\n')}
                  </pre>
                </div>
              )}

              <h3 className="text-sm font-semibold text-royal-deep mb-2">الكروت المولّدة</h3>
              {activationCodes.length === 0 ? (
                <p className="text-sm text-muted">لم يتم توليد أي كرت بعد.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead className="bg-ivory text-royal-deep/70">
                      <tr>
                        <th className="text-right px-3 py-2">#</th>
                        <th className="text-right px-3 py-2">الرمز</th>
                        <th className="text-right px-3 py-2">النوع</th>
                        <th className="text-right px-3 py-2">الدفعة</th>
                        <th className="text-right px-3 py-2">الاستخدام</th>
                        <th className="text-right px-3 py-2">الحالة</th>
                        <th className="text-right px-3 py-2">ينتهي</th>
                        <th className="text-right px-3 py-2">إجراء</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-royal-deep/10">
                      {activationCodes.slice(0, 50).map(code => (
                        <tr key={code.id}>
                          <td className="px-3 py-2 text-royal-deep">{code.id}</td>
                          <td className="px-3 py-2 font-mono text-royal-deep">••••-{code.code_last4}</td>
                          <td className="px-3 py-2 text-royal-deep/70">{code.kind === 'plan' ? 'خطة' : 'دورة'}</td>
                          <td className="px-3 py-2 text-xs text-royal-deep/70">{code.batch_label || '—'}</td>
                          <td className="px-3 py-2 text-royal-deep/70">{code.used_count}/{code.max_uses}</td>
                          <td className="px-3 py-2">
                            <Badge variant={code.status === 'active' ? 'success' : code.status === 'exhausted' ? 'info' : 'danger'}>
                              {code.status === 'active' ? 'فعال' : code.status === 'exhausted' ? 'مستنفد' : 'معطّل'}
                            </Badge>
                          </td>
                          <td className="px-3 py-2 text-royal-deep/70">{formatDate(code.expires_at)}</td>
                          <td className="px-3 py-2">
                            {code.status === 'active' && (
                              <Button
                                size="sm"
                                variant="danger"
                                loading={busyPlan === `code-${code.id}`}
                                onClick={() => handleDisableCode(code)}
                              >
                                تعطيل
                              </Button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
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
