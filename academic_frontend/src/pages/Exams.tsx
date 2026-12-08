import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { examPapersApi } from '../services/api';
import type { ExamAttempt, ExamPaper } from '../types/exam-paper';
import { AppHeader } from '../components/AppHeader';
import { Badge } from '../components/Badge';
import { Button } from '../components/Button';
import { HandwrittenResults } from '../components/HandwrittenResults';
import {
  BrainCircuit,
  CheckCircle2,
  Clock,
  FileText,
  PlayCircle,
  Sparkles,
  Target,
  TrendingUp,
} from 'lucide-react';
import toast from 'react-hot-toast';

function formatDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleDateString('ar-EG', { dateStyle: 'medium' });
}

export function Exams() {
  const navigate = useNavigate();
  const [papers, setPapers] = useState<ExamPaper[]>([]);
  const [attempts, setAttempts] = useState<Record<number, ExamAttempt[]>>({});
  const [loading, setLoading] = useState(true);
  const [adaptive, setAdaptive] = useState(true);

  useEffect(() => {
    let cancelled = false;

    (async () => {
      try {
        setLoading(true);
        const data = await examPapersApi.list();
        if (cancelled) return;
        setPapers(data);

        const completed = data.filter(paper => paper.status === 'completed');
        const results = await Promise.all(
          completed.map(async paper => {
            try {
              const paperAttempts = await examPapersApi.getAttempts(paper.id);
              return [paper.id, paperAttempts] as const;
            } catch {
              return [paper.id, [] as ExamAttempt[]] as const;
            }
          }),
        );
        if (!cancelled) setAttempts(Object.fromEntries(results));
      } catch (error) {
        if (!cancelled) {
          toast.error(error instanceof Error ? error.message : 'تعذر تحميل بنك الاختبارات');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  const practicePapers = useMemo(
    () => papers.filter(paper => paper.status === 'completed'),
    [papers],
  );

  const stats = useMemo(() => {
    const allAttempts = Object.values(attempts).flat();
    const percentages = allAttempts
      .filter(attempt => attempt.total > 0)
      .map(attempt => Math.round((attempt.score / attempt.total) * 100));
    const average = percentages.length
      ? Math.round(percentages.reduce((sum, value) => sum + value, 0) / percentages.length)
      : 0;
    const passed = allAttempts.filter(attempt => attempt.passed).length;

    return {
      totalAttempts: allAttempts.length,
      average,
      passed,
      passRate: allAttempts.length ? Math.round((passed / allAttempts.length) * 100) : 0,
    };
  }, [attempts]);

  const mastery = useMemo(() => {
    return practicePapers
      .map(paper => {
        const list = [...(attempts[paper.id] || [])].sort((a, b) =>
          a.created_at < b.created_at ? 1 : -1,
        );
        const last = list[0];
        const best = list.reduce<ExamAttempt | null>(
          (current, attempt) => (!current || attempt.score > current.score ? attempt : current),
          null,
        );
        return {
          paper,
          last,
          best,
          percent: last && last.total > 0 ? Math.round((last.score / last.total) * 100) : 0,
          attemptCount: list.length,
        };
      })
      .sort((a, b) => b.attemptCount - a.attemptCount);
  }, [practicePapers, attempts]);

  return (
    <div className="min-h-screen">
      <AppHeader active="exams" />

      <main className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10 space-y-4">
        <section className="rounded-3xl royal-academic-grid text-pure p-4 sm:p-6 shadow-royal-hero border border-gold/40">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1.5">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-gold/20 border border-gold/50 text-gold-light text-[10px] font-extrabold">
                <BrainCircuit className="w-3.5 h-3.5" />
                محاكي الامتحان الوزاري
              </span>
              <h1 className="text-lg sm:text-xl font-black font-display">بنك الوزاريات والاختبارات الذكية</h1>
              <p className="text-[11px] text-blue-200">
                اختبارات مولّدة من ملازمك الذكية مع تصحيح فوري وتغذية راجعة لكل سؤال.
              </p>
            </div>

            <div className="flex items-center gap-2">
              <div className="px-3 py-1.5 rounded-2xl bg-pure/10 border border-pure/15 text-center">
                <div className="text-base font-black text-gold-light leading-none">{stats.average}%</div>
                <div className="text-[9px] text-blue-200 font-bold mt-1">متوسط النتائج</div>
              </div>
              <div className="px-3 py-1.5 rounded-2xl bg-pure/10 border border-pure/15 text-center">
                <div className="text-base font-black text-gold-light leading-none">{stats.totalAttempts}</div>
                <div className="text-[9px] text-blue-200 font-bold mt-1">محاولة</div>
              </div>
            </div>
          </div>
        </section>

        {/* Adaptive switch */}
        <div className="p-3 rounded-2xl bg-pure border-gold-accent shadow-card-clean flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-gold-champagne text-gold-dark flex items-center justify-center shrink-0">
              <Target className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="text-xs font-extrabold text-royal-deep">توليد اختبار تكيفي حسب نقاط الضعف</div>
              <div className="text-[10px] text-muted truncate">
                {adaptive ? 'يركّز آلياً على المحتوى الأقل إتقاناً' : 'الوضع التكيفي متوقف'} — جاهز للربط (Adaptive Hook)
              </div>
            </div>
          </div>
          <button
            onClick={() => setAdaptive(current => !current)}
            className={`px-3 py-1.5 rounded-full text-[10px] font-extrabold transition shrink-0 ${
              adaptive
                ? 'bg-royal-deep text-gold-light'
                : 'bg-ivory border border-royal-deep/10 text-muted'
            }`}
          >
            {adaptive ? 'مفعّل' : 'متوقف'}
          </button>
        </div>

        {/* Teacher-corrected handwritten sheets (shown only when there are published results) */}
        <HandwrittenResults />

        {/* Practice bank */}
        <div className="flex items-center justify-between px-0.5">
          <h2 className="text-sm font-black text-royal-deep font-display">اختبارات جاهزة من ملازمك</h2>
          <Badge variant="gold">{practicePapers.length} اختبار</Badge>
        </div>

        {loading ? (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {[1, 2, 3].map(i => (
              <div key={i} className="bg-pure rounded-3xl border border-royal-deep/10 p-4 space-y-3">
                <div className="h-3 w-2/3 rounded-full wireframe-bar-light" />
                <div className="h-2 w-full rounded-full wireframe-bar-light" />
              </div>
            ))}
          </div>
        ) : practicePapers.length === 0 ? (
          <div className="bg-pure rounded-3xl border border-royal-deep/10 shadow-card-clean p-10 text-center space-y-3">
            <FileText className="w-12 h-12 text-royal/40 mx-auto" />
            <h3 className="text-sm font-black text-royal-deep">لا توجد اختبارات جاهزة بعد</h3>
            <p className="text-xs text-muted max-w-md mx-auto leading-relaxed">
              ارفع ملزمة، فعّل توليد "اختبار تدريبي" من صفحة المعالجة، وسيظهر الاختبار هنا تلقائياً مع التصحيح الفوري.
            </p>
            <Button size="sm" onClick={() => navigate('/papers')}>
              <Sparkles className="w-4 h-4" />
              الانتقال إلى الملازم
            </Button>
          </div>
        ) : (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {mastery.map(item => (
              <article
                key={item.paper.id}
                className="bg-pure rounded-3xl border border-royal-deep/10 shadow-card-clean overflow-hidden flex flex-col"
              >
                <div className="px-4 py-2.5 bg-royal-deep text-pure flex items-center justify-between">
                  <span className="text-[10px] font-bold text-gold-light flex items-center gap-1.5">
                    <BrainCircuit className="w-3.5 h-3.5" />
                    اختبار تدريبي
                  </span>
                  <span className="text-[9px] text-blue-200">{item.attemptCount} محاولة</span>
                </div>

                <div className="p-4 space-y-3 flex-1 flex flex-col">
                  <h3 className="text-xs font-black text-royal-deep leading-snug line-clamp-2">{item.paper.title}</h3>

                  <div className="space-y-1">
                    <div className="flex justify-between text-[10px]">
                      <span className="text-muted">آخر إتقان</span>
                      <span className="font-extrabold text-royal-deep">
                        {item.last ? `${item.percent}%` : 'لم تبدأ'}
                      </span>
                    </div>
                    <div className="w-full h-1.5 rounded-full bg-ivoryWarm overflow-hidden">
                      <div
                        className={`h-full rounded-full ${item.percent >= 70 ? 'bg-emerald-500' : item.percent >= 40 ? 'bg-gold' : 'bg-red-400'}`}
                        style={{ width: `${item.percent}%` }}
                      />
                    </div>
                    <div className="flex items-center justify-between text-[9px] text-muted pt-1">
                      <span className="flex items-center gap-1">
                        <Clock className="w-3 h-3" />
                        {item.last ? formatDate(item.last.created_at) : 'لا توجد محاولة'}
                      </span>
                      {item.best && (
                        <span className="text-emerald-600 font-bold">
                          أفضل: {item.best.score}/{item.best.total}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="mt-auto pt-2 border-t border-ivoryWarm flex items-center justify-between">
                    <span className="text-[9px] text-gold-dark font-bold">
                      {item.last?.passed ? '✓ ناجح' : 'يحتاج مراجعة'}
                    </span>
                    <Button
                      size="sm"
                      variant={item.percent >= 70 ? 'secondary' : 'gold'}
                      onClick={() => navigate(`/papers/${item.paper.id}?tab=quiz`)}
                    >
                      <PlayCircle className="w-4 h-4" />
                      {item.attemptCount ? 'إعادة الاختبار' : 'ابدأ الاختبار'}
                    </Button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}

        {/* Performance analytics */}
        <div className="bg-pure rounded-3xl p-4 shadow-card-clean border border-royal-deep/10 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-sm font-black text-royal-deep font-display flex items-center gap-1.5">
              <TrendingUp className="w-4 h-4 text-gold-dark" />
              نسبة الإتقان حسب الملازم
            </span>
            <Badge variant="royal" size="sm">تحليل المحرك التكيفي</Badge>
          </div>

          {mastery.length === 0 ? (
            <p className="text-[11px] text-muted text-center py-4">ستظهر هنا نسب الإتقان بعد أول اختبار.</p>
          ) : (
            <div className="space-y-2.5">
              {mastery.slice(0, 4).map(item => (
                <div key={item.paper.id}>
                  <div className="flex justify-between text-[11px] mb-1">
                    <span className="font-bold text-royal-deep truncate max-w-[70%]">{item.paper.title}</span>
                    <span className="font-black text-royal">{item.percent}%</span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-ivoryWarm overflow-hidden">
                    <div
                      className={`h-full rounded-full ${item.percent >= 70 ? 'bg-royal' : item.percent >= 40 ? 'bg-gold' : 'bg-royal-deep'}`}
                      style={{ width: `${item.percent}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Hook card */}
        <button
          onClick={() => navigate('/features')}
          className="w-full text-right rounded-3xl bg-gold-champagne/60 border border-dashed-hook p-4 flex items-center justify-between hover:bg-gold-champagne transition"
        >
          <div className="flex items-center gap-3">
            <span className="w-9 h-9 rounded-xl bg-pure text-gold-dark flex items-center justify-center border border-gold/40">
              <CheckCircle2 className="w-4 h-4" />
            </span>
            <span>
              <span className="block text-xs font-black text-royal-deep">محرك التكرار المتباعد (Spaced Repetition)</span>
              <span className="block text-[10px] text-muted mt-0.5">جارٍ تجهيزه ليرشّح لك أسئلة المراجعة تلقائياً كل أسبوع.</span>
            </span>
          </div>
          <span className="text-[10px] font-bold text-gold-dark shrink-0">API Ready ←</span>
        </button>
      </main>
    </div>
  );
}
