import { useCallback, useEffect, useRef, useState } from 'react';
import { AppHeader } from '../components/AppHeader';
import { Badge } from '../components/Badge';
import { Button } from '../components/Button';
import { Card } from '../components/Card';
import { questionBankApi } from '../services/api';
import type {
  MockExamReport,
  MockExamSession,
  MockExamSummary,
  SubjectSummary,
} from '../types/question-bank';
import {
  AlarmClock,
  BrainCircuit,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  History,
  Play,
  Trophy,
  XCircle,
} from 'lucide-react';
import toast from 'react-hot-toast';

type View = 'setup' | 'exam' | 'report';

const COUNT_CHOICES = [5, 10, 15, 20, 30];
const DURATION_CHOICES = [10, 15, 30, 45, 60, 90];

const TYPE_LABELS: Record<string, string> = {
  mcq: 'اختيار من متعدد',
  true_false: 'صح وخطأ',
  short_answer: 'إجابة قصيرة',
};

function formatClock(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return `${String(minutes).padStart(2, '0')}:${String(rest).padStart(2, '0')}`;
}

function displayAnswer(value: unknown, type: string): string {
  if (value === null || value === undefined || value === '') return '—';
  if (type === 'true_false') {
    return value === true || value === 'true' || value === 'صح' ? 'صح' : 'خطأ';
  }
  return String(value);
}

/** Timed ministry-style mock exam with a full post-exam report. */
export function MockExam() {
  const [view, setView] = useState<View>('setup');
  const [subjects, setSubjects] = useState<SubjectSummary[]>([]);
  const [history, setHistory] = useState<MockExamSummary[]>([]);
  const [subject, setSubject] = useState('');
  const [count, setCount] = useState(10);
  const [duration, setDuration] = useState(30);
  const [starting, setStarting] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(true);

  const [session, setSession] = useState<MockExamSession | null>(null);
  const [answers, setAnswers] = useState<Record<number, unknown>>({});
  const [current, setCurrent] = useState(0);
  const [remaining, setRemaining] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [report, setReport] = useState<MockExamReport | null>(null);
  const [openingReport, setOpeningReport] = useState<number | null>(null);

  const answersRef = useRef<Record<number, unknown>>({});
  const submittedRef = useRef(false);

  useEffect(() => { answersRef.current = answers; }, [answers]);

  const loadHistory = useCallback(async () => {
    try {
      setLoadingHistory(true);
      const [subjectsData, historyData] = await Promise.all([
        questionBankApi.subjects(),
        questionBankApi.listMockExams(),
      ]);
      setSubjects(subjectsData.filter(item => item.approved > 0));
      setHistory(historyData);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر تحميل المحاكي');
    } finally {
      setLoadingHistory(false);
    }
  }, []);

  useEffect(() => { loadHistory(); }, [loadHistory]);

  // Countdown anchored to the server-provided seconds_left (timezone safe).
  useEffect(() => {
    if (view !== 'exam' || !session) return;
    const deadline = Date.now() + session.seconds_left * 1000;
    setRemaining(session.seconds_left);
    const timer = window.setInterval(() => {
      const left = Math.max(0, Math.round((deadline - Date.now()) / 1000));
      setRemaining(left);
      if (left === 0) {
        window.clearInterval(timer);
        void submitExam(true);
      }
    }, 1000);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [view, session?.id]);

  const start = async () => {
    try {
      setStarting(true);
      const data = await questionBankApi.startMockExam({
        subject: subject || undefined,
        question_count: count,
        duration_minutes: duration,
      });
      submittedRef.current = false;
      setAnswers({});
      setCurrent(0);
      setReport(null);
      setSession(data);
      setView('exam');
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر بدء المحاكي');
    } finally {
      setStarting(false);
    }
  };

  const submitExam = async (auto = false) => {
    if (!session || submittedRef.current) return;
    if (!auto && !window.confirm('إنهاء الامتحان وإرسال إجاباتك؟')) return;
    submittedRef.current = true;
    try {
      setSubmitting(true);
      const payload = session.questions
        .map(question => ({ question_id: question.id, answer: answersRef.current[question.id] }))
        .filter(item => item.answer !== undefined && item.answer !== null && item.answer !== '');
      const data = await questionBankApi.submitMockExam(session.id, payload);
      setReport(data);
      setView('report');
      toast.success(auto ? 'انتهى الوقت — أُرسلت إجاباتك' : 'أُرسل الامتحان');
      loadHistory();
    } catch (error) {
      submittedRef.current = false;
      toast.error(error instanceof Error ? error.message : 'تعذر الإرسال');
    } finally {
      setSubmitting(false);
    }
  };

  const openReport = async (examId: number) => {
    try {
      setOpeningReport(examId);
      const data = await questionBankApi.getMockExamReport(examId);
      setReport(data);
      setSession(null);
      setView('report');
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر فتح التقرير');
    } finally {
      setOpeningReport(null);
    }
  };

  const question = session?.questions[current];
  const answeredCount = session
    ? session.questions.filter(item => {
        const value = answers[item.id];
        return value !== undefined && value !== null && value !== '';
      }).length
    : 0;

  return (
    <div className="min-h-screen">
      <AppHeader active="train" />
      <main className="max-w-5xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10 space-y-4">
        {/* Hero */}
        <section className="rounded-3xl royal-academic-grid text-pure p-4 sm:p-6 shadow-royal-hero border border-gold/40">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1.5">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-gold/20 border border-gold/50 text-gold-light text-[10px] font-extrabold">
                <BrainCircuit className="w-3.5 h-3.5" />
                محاكي الامتحان الوزاري
              </span>
              <h1 className="text-lg sm:text-xl font-black font-display">امتحان مؤقّت… ثم تقرير كامل لكل سؤال</h1>
              <p className="text-[11px] text-blue-200">
                أسئلة عشوائية من البنك، مؤقّت حقيقي، وتصحيح مع الشرح بعد التسليم.
              </p>
            </div>
            {view === 'exam' && (
              <div className={`px-4 py-2 rounded-2xl border text-center ${
                remaining <= 120 ? 'bg-red-500/20 border-red-300/40' : 'bg-pure/10 border-pure/15'
              }`}>
                <div className={`text-xl font-black leading-none tabular-nums ${remaining <= 120 ? 'text-red-100' : 'text-gold-light'}`}>
                  {formatClock(remaining)}
                </div>
                <div className="text-[9px] text-blue-200 font-bold mt-1">الوقت المتبقي</div>
              </div>
            )}
          </div>
        </section>

        {/* ------------------------------------------------ SETUP */}
        {view === 'setup' && (
          <>
            <Card className="space-y-4">
              <div className="flex items-center gap-2">
                <Play className="w-4 h-4 text-gold-dark" />
                <h2 className="text-sm font-black text-royal-deep font-display">ابدأ امتحاناً جديداً</h2>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="block text-xs font-bold text-royal-deep mb-1.5">المادة</label>
                  <select
                    value={subject}
                    onChange={event => setSubject(event.target.value)}
                    className="w-full px-3 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
                  >
                    <option value="">كل المواد</option>
                    {subjects.map(item => (
                      <option key={item.subject} value={item.subject}>{item.subject} ({item.approved})</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-bold text-royal-deep mb-1.5">عدد الأسئلة</label>
                  <select
                    value={count}
                    onChange={event => setCount(Number(event.target.value))}
                    className="w-full px-3 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
                  >
                    {COUNT_CHOICES.map(value => <option key={value} value={value}>{value} سؤالاً</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-bold text-royal-deep mb-1.5">المدة</label>
                  <select
                    value={duration}
                    onChange={event => setDuration(Number(event.target.value))}
                    className="w-full px-3 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
                  >
                    {DURATION_CHOICES.map(value => <option key={value} value={value}>{value} دقيقة</option>)}
                  </select>
                </div>
              </div>

              <div className="flex items-center justify-between gap-2">
                <p className="text-[10px] text-muted">
                  {subjects.reduce((sum, item) => sum + item.approved, 0)} سؤالاً معتمداً متاحاً في البنك
                </p>
                <Button size="sm" variant="gold" onClick={start} loading={starting}>
                  <Play className="w-4 h-4" /> ابدأ الامتحان
                </Button>
              </div>
              {subjects.length === 0 && (
                <p className="text-[11px] text-amber-700 bg-amber-50 border border-amber-200 rounded-xl p-2.5">
                  لا توجد أسئلة معتمدة بعد. يحتاج المعلم إلى اعتماد أسئلة في بنك الأسئلة أولاً.
                </p>
              )}
            </Card>

            <Card className="space-y-3">
              <div className="flex items-center gap-2">
                <History className="w-4 h-4 text-gold-dark" />
                <h2 className="text-sm font-black text-royal-deep font-display">امتحاناتك السابقة</h2>
              </div>
              {loadingHistory ? (
                <p className="text-xs text-muted text-center py-4">جاري التحميل...</p>
              ) : history.length === 0 ? (
                <p className="text-xs text-muted text-center py-4">لم تخض أي امتحان بعد.</p>
              ) : (
                <ul className="divide-y divide-royal-deep/5">
                  {history.map(item => (
                    <li key={item.id} className="py-2 flex items-center justify-between gap-2">
                      <div className="min-w-0">
                        <div className="text-xs font-bold text-royal-deep truncate">
                          امتحان #{item.id} {item.subject ? `• ${item.subject}` : ''}
                        </div>
                        <div className="text-[10px] text-muted">
                          {item.duration_minutes} دقيقة • {item.status === 'in_progress' ? 'لم يُسلّم' : item.status === 'expired' ? 'انتهى وقته' : 'مُسلّم'}
                        </div>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        {item.total > 0 && (
                          <Badge variant={item.percentage >= 70 ? 'success' : item.percentage >= 40 ? 'warning' : 'danger'}>
                            {item.score}/{item.total} • {Math.round(item.percentage)}%
                          </Badge>
                        )}
                        {item.status !== 'in_progress' && (
                          <Button size="sm" variant="secondary" loading={openingReport === item.id} onClick={() => openReport(item.id)}>
                            عرض التقرير
                          </Button>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </>
        )}

        {/* ------------------------------------------------ EXAM */}
        {view === 'exam' && session && question && (
          <>
            <Card className="space-y-4">
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge variant="royal">{question.subject}</Badge>
                {question.chapter && <Badge variant="info">{question.chapter}</Badge>}
                <Badge variant="gold">{TYPE_LABELS[question.question_type]}</Badge>
                <span className="text-[10px] text-muted mr-auto">
                  سؤال {current + 1} من {session.questions.length} • أُجبت عن {answeredCount}
                </span>
              </div>

              <h2 className="text-sm sm:text-base font-black text-royal-deep leading-relaxed">
                {question.question_text}
              </h2>

              {question.question_type === 'mcq' && (
                <div className="space-y-2">
                  {(question.options || []).map((option, index) => {
                    const isSelected = answers[question.id] === index;
                    return (
                      <button
                        key={index}
                        onClick={() => setAnswers(currentAnswers => ({ ...currentAnswers, [question.id]: index }))}
                        className={`w-full text-right rounded-xl border px-3 py-2.5 text-sm font-bold transition ${
                          isSelected
                            ? 'border-royal bg-royal-tint text-royal-deep'
                            : 'border-royal-deep/10 bg-pure text-royal-deep hover:bg-ivory'
                        }`}
                      >
                        <span className="inline-flex w-5 h-5 rounded-full bg-ivory border border-royal-deep/10 items-center justify-center text-[10px] ml-2 align-middle">
                          {index + 1}
                        </span>
                        {option}
                      </button>
                    );
                  })}
                </div>
              )}

              {question.question_type === 'true_false' && (
                <div className="flex gap-2">
                  {[{ value: true, label: 'صح' }, { value: false, label: 'خطأ' }].map(item => (
                    <button
                      key={String(item.value)}
                      onClick={() => setAnswers(currentAnswers => ({ ...currentAnswers, [question.id]: item.value }))}
                      className={`flex-1 rounded-xl border px-3 py-2.5 text-sm font-black transition ${
                        answers[question.id] === item.value
                          ? 'border-royal bg-royal-tint text-royal-deep'
                          : 'border-royal-deep/10 bg-pure text-royal-deep hover:bg-ivory'
                      }`}
                    >
                      {item.label}
                    </button>
                  ))}
                </div>
              )}

              {question.question_type === 'short_answer' && (
                <input
                  value={typeof answers[question.id] === 'string' ? (answers[question.id] as string) : ''}
                  onChange={event => setAnswers(currentAnswers => ({ ...currentAnswers, [question.id]: event.target.value }))}
                  placeholder="اكتب إجابتك هنا..."
                  className="w-full border border-royal-deep/15 rounded-xl px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
                />
              )}

              <div className="flex items-center justify-between gap-2 pt-1">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={current === 0}
                  onClick={() => setCurrent(index => Math.max(0, index - 1))}
                >
                  <ChevronRight className="w-4 h-4" /> السابق
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={current === session.questions.length - 1}
                  onClick={() => setCurrent(index => Math.min(session.questions.length - 1, index + 1))}
                >
                  التالي <ChevronLeft className="w-4 h-4" />
                </Button>
              </div>
            </Card>

            <Card padding="sm" className="space-y-3">
              <div className="flex flex-wrap gap-1.5">
                {session.questions.map((item, index) => {
                  const value = answers[item.id];
                  const answered = value !== undefined && value !== null && value !== '';
                  return (
                    <button
                      key={item.id}
                      onClick={() => setCurrent(index)}
                      className={`w-8 h-8 rounded-lg text-[11px] font-black border transition ${
                        index === current
                          ? 'bg-royal-deep text-gold-light border-royal-deep'
                          : answered
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : 'bg-pure text-muted border-royal-deep/10'
                      }`}
                    >
                      {index + 1}
                    </button>
                  );
                })}
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-[10px] text-muted flex items-center gap-1">
                  <AlarmClock className="w-3.5 h-3.5" /> ينتهي تلقائياً عند نهاية الوقت
                </span>
                <Button size="sm" onClick={() => submitExam(false)} loading={submitting}>
                  تسليم الامتحان
                </Button>
              </div>
            </Card>
          </>
        )}

        {/* ------------------------------------------------ REPORT */}
        {view === 'report' && report && (
          <>
            <Card padding="sm" className="text-center space-y-2">
              <div className="flex items-center justify-center gap-2 text-royal-deep">
                <Trophy className="w-5 h-5 text-gold-dark" />
                <span className="text-sm font-black font-display">نتيجة الامتحان #{report.id}</span>
                <Badge variant={report.status === 'expired' ? 'warning' : 'success'}>
                  {report.status === 'expired' ? 'انتهى الوقت' : 'مُسلّم'}
                </Badge>
              </div>
              <div className="text-3xl font-black text-royal-deep">
                {report.percentage}%
              </div>
              <div className="text-xs text-muted">
                {report.score} من {report.total} إجابة صحيحة
              </div>
              <div className="flex justify-center gap-2 pt-1">
                <Button size="sm" variant="gold" onClick={() => { setView('setup'); loadHistory(); }}>
                  امتحان جديد
                </Button>
              </div>
            </Card>

            <div className="space-y-3">
              {report.items.map((item, index) => (
                <Card key={item.question_id} padding="sm" className="space-y-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant={item.is_correct ? 'success' : 'danger'}>
                      {item.is_correct ? 'صحيحة' : 'خاطئة'}
                    </Badge>
                    <Badge variant="royal">{item.subject}</Badge>
                    {item.chapter && <Badge variant="info">{item.chapter}</Badge>}
                    <span className="text-[10px] text-muted mr-auto">سؤال {index + 1}</span>
                  </div>
                  <p className="text-sm font-bold text-royal-deep leading-relaxed">{item.question_text}</p>
                  {(item.options || []).length > 0 && (
                    <ul className="grid gap-1 sm:grid-cols-2">
                      {(item.options || []).map((option, optionIndex) => {
                        const isCorrect = Number(item.correct_answer) === optionIndex;
                        const isPicked = Number(item.student_answer) === optionIndex;
                        return (
                          <li key={optionIndex} className={`text-xs rounded-lg px-2 py-1 border ${
                            isCorrect
                              ? 'border-emerald-300 bg-emerald-50 text-emerald-800 font-bold'
                              : isPicked
                                ? 'border-red-300 bg-red-50 text-red-700'
                                : 'border-royal-deep/10 text-royal-deep/80'
                          }`}>
                            {optionIndex + 1}. {option}
                            {isPicked && <span className="opacity-70"> ← إجابتك</span>}
                          </li>
                        );
                      })}
                    </ul>
                  )}
                  {item.question_type !== 'mcq' && (
                    <div className="text-xs text-royal-deep/80 space-y-1">
                      <div>إجابتك: <span className="font-bold">{displayAnswer(item.student_answer, item.question_type)}</span></div>
                      <div>النموذجية: <span className="font-bold">{displayAnswer(item.correct_answer, item.question_type)}</span></div>
                    </div>
                  )}
                  {item.feedback && (
                    <p className={`text-xs rounded-lg p-2 ${item.is_correct ? 'bg-emerald-50 text-emerald-900' : 'bg-red-50 text-red-900'}`}>
                      {item.is_correct ? <CheckCircle2 className="inline w-3.5 h-3.5 ml-1" /> : <XCircle className="inline w-3.5 h-3.5 ml-1" />}
                      {item.feedback}
                    </p>
                  )}
                  {item.explanation && (
                    <p className="text-[11px] text-muted bg-ivory rounded-lg p-2">
                      <span className="font-extrabold">الشرح: </span>{item.explanation}
                    </p>
                  )}
                </Card>
              ))}
            </div>
          </>
        )}
      </main>
    </div>
  );
}
