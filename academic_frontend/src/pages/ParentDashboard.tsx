import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AppHeader } from '../components/AppHeader';
import { Button } from '../components/Button';
import { Card, CardContent } from '../components/Card';
import { Badge } from '../components/Badge';
import { useAuth } from '../context/AuthContext';
import { parentsApi } from '../services/api';
import type { ParentOverview } from '../types/parent';
import { Clock, GraduationCap, TrendingUp, UserPlus, Users } from 'lucide-react';
import toast from 'react-hot-toast';

const RELATIONSHIP_OPTIONS = [
  { value: 'guardian', label: 'ولي أمر' },
  { value: 'mother', label: 'أم' },
  { value: 'father', label: 'أب' },
  { value: 'brother', label: 'أخ' },
  { value: 'uncle', label: 'عم / خال' },
];

function formatMinutes(seconds: number): string {
  return `${Math.round(seconds / 60)}`;
}

function formatDate(value: string | null): string {
  if (!value) return 'لا يوجد نشاط';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return 'لا يوجد نشاط';
  return parsed.toLocaleString('ar-EG', { dateStyle: 'medium', timeStyle: 'short' });
}

export function ParentDashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [overview, setOverview] = useState<ParentOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [studentId, setStudentId] = useState('');
  const [relationship, setRelationship] = useState('guardian');
  const [submitting, setSubmitting] = useState(false);
  const [busyChildId, setBusyChildId] = useState<number | null>(null);

  const loadOverview = useCallback(async () => {
    try {
      setLoading(true);
      setOverview(await parentsApi.getOverview());
    } catch {
      toast.error('فشل في تحميل تقرير الأبناء');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const handleLink = async (event: React.FormEvent) => {
    event.preventDefault();
    const parsedId = Number(studentId.trim());
    if (!Number.isInteger(parsedId) || parsedId <= 0) {
      toast.error('أدخل رقم الطالب الصحيح');
      return;
    }
    try {
      setSubmitting(true);
      const link = await parentsApi.requestLink(parsedId, relationship);
      setStudentId('');
      if (link.status === 'active') {
        toast.success('تم ربط الطالب');
        await loadOverview();
      } else {
        toast.success('تم إرسال الطلب، بانتظار موافقة الطالب');
      }
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر إرسال طلب الربط');
    } finally {
      setSubmitting(false);
    }
  };

  const handlePrint = async (childId: number) => {
    try {
      setBusyChildId(childId);
      const page = await parentsApi.printChildReport(childId);
      const printWindow = window.open('', '_blank');
      if (!printWindow) {
        toast.error('يرجى السماح بالنوافذ المنبثقة لعرض التقرير');
        return;
      }
      printWindow.document.open();
      printWindow.document.write(page);
      printWindow.document.close();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر فتح التقرير');
    } finally {
      setBusyChildId(null);
    }
  };

  const handleCsv = async (childId: number) => {
    try {
      setBusyChildId(childId);
      const blob = await parentsApi.downloadChildReportCsv(childId);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `student-${childId}-report.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر تنزيل الملف');
    } finally {
      setBusyChildId(null);
    }
  };

  if (user && user.role !== 'parent' && user.role !== 'admin') {
    return (
      <div className="min-h-screen bg-ivory">
        <AppHeader />
        <main className="max-w-3xl mx-auto px-4 py-16">
          <Card>
            <CardContent className="text-center">
              <h2 className="text-lg font-semibold text-royal-deep mb-2">هذه الصفحة مخصصة لولي الأمر</h2>
              <p className="text-muted mb-4">
                سجّل الدخول بحساب ولي أمر لمتابعة تقدّم الأبناء.
              </p>
              <Button onClick={() => navigate('/')}>العودة للوحة التحكم</Button>
            </CardContent>
          </Card>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen">
      <AppHeader active="children" />

      <main className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10">
        <section className="rounded-3xl royal-academic-grid text-pure p-4 sm:p-5 shadow-royal-hero border border-gold/40 mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="px-2.5 py-0.5 rounded-full bg-gold/20 border border-gold/50 text-gold-light text-[10px] font-extrabold">
              بوابة ولي الأمر
            </span>
            <h1 className="text-lg sm:text-xl font-black font-display mt-2">تقارير الأبناء ومتابعة التقدم</h1>
            <p className="text-[11px] text-blue-200 mt-1">تابع تقدّم أبنائك في الدورات واطبع التقارير المفصلة.</p>
          </div>
          <Button variant="secondary" size="sm" className="!bg-pure/10 !text-pure !border-pure/25" onClick={loadOverview} loading={loading}>
            تحديث
          </Button>
        </section>

        {/* Stats */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-royal-tint flex items-center justify-center">
                  <Users className="w-5 h-5 text-royal" />
                </div>
                <div>
                  <p className="text-2xl font-bold text-royal-deep">{overview?.children_count ?? 0}</p>
                  <p className="text-sm text-muted">عدد الأبناء</p>
                </div>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-gold-champagne flex items-center justify-center">
                  <GraduationCap className="w-5 h-5 text-gold-dark" />
                </div>
                <div>
                  <p className="text-2xl font-bold text-royal-deep">{overview?.total_courses ?? 0}</p>
                  <p className="text-sm text-muted">دورات مسجلة</p>
                </div>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-emerald-50 flex items-center justify-center">
                  <TrendingUp className="w-5 h-5 text-emerald-700" />
                </div>
                <div>
                  <p className="text-2xl font-bold text-royal-deep">{overview?.average_progress ?? 0}%</p>
                  <p className="text-sm text-muted">متوسط التقدم</p>
                </div>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-lg bg-gold-champagne flex items-center justify-center">
                  <Clock className="w-5 h-5 text-gold-dark" />
                </div>
                <div>
                  <p className="text-2xl font-bold text-royal-deep">
                    {formatMinutes(overview?.total_watch_time_seconds ?? 0)}
                  </p>
                  <p className="text-sm text-muted">دقيقة مشاهدة</p>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Link a new child */}
        <Card className="mb-8">
          <CardContent>
            <div className="flex items-center gap-2 mb-4">
              <UserPlus className="w-5 h-5 text-royal" />
              <h3 className="font-semibold text-royal-deep">ربط طالب جديد</h3>
            </div>
            <form onSubmit={handleLink} className="grid gap-3 md:grid-cols-[1fr_1fr_auto] items-end">
              <label className="block">
                <span className="text-sm text-royal-deep/70">رقم حساب الطالب</span>
                <input
                  type="number"
                  min={1}
                  value={studentId}
                  onChange={(event) => setStudentId(event.target.value)}
                  placeholder="مثال: 12"
                  className="mt-1 w-full border border-royal-deep/15 rounded-xl px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
                />
              </label>
              <label className="block">
                <span className="text-sm text-royal-deep/70">صلة القرابة</span>
                <select
                  value={relationship}
                  onChange={(event) => setRelationship(event.target.value)}
                  className="mt-1 w-full border border-royal-deep/15 rounded-xl px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
                >
                  {RELATIONSHIP_OPTIONS.map(option => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </label>
              <Button type="submit" loading={submitting}>
                إرسال الطلب
              </Button>
            </form>
            <p className="text-xs text-muted mt-3">
              بعد إرسال الطلب يجب على الطالب قبول الربط من حسابه، وعندها يظهر تقريره هنا.
            </p>
          </CardContent>
        </Card>

        {/* Children list */}
        {loading ? (
          <div className="grid gap-4 md:grid-cols-2">
            {[1, 2].map(item => (
              <Card key={item} className="animate-pulse">
                <CardContent>
                  <div className="h-6 bg-royal-deep/10 rounded w-1/2 mb-4" />
                  <div className="h-3 bg-royal-deep/10 rounded w-full" />
                </CardContent>
              </Card>
            ))}
          </div>
        ) : !overview || overview.children.length === 0 ? (
          <Card className="text-center py-12">
            <CardContent>
              <div className="mx-auto w-16 h-16 rounded-full bg-ivoryWarm flex items-center justify-center mb-4">
                <Users className="w-8 h-8 text-muted" />
              </div>
              <h3 className="text-lg font-medium text-royal-deep mb-1">لا يوجد أبناء مرتبطون بعد</h3>
              <p className="text-muted">أرسل طلب ربط إلى حساب الطالب لعرض تقريره هنا.</p>
            </CardContent>
          </Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {overview.children.map(child => (
              <Card key={child.link_id} variant="elevated">
                <CardContent>
                  <div className="flex items-start justify-between mb-3">
                    <div>
                      <h3 className="font-semibold text-royal-deep">
                        {child.student?.full_name || child.student?.username}
                      </h3>
                      <p className="text-xs text-muted">
                        {child.student?.username} • {child.relationship}
                      </p>
                    </div>
                    <Badge variant={child.average_progress >= 50 ? 'success' : 'warning'}>
                      {child.average_progress}%
                    </Badge>
                  </div>

                  <div className="h-2 w-full rounded-full bg-ivoryWarm mb-3">
                    <div
                      className="h-2 rounded-full bg-royal"
                      style={{ width: `${child.average_progress}%` }}
                    />
                  </div>

                  <div className="grid grid-cols-3 gap-2 text-center text-xs text-royal-deep/70 mb-3">
                    <div className="rounded-lg bg-ivory py-2">
                      <div className="text-base font-bold text-royal-deep">{child.total_courses}</div>
                      دورات
                    </div>
                    <div className="rounded-lg bg-ivory py-2">
                      <div className="text-base font-bold text-royal-deep">
                        {child.completed_courses}
                      </div>
                      مكتملة
                    </div>
                    <div className="rounded-lg bg-ivory py-2">
                      <div className="text-base font-bold text-royal-deep">
                        {formatMinutes(child.total_watch_time_seconds)}
                      </div>
                      دقيقة
                    </div>
                  </div>

                  <p className="text-xs text-muted mb-4">
                    آخر نشاط: {formatDate(child.last_activity_at)}
                  </p>

                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      className="flex-1 min-w-[110px]"
                      onClick={() => navigate(`/parent/children/${child.student.id}/report`)}
                    >
                      عرض التقرير
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      className="flex-1 min-w-[90px]"
                      loading={busyChildId === child.student.id}
                      onClick={() => handlePrint(child.student.id)}
                    >
                      طباعة / PDF
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="flex-1 min-w-[70px]"
                      loading={busyChildId === child.student.id}
                      onClick={() => handleCsv(child.student.id)}
                    >
                      CSV
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
