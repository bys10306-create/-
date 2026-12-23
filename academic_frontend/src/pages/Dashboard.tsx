import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { coursesApi, examPapersApi } from '../services/api';
import type { Course, Enrollment } from '../types/course';
import type { ExamPaper } from '../types/exam-paper';
import { AppHeader } from '../components/AppHeader';
import { Badge } from '../components/Badge';
import { Button } from '../components/Button';
import {
  Atom,
  Award,
  BadgeCheck,
  BarChart3,
  BookOpen,
  BrainCircuit,
  CheckCircle2,
  ChevronLeft,
  Clock,
  Cpu,
  DoorOpen,
  FileText,
  Flame,
  FlaskConical,
  GraduationCap,
  Languages,
  Microscope,
  PlayCircle,
  Radio,
  Sigma,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import toast from 'react-hot-toast';

const STATUS_LABELS: Record<string, string> = {
  uploaded: 'مُرفَع',
  processing: 'قيد المعالجة',
  completed: 'مكتمل',
  failed: 'فشل',
};

const STATUS_VARIANTS: Record<string, 'default' | 'success' | 'warning' | 'danger' | 'info'> = {
  uploaded: 'info',
  processing: 'warning',
  completed: 'success',
  failed: 'danger',
};

const LEVEL_LABELS: Record<string, string> = {
  beginner: 'مبتدئ',
  intermediate: 'متوسط',
  advanced: 'متقدم',
};

type FilterKey = 'all' | 'science' | 'intensive' | 'ministerial' | 'live';

const FILTERS: { key: FilterKey; label: string }[] = [
  { key: 'all', label: 'الكل' },
  { key: 'science', label: 'المواد العلمية' },
  { key: 'intensive', label: 'المراجعات المركزة' },
  { key: 'ministerial', label: 'الوزاريات' },
  { key: 'live', label: 'البث المباشر' },
];

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function courseCategory(course: Course): FilterKey {
  const hay = `${course.title} ${course.category || ''} ${course.description || ''}`;
  if (/مراجع|مركزة|مكثف/.test(hay)) return 'intensive';
  if (/وزاري|وزاريات/.test(hay)) return 'ministerial';
  if (/رياض|فيزياء|كيم|أحياء|احياء|علمي|أحياء/.test(hay)) return 'science';
  return 'all';
}

function courseIcon(course: Course) {
  const hay = `${course.title} ${course.category || ''}`;
  if (/رياض|حساب|تفاضل/.test(hay)) return Sigma;
  if (/فيزياء/.test(hay)) return Atom;
  if (/كيم/.test(hay)) return FlaskConical;
  if (/إنجليز|انجليز|لغ/.test(hay)) return Languages;
  if (/حاسوب|برمج/.test(hay)) return Cpu;
  return BookOpen;
}

export function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [papers, setPapers] = useState<ExamPaper[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [progress, setProgress] = useState<Record<number, Enrollment | null>>({});
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<FilterKey>('all');

  useEffect(() => {
    let cancelled = false;

    (async () => {
      try {
        setLoading(true);
        const [papersData, coursesData] = await Promise.all([
          examPapersApi.list(),
          coursesApi.list(),
        ]);
        if (cancelled) return;

        setPapers(papersData);
        setCourses(coursesData);

        const isTeacher = user?.role === 'teacher' || user?.role === 'admin';
        if (!isTeacher) {
          const entries = await Promise.all(
            coursesData.slice(0, 9).map(async course => {
              try {
                const enrollment = await coursesApi.getMyProgress(course.id);
                return [course.id, enrollment] as const;
              } catch {
                return [course.id, null] as const;
              }
            }),
          );
          if (!cancelled) setProgress(Object.fromEntries(entries));
        }
      } catch (error) {
        if (!cancelled) {
          toast.error(error instanceof Error ? error.message : 'تعذر تحميل لوحة التحكم');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [user?.role]);

  const stats = useMemo(() => {
    const completedPapers = papers.filter(paper => paper.status === 'completed').length;
    const processingPapers = papers.filter(paper => paper.status === 'processing').length;
    const enrollments = Object.values(progress).filter((item): item is Enrollment => Boolean(item));
    const completedLessons = enrollments.reduce((sum, item) => sum + item.completed_lessons, 0);
    const totalLessons = enrollments.reduce((sum, item) => sum + item.total_lessons, 0);
    const averageProgress = enrollments.length
      ? Math.round(enrollments.reduce((sum, item) => sum + item.progress_percent, 0) / enrollments.length)
      : 0;
    const papersPercent = papers.length ? Math.round((completedPapers / papers.length) * 100) : 0;
    const ring = enrollments.length ? averageProgress : papersPercent;

    const activityDays = new Set<string>();
    [...papers.map(paper => paper.created_at), ...courses.map(course => course.updated_at || course.created_at)]
      .filter(Boolean)
      .forEach(value => {
        const date = new Date(value as string);
        if (!Number.isNaN(date.getTime()) && Date.now() - date.getTime() < 7 * 24 * 60 * 60 * 1000) {
          activityDays.add(date.toDateString());
        }
      });

    const lastEnrollment = enrollments
      .filter(item => item.progress_percent < 100)
      .sort((a, b) => (a.last_activity_at < b.last_activity_at ? 1 : -1))[0];
    const lastCourseId = lastEnrollment?.course_id
      ?? enrollments[0]?.course_id
      ?? courses.find(course => course.is_published)?.id
      ?? courses[0]?.id
      ?? null;

    return {
      completedPapers,
      processingPapers,
      enrollments,
      completedLessons,
      totalLessons,
      averageProgress,
      ring,
      activityDays: activityDays.size,
      lastCourseId,
      lastCourse: courses.find(course => course.id === lastCourseId) || null,
    };
  }, [papers, courses, progress]);

  const visibleCourses = useMemo(() => {
    if (filter === 'all') return courses;
    if (filter === 'live') return [];
    return courses.filter(course => courseCategory(course) === filter);
  }, [courses, filter]);

  const sortedPapers = useMemo(
    () => [...papers].sort((a, b) => (a.created_at < b.created_at ? 1 : -1)),
    [papers],
  );

  const firstName = (user?.full_name || user?.username || 'طالبنا العزيز').split(' ')[0];
  const isTeacher = user?.role === 'teacher' || user?.role === 'admin';
  const weeklyTotal = stats.totalLessons || papers.length || 0;
  const weeklyDone = stats.totalLessons ? stats.completedLessons : stats.completedPapers;

  return (
    <div className="min-h-screen">
      <AppHeader active="home" />

      <main className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10 space-y-4">
        {/* Hero */}
        <section className="rounded-3xl royal-academic-grid text-pure p-4 sm:p-6 shadow-royal-hero border border-gold/40 relative overflow-hidden">
          <div className="absolute -top-16 -left-10 w-40 h-40 rounded-full bg-gold/10 blur-2xl" />
          <div className="relative flex items-start justify-between gap-4">
            <div className="space-y-2 flex-1 min-w-0">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-gold/20 border border-gold/60 text-gold-light text-[10px] font-extrabold">
                  <Flame className="w-3 h-3 text-gold fill-gold" />
                  <span>نشاطك هذا الأسبوع: {stats.activityDays} أيام</span>
                </span>
                <span className="px-2 py-0.5 rounded-full bg-royal-light/30 text-blue-200 text-[9px] font-bold">
                  {isTeacher ? 'لوحة المعلم' : 'السادس العلمي'}
                </span>
              </div>

              <div>
                <p className="text-[10px] font-bold text-gold-light">أهلاً {firstName} 👋</p>
                <h1 className="text-base sm:text-xl font-black font-display leading-snug mt-0.5">
                  مسار المراجعة المركزة والامتحانات الوزارية
                </h1>
              </div>

              <div className="flex items-center gap-2 pt-0.5">
                <span className="text-[10px] text-blue-200">الفصل الحالي:</span>
                <span className="px-2 py-0.5 rounded-md bg-pure/10 border border-pure/15 text-[10px] font-bold">
                  منهج 2026 — 2027
                </span>
              </div>
            </div>

            {/* Progress ring */}
            <div className="relative w-16 h-16 sm:w-20 sm:h-20 flex items-center justify-center shrink-0">
              <svg className="w-full h-full -rotate-90" viewBox="0 0 56 56">
                <circle cx="28" cy="28" r="22" stroke="#1E3A8A" strokeWidth="4.5" fill="none" />
                <circle
                  cx="28"
                  cy="28"
                  r="22"
                  stroke="#C59B27"
                  strokeWidth="4.5"
                  strokeDasharray="138"
                  strokeDashoffset={138 - (138 * Math.min(100, stats.ring)) / 100}
                  strokeLinecap="round"
                  fill="none"
                />
              </svg>
              <span className="text-[11px] sm:text-xs font-black text-gold-light absolute">{stats.ring}%</span>
            </div>
          </div>

          <div className="relative pt-3 flex flex-col sm:flex-row sm:items-end justify-between gap-3">
            <div className="flex-1 space-y-1">
              <div className="flex justify-between text-[10px] text-blue-200">
                <span>{stats.totalLessons ? 'الهدف الأسبوعي (دروس)' : 'إنجاز الملازم الذكية'}</span>
                <span className="font-bold text-gold-light">{weeklyDone} / {weeklyTotal}</span>
              </div>
              <div className="w-full h-1.5 rounded-full bg-royal/60 overflow-hidden">
                <div
                  className="h-full bg-gradient-to-l from-gold-light to-gold rounded-full transition-all"
                  style={{ width: `${weeklyTotal ? Math.min(100, Math.round((weeklyDone / weeklyTotal) * 100)) : 0}%` }}
                />
              </div>
            </div>

            <div className="flex items-center gap-2">
              {isTeacher && (
                <Button variant="secondary" size="sm" onClick={() => navigate('/teacher')} className="!bg-pure/10 !text-pure !border-pure/25">
                  <BarChart3 className="w-4 h-4" />
                  لوحة الأستاذ
                </Button>
              )}
              <Button
                variant="gold"
                size="sm"
                onClick={() => {
                  if (stats.lastCourseId) navigate(`/courses/${stats.lastCourseId}`);
                  else navigate('/courses');
                }}
              >
                <PlayCircle className="w-4 h-4" />
                {stats.lastCourse ? 'متابعة آخر درس' : 'استكشف الدورات'}
              </Button>
            </div>
          </div>
        </section>

        {/* Live banner */}
        <button
          onClick={() => navigate('/features')}
          className="w-full text-right p-3 rounded-2xl bg-pure border-gold-accent shadow-card-clean flex items-center justify-between hover:bg-gold-champagne/30 transition"
        >
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-royal-tint text-royal flex items-center justify-center relative shrink-0">
              <Radio className="w-4 h-4" />
              <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-red-500 animate-ping" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5 flex-wrap">
                <span className="text-xs font-extrabold text-royal-deep">بث مباشر تفاعلي + سبورة ذكية</span>
                <span className="px-1.5 py-0.5 rounded bg-royal-deep text-gold-light text-[8px] font-bold">
                  قريباً
                </span>
              </div>
              <p className="text-[10px] text-muted truncate">
                مراجعة شاملة للأسئلة الوزارية · جاهز للربط عبر WebRTC
              </p>
            </div>
          </div>
          <ChevronLeft className="w-4 h-4 text-gold-dark shrink-0" />
        </button>

        {/* Quick stats */}
        <div className="grid grid-cols-3 gap-2.5">
          {[
            { label: 'الملازم', value: papers.length, icon: FileText, tone: 'bg-royal-tint text-royal' },
            { label: 'الدورات', value: courses.length, icon: GraduationCap, tone: 'bg-gold-champagne text-gold-dark' },
            {
              label: stats.totalLessons ? 'دروس مكتملة' : 'ملازم مكتملة',
              value: stats.totalLessons ? stats.completedLessons : stats.completedPapers,
              icon: CheckCircle2,
              tone: 'bg-emerald-50 text-emerald-700',
            },
          ].map(item => {
            const Icon = item.icon;
            return (
              <div key={item.label} className="bg-pure rounded-2xl border border-royal-deep/10 shadow-card-clean p-3 flex items-center gap-2.5">
                <div className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 ${item.tone}`}>
                  <Icon className="w-4 h-4" />
                </div>
                <div className="min-w-0">
                  <div className="text-base font-black text-royal-deep leading-none">{item.value}</div>
                  <div className="text-[9px] text-muted font-bold mt-1 truncate">{item.label}</div>
                </div>
              </div>
            );
          })}
        </div>

        {/* Filter tabs */}
        <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar py-0.5">
          {FILTERS.map(item => (
            <button
              key={item.key}
              onClick={() => setFilter(item.key)}
              className={`px-3.5 py-1.5 rounded-full text-[11px] font-bold whitespace-nowrap transition ${
                filter === item.key
                  ? 'bg-royal-deep text-pure shadow-sm'
                  : 'bg-pure border border-royal-deep/10 text-muted hover:text-royal-deep hover:border-gold'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        {/* Courses */}
        <div className="flex items-center justify-between px-0.5">
          <h2 className="text-sm font-black text-royal-deep font-display">
            المواد والوحدات الدراسية
          </h2>
          <button onClick={() => navigate('/courses')} className="text-[10px] font-bold text-gold-dark hover:underline">
            عرض الكل ←
          </button>
        </div>

        {loading ? (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {[1, 2, 3].map(i => (
              <div key={i} className="bg-pure rounded-3xl border border-royal-deep/10 p-4 space-y-3">
                <div className="h-3 w-2/3 rounded-full wireframe-bar-light" />
                <div className="h-3 w-1/2 rounded-full wireframe-bar-light" />
                <div className="h-2 w-full rounded-full wireframe-bar-light" />
              </div>
            ))}
          </div>
        ) : filter === 'live' ? (
          <div className="bg-pure rounded-3xl border border-dashed-hook p-6 text-center space-y-2">
            <Radio className="w-8 h-8 mx-auto text-royal" />
            <h3 className="text-sm font-black text-royal-deep">لا يوجد بث مباشر الآن</h3>
            <p className="text-xs text-muted">سيظهر هنا البث التفاعلي القادم فور اعتماد جدول المحاضرات المباشرة.</p>
            <Button size="sm" variant="secondary" onClick={() => navigate('/features')}>
              <Sparkles className="w-4 h-4" />
              خريطة الميزات البرمجية
            </Button>
          </div>
        ) : visibleCourses.length === 0 ? (
          <div className="bg-pure rounded-3xl border border-royal-deep/10 p-8 text-center space-y-3">
            <BookOpen className="w-10 h-10 mx-auto text-royal/40" />
            <h3 className="text-sm font-black text-royal-deep">لا توجد دورات بعد</h3>
            <p className="text-xs text-muted">
              {isTeacher ? 'أنشئ أول دورة وابدأ بنشر محاضراتك للطلاب.' : 'ابدأ بالملازم الذكية ريثما تُنشر الدورات.'}
            </p>
            <div className="flex items-center justify-center gap-2">
              <Button size="sm" onClick={() => navigate(isTeacher ? '/courses' : '/papers')}>
                {isTeacher ? 'إنشاء دورة' : 'تصفح الملازم'}
              </Button>
              <Button size="sm" variant="secondary" onClick={() => navigate('/features')}>
                الميزات
              </Button>
            </div>
          </div>
        ) : (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {visibleCourses.slice(0, 9).map((course, index) => {
              const enrollment = progress[course.id];
              const Icon = courseIcon(course);
              const dark = index % 2 === 0;
              return (
                <article
                  key={course.id}
                  onClick={() => navigate(`/courses/${course.id}`)}
                  className="cursor-pointer bg-pure rounded-3xl shadow-card-clean border border-royal-deep/10 overflow-hidden hover:border-gold transition"
                >
                  <div className={`px-4 py-2.5 text-pure flex items-center justify-between ${dark ? 'bg-royal-deep' : 'bg-royal'}`}>
                    <div className="flex items-center gap-2 min-w-0">
                      <span className={`w-2 h-2 rounded-full shrink-0 ${dark ? 'bg-gold' : 'bg-gold-light'}`} />
                      <span className="text-xs font-extrabold font-display truncate">{course.title}</span>
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-gold/20 border border-gold/50 text-gold-light text-[9px] font-bold shrink-0">
                      {course.price === 0 ? 'مجاني' : `${course.price} د.ع`}
                    </span>
                  </div>

                  <div className="p-3.5 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="space-y-1 min-w-0 flex-1">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          {course.category && <Badge variant="royal" size="sm">{course.category}</Badge>}
                          <span className="text-[9px] font-bold text-muted">
                            {LEVEL_LABELS[course.level || ''] || course.level || 'عام'}
                          </span>
                          {!course.is_published && <Badge variant="warning" size="sm">مسودة</Badge>}
                        </div>
                        <p className="text-[10px] text-muted line-clamp-2 leading-relaxed pt-0.5">
                          {course.description || 'دورة تعليمية متكاملة مع دروس وفيديوهات وملخصات.'}
                        </p>
                      </div>
                      <div className={`w-10 h-10 rounded-2xl flex items-center justify-center shrink-0 ${dark ? 'bg-royal-tint text-royal' : 'bg-gold-champagne text-gold-dark'}`}>
                        <Icon className="w-5 h-5" />
                      </div>
                    </div>

                    <div className="space-y-1">
                      <div className="flex justify-between text-[10px]">
                        <span className="text-muted flex items-center gap-1">
                          <Clock className="w-3 h-3" />
                          {course.lessons?.length || 0} درس
                        </span>
                        <span className="font-extrabold text-royal-deep">
                          {enrollment ? `${enrollment.progress_percent}%` : 'لم تبدأ بعد'}
                        </span>
                      </div>
                      <div className="w-full h-1.5 rounded-full bg-ivoryWarm overflow-hidden">
                        <div
                          className="h-full bg-royal rounded-full transition-all"
                          style={{ width: `${enrollment?.progress_percent || 0}%` }}
                        />
                      </div>
                    </div>

                    <div className="pt-2 border-t border-ivoryWarm flex items-center justify-between">
                      <span className="text-[9px] font-bold text-gold-dark flex items-center gap-1">
                        <BadgeCheck className="w-3 h-3" />
                        {course.is_published ? 'منهج معتمد' : 'قيد الإعداد'}
                      </span>
                      <span className="px-2.5 py-1 rounded-xl bg-gold-champagne border border-gold/40 text-gold-dark text-[10px] font-extrabold">
                        دخول القاعة ←
                      </span>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}

        {/* Latest papers */}
        <div className="flex items-center justify-between px-0.5 pt-1">
          <h2 className="text-sm font-black text-royal-deep font-display flex items-center gap-1.5">
            <Sparkles className="w-4 h-4 text-gold-dark" />
            ملازمي الذكية
          </h2>
          <div className="flex items-center gap-2">
            <Badge variant="gold" size="sm">
              {stats.processingPapers ? `${stats.processingPapers} قيد المعالجة` : `${papers.length} ملزمة`}
            </Badge>
            <button onClick={() => navigate('/papers')} className="text-[10px] font-bold text-gold-dark hover:underline">
              كل الملازم ←
            </button>
          </div>
        </div>

        {loading ? (
          <div className="grid gap-3 md:grid-cols-3">
            {[1, 2, 3].map(i => (
              <div key={i} className="bg-pure rounded-3xl border border-royal-deep/10 p-4 space-y-2">
                <div className="h-3 w-3/4 rounded-full wireframe-bar-light" />
                <div className="h-3 w-1/2 rounded-full wireframe-bar-light" />
              </div>
            ))}
          </div>
        ) : sortedPapers.length === 0 ? (
          <button
            onClick={() => navigate('/papers')}
            className="w-full rounded-3xl border border-dashed-hook bg-royal-tint/40 p-6 text-center space-y-2 hover:bg-royal-tint/60 transition"
          >
            <FileText className="w-8 h-8 mx-auto text-royal" />
            <div className="text-sm font-black text-royal-deep">ارفع أول ملزمة ذكية</div>
            <p className="text-[11px] text-muted">حوّل PDF أو DOC إلى ملخصات وخرائط ذهنية واختبارات وبطاقات حفظ.</p>
          </button>
        ) : (
          <div className="grid gap-3 md:grid-cols-3">
            {sortedPapers.slice(0, 3).map(paper => (
              <button
                key={paper.id}
                onClick={() => navigate(`/papers/${paper.id}`)}
                className="text-right bg-pure rounded-3xl border border-royal-deep/10 shadow-card-clean p-3.5 hover:border-gold transition space-y-2"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="w-8 h-8 rounded-xl bg-royal-tint text-royal flex items-center justify-center shrink-0">
                      <FileText className="w-4 h-4" />
                    </span>
                    <div className="min-w-0">
                      <div className="text-[11px] font-extrabold text-royal-deep truncate">{paper.title}</div>
                      <div className="text-[9px] text-muted truncate">{paper.file_name}</div>
                    </div>
                  </div>
                  <Badge variant={STATUS_VARIANTS[paper.status] || 'default'} size="sm" dot>
                    {STATUS_LABELS[paper.status] || paper.status}
                  </Badge>
                </div>
                <div className="flex items-center justify-between text-[9px] text-muted pt-1 border-t border-ivoryWarm">
                  <span>{formatFileSize(paper.file_size)}</span>
                  <span className="font-bold text-gold-dark">فتح المحتوى ←</span>
                </div>
              </button>
            ))}
          </div>
        )}

        {/* Quick feature shortcuts */}
        <div className="grid sm:grid-cols-2 gap-3">
          <button
            onClick={() => navigate('/exams')}
            className="text-right rounded-3xl bg-pure border border-royal-deep/10 shadow-card-clean p-4 flex items-center justify-between hover:border-gold transition"
          >
            <div className="flex items-center gap-3">
              <span className="w-10 h-10 rounded-2xl bg-gold-champagne text-gold-dark flex items-center justify-center">
                <BrainCircuit className="w-5 h-5" />
              </span>
              <span>
                <span className="block text-xs font-black text-royal-deep">بنك الوزاريات والاختبارات</span>
                <span className="block text-[10px] text-muted mt-0.5">تدرّب على أسئلة وزارية مع تصحيح فوري</span>
              </span>
            </div>
            <ChevronLeft className="w-4 h-4 text-gold-dark" />
          </button>

          <button
            onClick={() => navigate('/features')}
            className="text-right rounded-3xl bg-pure border border-royal-deep/10 shadow-card-clean p-4 flex items-center justify-between hover:border-gold transition"
          >
            <div className="flex items-center gap-3">
              <span className="w-10 h-10 rounded-2xl bg-royal-tint text-royal flex items-center justify-center">
                <Cpu className="w-5 h-5" />
              </span>
              <span>
                <span className="block text-xs font-black text-royal-deep">خريطة الميزات البرمجية</span>
                <span className="block text-[10px] text-muted mt-0.5">6 وحدات جاهزة للربط بالخلفية (API Hooks)</span>
              </span>
            </div>
            <ChevronLeft className="w-4 h-4 text-gold-dark" />
          </button>
        </div>

        {/* Interactive labs & games */}
        <div className="flex items-center justify-between px-0.5 pt-1">
          <h2 className="text-sm font-black text-royal-deep font-display flex items-center gap-1.5">
            <FlaskConical className="w-4 h-4 text-gold-dark" />
            المختبرات التفاعلية
          </h2>
          <Badge variant="gold" size="sm">تجريبي</Badge>
        </div>

        <div className="grid sm:grid-cols-2 gap-3">
          {[
            { title: 'مختبر الفيزياء التفاعلي', desc: '8 مختبرات حيّة: متسعات، حث، بصريات، حديث، نووي', href: '/apps/physics/index.html', Icon: Atom },
            { title: 'مختبر الكيمياء التفاعلي', desc: 'تحليلية، عضوية، حرارية، توازن، كهروكيميائية', href: '/apps/chemistry/index.html', Icon: FlaskConical },
            { title: 'مختبر الأحياء التفاعلي', desc: 'مخططات SVG ومحاكيات عمليات حيوية وتحديات', href: '/apps/biology/index.html', Icon: Microscope },
            { title: 'مرصد التفاضل', desc: 'تطبيقات التفاضل: مماس، معدلات مرتبطة، أمثلية', href: '/apps/calculus/index.html', Icon: Sigma },
            { title: 'أبواب المعرفة', desc: '518 سؤالاً للمراجعة السريعة عبر الأبواب', href: '/apps/doors/index.html', Icon: DoorOpen },
            { title: 'لعبة الفانوس الدراسية', desc: 'مغامرة مسائل الرياضيات والفيزياء', href: '/apps/lantern/index.html', Icon: Flame },
            { title: 'مانهوا الأدب الموحّدة', desc: 'حوّل النصوص الأدبية إلى لوحات مصورة دون خادم', href: '/apps/manhwa/index.html', Icon: BookOpen },
            { title: 'المانهوا الإنجليزية — The Swing', desc: 'حلقة أدبية إنجليزية بأصوات وترجمة وأسئلة تفاعلية', href: '/apps/swing/player/index.html', Icon: Languages },
          ].map(item => {
            const Icon = item.Icon;
            return (
              <a
                key={item.href}
                href={item.href}
                target="_blank"
                rel="noreferrer"
                className="text-right rounded-3xl bg-pure border border-royal-deep/10 shadow-card-clean p-4 flex items-center justify-between hover:border-gold transition"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <span className="w-10 h-10 rounded-2xl bg-gold-champagne text-gold-dark flex items-center justify-center shrink-0">
                    <Icon className="w-5 h-5" />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-xs font-black text-royal-deep">{item.title}</span>
                    <span className="block text-[10px] text-muted mt-0.5 truncate">{item.desc}</span>
                  </span>
                </div>
                <ChevronLeft className="w-4 h-4 text-gold-dark shrink-0" />
              </a>
            );
          })}
        </div>

        {/* Teacher CTA */}
        {isTeacher && (
          <button
            onClick={() => navigate('/teacher')}
            className="w-full text-right rounded-3xl royal-academic-grid border border-gold/40 p-4 flex items-center justify-between text-pure shadow-royal-hero"
          >
            <div className="flex items-center gap-3">
              <span className="w-10 h-10 rounded-2xl bg-pure/10 border border-gold/40 text-gold-light flex items-center justify-center">
                <TrendingUp className="w-5 h-5" />
              </span>
              <span>
                <span className="block text-xs font-black font-display">لوحة الأستاذ وإدارة المحتوى</span>
                <span className="block text-[10px] text-blue-200 mt-0.5">إحصائيات الطلاب وتقدمهم وبنك الأسئلة</span>
              </span>
            </div>
            <Award className="w-5 h-5 text-gold" />
          </button>
        )}
      </main>
    </div>
  );
}
