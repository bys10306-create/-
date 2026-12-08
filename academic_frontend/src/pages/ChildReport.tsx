import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { AppHeader } from '../components/AppHeader';
import { Button } from '../components/Button';
import { Card, CardContent } from '../components/Card';
import { Badge } from '../components/Badge';
import { parentsApi } from '../services/api';
import type { ChildReport } from '../types/parent';
import { ArrowRight, Clock, Download, GraduationCap, Printer, TrendingUp } from 'lucide-react';
import toast from 'react-hot-toast';

function formatMinutes(seconds: number): string {
  return `${Math.round(seconds / 60)}`;
}

function formatDate(value: string | null): string {
  if (!value) return '-';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return '-';
  return parsed.toLocaleString('ar-EG', { dateStyle: 'medium', timeStyle: 'short' });
}

export function ChildReportPage() {
  const { studentId } = useParams();
  const navigate = useNavigate();
  const [report, setReport] = useState<ChildReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const parsedStudentId = Number(studentId);

  const loadReport = useCallback(async () => {
    if (!Number.isInteger(parsedStudentId)) {
      setLoading(false);
      return;
    }
    try {
      setLoading(true);
      setReport(await parentsApi.getChildReport(parsedStudentId));
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر تحميل التقرير');
    } finally {
      setLoading(false);
    }
  }, [parsedStudentId]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  const handlePrint = async () => {
    try {
      setBusy(true);
      const page = await parentsApi.printChildReport(parsedStudentId);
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
      setBusy(false);
    }
  };

  const handleCsv = async () => {
    try {
      setBusy(true);
      const blob = await parentsApi.downloadChildReportCsv(parsedStudentId);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `student-${parsedStudentId}-report.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر تنزيل الملف');
    } finally {
      setBusy(false);
    }
  };

  const statCards = [
    { label: 'دورات مسجلة', value: report?.total_courses ?? 0, icon: GraduationCap, color: 'bg-royal-tint text-royal' },
    { label: 'دورات مكتملة', value: report?.completed_courses ?? 0, icon: TrendingUp, color: 'bg-emerald-50 text-emerald-700' },
    { label: 'دروس مكتملة', value: `${report?.total_completed_lessons ?? 0} / ${report?.total_lessons ?? 0}`, icon: GraduationCap, color: 'bg-gold-champagne text-gold-dark' },
    { label: 'دقيقة مشاهدة', value: formatMinutes(report?.total_watch_time_seconds ?? 0), icon: Clock, color: 'bg-royal-deep/10 text-royal-deep' },
  ];

  return (
    <div className="min-h-screen">
      <AppHeader active="children" />

      <main className="max-w-6xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10">
        <section className="rounded-3xl royal-academic-grid text-pure p-4 sm:p-5 shadow-royal-hero border border-gold/40 mb-4">
          <span className="px-2.5 py-0.5 rounded-full bg-gold/20 border border-gold/50 text-gold-light text-[10px] font-extrabold">
            تقرير ولي الأمر
          </span>
          <h1 className="text-lg sm:text-xl font-black font-display mt-2">
            تقرير: {report?.student?.full_name || report?.student?.username || '—'}
          </h1>
          <p className="text-[11px] text-blue-200 mt-1">
            {report
              ? `صلة القرابة: ${report.relationship} • صدر في ${formatDate(report.generated_at)}`
              : 'جاري التحميل...'}
          </p>
        </section>

        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <Button variant="secondary" size="sm" onClick={() => navigate('/parent')}>
            <ArrowRight className="w-4 h-4" />
            عودة للتقارير
          </Button>
          <div className="flex items-center gap-2">
            <Button onClick={handlePrint} loading={busy} disabled={!report} size="sm">
              <Printer className="w-4 h-4 ml-2" />
              طباعة / حفظ PDF
            </Button>
            <Button variant="secondary" onClick={handleCsv} loading={busy} disabled={!report} size="sm">
              <Download className="w-4 h-4 ml-2" />
              تنزيل CSV
            </Button>
          </div>
        </div>

        {loading ? (
          <div className="grid gap-4 md:grid-cols-4">
            {[1, 2, 3, 4].map(item => (
              <Card key={item} className="animate-pulse">
                <CardContent className="p-4">
                  <div className="h-8 bg-royal-deep/10 rounded w-1/2" />
                </CardContent>
              </Card>
            ))}
          </div>
        ) : !report ? (
          <Card className="text-center py-12">
            <CardContent>
              <p className="text-muted">لا يوجد تقرير متاح لهذا الطالب.</p>
            </CardContent>
          </Card>
        ) : (
          <>
            <div className="grid gap-4 md:grid-cols-4 mb-8">
              {statCards.map(card => {
                const Icon = card.icon;
                return (
                  <Card key={card.label}>
                    <CardContent className="p-4">
                      <div className="flex items-center gap-3">
                        <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${card.color}`}>
                          <Icon className="w-5 h-5" />
                        </div>
                        <div>
                          <p className="text-2xl font-bold text-royal-deep">{card.value}</p>
                          <p className="text-sm text-muted">{card.label}</p>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
            </div>

            <Card className="mb-8">
              <CardContent>
                <div className="flex items-center justify-between mb-2">
                  <h3 className="font-semibold text-royal-deep">متوسط التقدم العام</h3>
                  <span className="text-royal font-semibold">{report.average_progress}%</span>
                </div>
                <div className="h-3 w-full rounded-full bg-ivoryWarm">
                  <div
                    className="h-3 rounded-full bg-royal"
                    style={{ width: `${report.average_progress}%` }}
                  />
                </div>
                <p className="text-xs text-muted mt-3">
                  آخر نشاط للطالب: {formatDate(report.last_activity_at)}
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent>
                <h3 className="font-semibold text-royal-deep mb-4">تفاصيل الدورات</h3>
                {report.courses.length === 0 ? (
                  <p className="text-sm text-muted">الطالب غير مسجل في أي دورة بعد.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="text-muted border-b">
                          <th className="text-right py-2">الدورة</th>
                          <th className="text-right py-2">المادة</th>
                          <th className="text-right py-2">المعلم</th>
                          <th className="text-right py-2">الحالة</th>
                          <th className="text-right py-2">التقدم</th>
                          <th className="text-right py-2">دروس</th>
                          <th className="text-right py-2">دقائق</th>
                          <th className="text-right py-2">آخر نشاط</th>
                        </tr>
                      </thead>
                      <tbody>
                        {report.courses.map(course => (
                          <tr key={course.course_id} className="border-b border-royal-deep/5">
                            <td className="py-3 text-royal-deep">{course.course_title}</td>
                            <td className="py-3 text-royal-deep/70">{course.category || '-'}</td>
                            <td className="py-3 text-royal-deep/70">{course.instructor_name || '-'}</td>
                            <td className="py-3">
                              <Badge variant={course.status === 'completed' ? 'success' : 'info'}>
                                {course.status === 'completed' ? 'مكتمل' : 'نشط'}
                              </Badge>
                            </td>
                            <td className="py-3">
                              <div className="flex items-center gap-2">
                                <div className="h-2 w-20 rounded-full bg-ivoryWarm">
                                  <div
                                    className="h-2 rounded-full bg-royal"
                                    style={{ width: `${course.progress_percent}%` }}
                                  />
                                </div>
                                <span className="text-xs text-royal-deep/70">{course.progress_percent}%</span>
                              </div>
                            </td>
                            <td className="py-3 text-royal-deep/70">
                              {course.completed_lessons} / {course.total_lessons}
                            </td>
                            <td className="py-3 text-royal-deep/70">
                              {formatMinutes(course.total_watch_time_seconds)}
                            </td>
                            <td className="py-3 text-royal-deep/70 text-xs">{formatDate(course.last_activity_at)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>
          </>
        )}
      </main>
    </div>
  );
}
