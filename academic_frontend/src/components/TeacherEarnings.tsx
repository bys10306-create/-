import { useCallback, useEffect, useState } from 'react';
import { Badge } from './Badge';
import { Button } from './Button';
import { Card, CardContent } from './Card';
import { Input } from './Input';
import { marketplaceApi } from '../services/api';
import type { Earning, EarningsSummary, Payout } from '../types/marketplace';
import { formatMoney } from '../types/billing';
import { CheckCircle2, Clock, HandCoins, Wallet } from 'lucide-react';
import toast from 'react-hot-toast';

const EARNING_LABELS: Record<string, string> = {
  pending: 'قيد الحجز',
  available: 'متاح',
  reversed: 'مُسترجع',
};

const EARNING_VARIANTS: Record<string, 'success' | 'warning' | 'danger' | 'default'> = {
  pending: 'warning',
  available: 'success',
  reversed: 'danger',
};

const PAYOUT_LABELS: Record<string, string> = {
  requested: 'مطلوب',
  approved: 'معتمد',
  paid: 'مدفوع',
  rejected: 'مرفوض',
};

const PAYOUT_VARIANTS: Record<string, 'success' | 'warning' | 'danger' | 'info' | 'default'> = {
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

export function TeacherEarnings() {
  const [summary, setSummary] = useState<EarningsSummary | null>(null);
  const [earnings, setEarnings] = useState<Earning[]>([]);
  const [payouts, setPayouts] = useState<Payout[]>([]);
  const [amount, setAmount] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [summaryData, earningsData, payoutsData] = await Promise.all([
        marketplaceApi.earningsSummary(),
        marketplaceApi.earnings(),
        marketplaceApi.payouts(),
      ]);
      setSummary(summaryData);
      setEarnings(earningsData.slice(0, 10));
      setPayouts(payoutsData.slice(0, 10));
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر تحميل الأرباح');
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleRequest = async () => {
    const value = Number(amount);
    if (!Number.isFinite(value) || value <= 0) {
      toast.error('أدخل مبلغاً صحيحاً');
      return;
    }
    try {
      setBusy(true);
      await marketplaceApi.requestPayout(value);
      toast.success('تم إرسال طلب السحب للإدارة');
      setAmount('');
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر طلب السحب');
    } finally {
      setBusy(false);
    }
  };

  const currency = summary?.currency || 'IQD';
  const stats = [
    { label: 'الرصيد المتاح للسحب', value: summary?.balance ?? 0, icon: Wallet, color: 'bg-royal-tint text-royal' },
    { label: 'أرباح قيد الحجز', value: summary?.pending_total ?? 0, icon: Clock, color: 'bg-amber-50 text-amber-700' },
    { label: 'إجمالي صافي الأرباح', value: summary?.net_total ?? 0, icon: HandCoins, color: 'bg-emerald-50 text-emerald-700' },
    { label: 'تم سحبه سابقاً', value: summary?.paid_out_total ?? 0, icon: CheckCircle2, color: 'bg-royal-deep/10 text-royal-deep' },
  ];

  return (
    <Card>
      <CardContent>
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <h3 className="font-semibold text-royal-deep">أرباحي من بيع الدورات</h3>
          <Button size="sm" variant="secondary" onClick={load}>تحديث</Button>
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
          {stats.map(stat => {
            const Icon = stat.icon;
            return (
              <div key={stat.label} className="border border-royal-deep/10 rounded-lg p-3">
                <div className={`w-8 h-8 rounded-lg flex items-center justify-center mb-2 ${stat.color}`}>
                  <Icon className="w-4 h-4" />
                </div>
                <p className="text-lg font-black text-royal-deep">{formatMoney(stat.value, currency)}</p>
                <p className="text-[10px] text-muted">{stat.label}</p>
              </div>
            );
          })}
        </div>

        <div className="flex flex-wrap items-end gap-2 mb-5">
          <div className="w-44">
            <Input
              label="مبلغ السحب"
              type="number"
              min={1}
              placeholder="مثال: 25000"
              value={amount}
              onChange={event => setAmount(event.target.value)}
            />
          </div>
          <Button onClick={handleRequest} loading={busy}>
            طلب سحب
          </Button>
          <span className="text-[10px] text-muted">
            يُحوَّل المبلغ يدوياً بعد موافقة الإدارة.
          </span>
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <div>
            <h4 className="text-sm font-semibold text-royal-deep mb-2">آخر الأرباح</h4>
            {earnings.length === 0 ? (
              <p className="text-sm text-muted">لا توجد أرباح بعد. عندما يشتري طالب إحدى دوراتك ستظهر هنا.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="text-muted border-b">
                    <tr>
                      <th className="text-right py-2">الدورة</th>
                      <th className="text-right py-2">المبلغ</th>
                      <th className="text-right py-2">حصتي</th>
                      <th className="text-right py-2">الحالة</th>
                      <th className="text-right py-2">متاح في</th>
                    </tr>
                  </thead>
                  <tbody>
                    {earnings.map(earning => (
                      <tr key={earning.id} className="border-b border-gray-50">
                        <td className="py-2 text-royal-deep">#{earning.course_id ?? '—'}</td>
                        <td className="py-2 text-royal-deep/70">{formatMoney(earning.amount, currency)}</td>
                        <td className="py-2 font-bold text-royal-deep">{formatMoney(earning.net_amount, currency)}</td>
                        <td className="py-2">
                          <Badge variant={EARNING_VARIANTS[earning.status] || 'default'}>
                            {EARNING_LABELS[earning.status] || earning.status}
                          </Badge>
                        </td>
                        <td className="py-2 text-xs text-muted">{formatDate(earning.available_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div>
            <h4 className="text-sm font-semibold text-royal-deep mb-2">طلبات السحب</h4>
            {payouts.length === 0 ? (
              <p className="text-sm text-muted">لا توجد طلبات سحب بعد.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="text-muted border-b">
                    <tr>
                      <th className="text-right py-2">#</th>
                      <th className="text-right py-2">المبلغ</th>
                      <th className="text-right py-2">الحالة</th>
                      <th className="text-right py-2">التاريخ</th>
                    </tr>
                  </thead>
                  <tbody>
                    {payouts.map(payout => (
                      <tr key={payout.id} className="border-b border-gray-50">
                        <td className="py-2 text-royal-deep">{payout.id}</td>
                        <td className="py-2 font-bold text-royal-deep">{formatMoney(payout.amount, currency)}</td>
                        <td className="py-2">
                          <Badge variant={PAYOUT_VARIANTS[payout.status] || 'default'}>
                            {PAYOUT_LABELS[payout.status] || payout.status}
                          </Badge>
                        </td>
                        <td className="py-2 text-xs text-muted">{formatDate(payout.requested_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
