import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AppHeader } from '../components/AppHeader';
import { Button } from '../components/Button';
import { Card, CardContent } from '../components/Card';
import { Badge } from '../components/Badge';
import { useAuth } from '../context/AuthContext';
import { coursesApi } from '../services/api';
import { TeacherEarnings } from '../components/TeacherEarnings';
import type { CourseAnalytics, TeacherOverview } from '../types/course';
import { BookOpen, CheckCircle, Clock, GraduationCap, TrendingUp, Users } from 'lucide-react';
import toast from 'react-hot-toast';

function formatMinutes(seconds: number): string {
  return `${Math.round(seconds / 60)}`;
}

function formatDate(value: string | null): string {
  if (!value) return 'لا يوجد نشاط';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return 'لا يوجد نشاط';
  return parsed.toLocaleString('ar-EG', { dateStyle: 'medium', timeStyle: 'short' });
}

function progressVariant(value: number): 'success' | 'warning' | 'danger' {
  if (value >= 70) return 'success';
  if (value >= 30) return 'warning';
  return 'danger';
}

export function TeacherDashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [overview, setOverview] = useState<TeacherOverview | null>(null);
  const [selectedCourseId, setSelectedCourseId] = useState<number | null>(null);
  const [analytics, setAnalytics] = useState<CourseAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingStudents, setLoadingStudents] = useState(false);

  const loadOverview = useCallback(async () => {
    try {
      setLoading(true);
      const data = await coursesApi.getTeacherOverview();
      setOverview(data);
      if (data.courses.length > 0) {
        setSelectedCourseId(current => current ?? data.courses[0].course_id);
      }
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر تحميل إحصائيات المعلم');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    if (selectedCourseId === null) return;
    let cancelled = false;
    (async () => {
      try {
        setLoadingStudents(true);
        const data = await coursesApi.getCourseAnalytics(selectedCourseId);
        if (!cancelled) setAnalytics(data);
      } catch (error) {
        if (!cancelled) {
          setAnalytics(null);
          toast.error(error instanceof Error ? error.message : 'تعذر تحميل طلاب الدورة');
        }
      } finally {
        if (!cancelled) setLoadingStudents(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [selectedCourseId]);

  if (user && user.role !== 'teacher' && user.role !== 'admin') {
    return (
      <div className="min-h-screen">
        <AppHeader />
        <main className="max-w-3xl mx-auto px-4 py-16">
          <Card>
            <CardContent className="text-center">
              <h2 className="text-lg font-semibold text-royal-deep mb-2">هذه الصفحة مخصصة للمعلم</h2>
              <p className="text-muted mb-4">سجّل الدخول بحساب معلم لإدارة دوراتك وطلابك.</p>
              <Button onClick={() => navigate('/')}>العودة للوحة التحكم</Button>
            </CardContent>
          </Card>
        </main>
      </div>
    );
  }

  const statCards = [
    { label: 'دوراتي', value: overview?.total_courses ?? 0, icon: BookOpen, color: 'bg-royal-tint text-royal' },
    { label: 'الطلاب', value: overview?.total_students ?? 0, icon: Users, color: 'bg-gold-champagne text-gold-dark' },
    { label: 'متوسط التقدم', value: `${overview?.average_progress ?? 0}%`, icon: TrendingUp, color: 'bg-emerald-50 text-emerald-700' },
    { label: 'دقيقة مشاهدة', value: formatMinutes(overview?.total_watch_time_seconds ?? 0), icon: Clock, color: 'bg-royal-deep/10 text-royal-deep' },
  ];

  return (
    <div className="min-h-screen">
      <AppHeader active="teacher" />

      <main className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10">
        <section className="rounded-3xl royal-academic-grid text-pure p-4 sm:p-6 shadow-royal-hero border border-gold/40 mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="px-2.5 py-0.5 rounded-full bg-gold/20 border border-gold/50 text-gold-light text-[10px] font-extrabold">
              لوحة الأستاذ وإدارة المحتوى
            </span>
            <h1 className="text-lg sm:text-xl font-black font-display mt-2">إدارة المحاضرات وبنك الأسئلة</h1>
            <p className="text-[11px] text-blue-200 mt-1">
              مرحباً {overview?.teacher_name || user?.full_name || user?.username} — تابع تقدم طلابك لحظة بلحظة.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="secondary" size="sm" className="!bg-pure/10 !text-pure !border-pure/25" onClick={loadOverview} loading={loading}>
              تحديث
            </Button>
            <Button variant="gold" size="sm" onClick={() => navigate('/courses')}>
              إضافة دورة / محاضرة
            </Button>
          </div>
        </section>

        {/* Stats */}
        <div className="grid gap-4 md:grid-cols-4 mb-6">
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

        <div className="mb-6">
          <TeacherEarnings />
        </div>

        <div className="grid gap-6 lg:grid-cols-3">
          {/* Courses list */}
          <Card>
            <CardContent>
              <h3 className="font-semibold text-royal-deep mb-4">دوراتي</h3>
              {loading ? (
                <div className="space-y-2">
                  {[1, 2, 3].map(item => (
                    <div key={item} className="h-16 bg-ivoryWarm rounded-lg animate-pulse" />
                  ))}
                </div>
              ) : !overview || overview.courses.length === 0 ? (
                <p className="text-sm text-muted">لم تنشئ أي دورة بعد.</p>
              ) : (
                <div className="space-y-2">
                  {overview.courses.map(course => (
                    <button
                      key={course.course_id}
                      onClick={() => setSelectedCourseId(course.course_id)}
                      className={`w-full text-right p-3 rounded-lg border transition-colors ${
                        selectedCourseId === course.course_id
                          ? 'border-royal bg-royal-tint'
                          : 'border-royal-deep/10 hover:bg-ivory'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-royal-deep text-sm truncate">
                          {course.course_title}
                        </span>
                        <Badge variant={course.is_published ? 'success' : 'default'}>
                          {course.is_published ? 'منشورة' : 'مسودة'}
                        </Badge>
                      </div>
                      <div className="flex items-center gap-3 mt-2 text-xs text-muted">
                        <span>{course.total_enrollments} طالب</span>
                        <span>{course.total_lessons} درس</span>
                        <span className="font-semibold text-royal">
                          {course.average_progress}%
                        </span>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Students analytics */}
          <div className="lg:col-span-2">
            <Card>
              <CardContent>
                <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                  <h3 className="font-semibold text-royal-deep">
                    طلاب {analytics?.course_title || 'الدورة'}
                  </h3>
                  {analytics && (
                    <div className="flex items-center gap-3 text-xs text-muted">
                      <span className="flex items-center gap-1">
                        <CheckCircle className="w-4 h-4 text-green-600" />
                        {analytics.completed_enrollments} مكتمل
                      </span>
                      <span className="flex items-center gap-1">
                        <GraduationCap className="w-4 h-4 text-blue-600" />
                        {analytics.total_completed_lessons} درس مكتمل
                      </span>
                    </div>
                  )}
                </div>

                {loadingStudents ? (
                  <div className="space-y-2">
                    {[1, 2, 3].map(item => (
                      <div key={item} className="h-14 bg-ivoryWarm rounded-lg animate-pulse" />
                    ))}
                  </div>
                ) : !analytics || analytics.students.length === 0 ? (
                  <p className="text-sm text-muted">لا يوجد طلاب مسجلون في هذه الدورة بعد.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="text-muted border-b">
                          <th className="text-right py-2">الطالب</th>
                          <th className="text-right py-2">الحالة</th>
                          <th className="text-right py-2">التقدم</th>
                          <th className="text-right py-2">دروس</th>
                          <th className="text-right py-2">دقائق</th>
                          <th className="text-right py-2">آخر نشاط</th>
                        </tr>
                      </thead>
                      <tbody>
                        {analytics.students.map(student => (
                          <tr key={student.enrollment_id} className="border-b border-gray-50">
                            <td className="py-3">
                              <div className="font-medium text-royal-deep">
                                {student.full_name || student.username}
                              </div>
                              <div className="text-xs text-muted">{student.email}</div>
                            </td>
                            <td className="py-3">
                              <Badge variant={student.status === 'completed' ? 'success' : 'info'}>
                                {student.status === 'completed' ? 'مكتمل' : 'نشط'}
                              </Badge>
                            </td>
                            <td className="py-3">
                              <div className="flex items-center gap-2">
                                <div className="h-2 w-20 rounded-full bg-ivoryWarm">
                                  <div
                                    className="h-2 rounded-full bg-royal"
                                    style={{ width: `${student.progress_percent}%` }}
                                  />
                                </div>
                                <Badge variant={progressVariant(student.progress_percent)}>
                                  {student.progress_percent}%
                                </Badge>
                              </div>
                            </td>
                            <td className="py-3 text-royal-deep/70">
                              {student.completed_lessons} / {student.total_lessons}
                            </td>
                            <td className="py-3 text-royal-deep/70">
                              {formatMinutes(student.total_watch_time_seconds)}
                            </td>
                            <td className="py-3 text-xs text-royal-deep/70">
                              {formatDate(student.last_activity_at)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </main>
    </div>
  );
}
