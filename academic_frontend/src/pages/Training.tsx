import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AppHeader } from '../components/AppHeader';
import { Badge } from '../components/Badge';
import { Button } from '../components/Button';
import { Card } from '../components/Card';
import { questionBankApi } from '../services/api';
import type { AnswerResult, StudentStats, SubjectSummary, TrainingQuestion } from '../types/question-bank';
import { BrainCircuit, CheckCircle2, ChevronLeft, Target, TrendingUp, XCircle } from 'lucide-react';
import toast from 'react-hot-toast';

const TYPE_LABELS: Record<string, string> = {
  mcq: 'اختيار من متعدد',
  true_false: 'صح وخطأ',
  short_answer: 'إجابة قصيرة',
};

const DIFFICULTY_LABELS: Record<string, string> = {
  easy: 'سهل',
  medium: 'متوسط',
  hard: 'صعب',
};

/** Student practice on ministry questions with instant grading. */
export function Training() {
  const navigate = useNavigate();
  const [subjects, setSubjects] = useState<SubjectSummary[]>([]);
  const [subject, setSubject] = useState('');
  const [question, setQuestion] = useState<TrainingQuestion | null>(null);
  const [result, setResult] = useState<AnswerResult | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [boolAnswer, setBoolAnswer] = useState<boolean | null>(null);
  const [textAnswer, setTextAnswer] = useState('');
  const [stats, setStats] = useState<StudentStats | null>(null);
  const [loading, setLoading] = useState(false);
  const [checking, setChecking] = useState(false);
  const [empty, setEmpty] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const [subjectsData, statsData] = await Promise.all([
          questionBankApi.subjects(),
          questionBankApi.myStats(),
        ]);
        setSubjects(subjectsData.filter(item => item.approved > 0));
        setStats(statsData);
      } catch {
        /* the training card already reports load errors */
      }
    })();
  }, []);

  const next = useCallback(async () => {
    setLoading(true);
    setResult(null);
    setSelected(null);
    setBoolAnswer(null);
    setTextAnswer('');
    setEmpty(false);
    try {
      const data = await questionBankApi.train(subject ? { subject } : undefined);
      setQuestion(data);
    } catch (error) {
      setQuestion(null);
      setEmpty(true);
      if (subject) toast.error(error instanceof Error ? error.message : 'تعذر جلب سؤال');
    } finally {
      setLoading(false);
    }
  }, [subject]);

  useEffect(() => { next(); }, [next]);

  const submit = async () => {
    if (!question) return;
    let answer: unknown = null;
    if (question.question_type === 'mcq') answer = selected;
    else if (question.question_type === 'true_false') answer = boolAnswer;
    else answer = textAnswer.trim();
    if (answer === null || answer === '') {
      toast.error('أجب أولاً');
      return;
    }
    try {
      setChecking(true);
      const data = await questionBankApi.answer(question.id, answer);
      setResult(data);
      setStats(await questionBankApi.myStats());
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر التصحيح');
    } finally {
      setChecking(false);
    }
  };

  const canSubmit = question && (
    question.question_type === 'mcq' ? selected !== null
      : question.question_type === 'true_false' ? boolAnswer !== null
        : textAnswer.trim().length > 0
  );

  return (
    <div className="min-h-screen">
      <AppHeader active="train" />
      <main className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10 space-y-4">
        <section className="rounded-3xl royal-academic-grid text-pure p-4 sm:p-6 shadow-royal-hero border border-gold/40">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1.5">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-gold/20 border border-gold/50 text-gold-light text-[10px] font-extrabold">
                <BrainCircuit className="w-3.5 h-3.5" />
                التدريب الوزاري الحر
              </span>
              <h1 className="text-lg sm:text-xl font-black font-display">تدرّب على الوزاري وصحّح فوراً</h1>
              <p className="text-[11px] text-blue-200">
                أسئلة وزارية مع تصحيح فوري وشرح لكل سؤال، وتقرير لنقاط ضعفك.
              </p>
            </div>
            {stats && (
              <div className="flex items-center gap-2">
                <div className="px-3 py-1.5 rounded-2xl bg-pure/10 border border-pure/15 text-center">
                  <div className="text-base font-black text-gold-light leading-none">{Math.round(stats.accuracy * 100)}%</div>
                  <div className="text-[9px] text-blue-200 font-bold mt-1">دقة إجاباتك</div>
                </div>
                <div className="px-3 py-1.5 rounded-2xl bg-pure/10 border border-pure/15 text-center">
                  <div className="text-base font-black text-gold-light leading-none">{stats.attempts}</div>
                  <div className="text-[9px] text-blue-200 font-bold mt-1">محاولة</div>
                </div>
              </div>
            )}
            <button
              onClick={() => navigate('/mock-exam')}
              className="px-3 py-1.5 rounded-xl bg-gold/90 hover:bg-gold text-royal-deep text-[11px] font-extrabold transition shrink-0"
            >
              محاكي الامتحان ←
            </button>
          </div>
        </section>

        {/* Subject filter */}
        <div className="p-3 rounded-2xl bg-pure border border-royal-deep/10 shadow-card-clean flex items-center gap-2 overflow-x-auto">
          <span className="text-[10px] font-extrabold text-muted shrink-0">المادة:</span>
          <button
            onClick={() => setSubject('')}
            className={`px-3 py-1 rounded-full text-[11px] font-extrabold shrink-0 transition ${
              subject === '' ? 'bg-royal-deep text-gold-light' : 'bg-ivory text-royal-deep/70 border border-royal-deep/10'
            }`}
          >
            الكل
          </button>
          {subjects.map(item => (
            <button
              key={item.subject}
              onClick={() => setSubject(item.subject)}
              className={`px-3 py-1 rounded-full text-[11px] font-extrabold shrink-0 transition ${
                subject === item.subject ? 'bg-royal-deep text-gold-light' : 'bg-ivory text-royal-deep/70 border border-royal-deep/10'
              }`}
            >
              {item.subject}
              <span className="opacity-60 mr-1">({item.approved})</span>
            </button>
          ))}
        </div>

        <div className="grid gap-4 lg:grid-cols-[1fr_18rem]">
          {/* Question card */}
          <Card className="space-y-4">
            {loading ? (
              <div className="space-y-3" aria-label="جاري التحميل">
                <div className="h-3 w-2/3 rounded-full wireframe-bar-light" />
                <div className="h-2 w-full rounded-full wireframe-bar-light" />
                <div className="h-2 w-5/6 rounded-full wireframe-bar-light" />
              </div>
            ) : empty || !question ? (
              <div className="text-center py-10 space-y-2">
                <Target className="w-10 h-10 text-royal/30 mx-auto" />
                <p className="text-sm font-bold text-royal-deep">لا توجد أسئلة معتمدة بعد</p>
                <p className="text-xs text-muted">سيظهر التدريب هنا فور اعتماد أول أسئلة بنك الوزاري.</p>
                {!subject && (
                  <Button size="sm" variant="secondary" onClick={next}>تحديث</Button>
                )}
              </div>
            ) : (
              <>
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge variant="royal">{question.subject}</Badge>
                  {question.chapter && <Badge variant="info">{question.chapter}</Badge>}
                  <Badge variant="gold">{TYPE_LABELS[question.question_type]}</Badge>
                  <Badge variant="default">{DIFFICULTY_LABELS[question.difficulty]}</Badge>
                  <span className="text-[10px] text-muted mr-auto">سؤال #{question.id}</span>
                </div>

                <h2 className="text-sm sm:text-base font-black text-royal-deep leading-relaxed">
                  {question.question_text}
                </h2>

                {question.question_type === 'mcq' && (
                  <div className="space-y-2">
                    {(question.options || []).map((option, index) => {
                      const isSelected = selected === index;
                      const isCorrectOption = result && Number(result.correct_answer) === index;
                      const isWrongPick = result && isSelected && !result.is_correct;
                      return (
                        <button
                          key={index}
                          disabled={!!result}
                          onClick={() => setSelected(index)}
                          className={`w-full text-right rounded-xl border px-3 py-2.5 text-sm font-bold transition ${
                            isCorrectOption
                              ? 'border-emerald-500 bg-emerald-50 text-emerald-800'
                              : isWrongPick
                                ? 'border-red-400 bg-red-50 text-red-700'
                                : isSelected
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
                    {[
                      { value: true, label: 'صح' },
                      { value: false, label: 'خطأ' },
                    ].map(item => (
                      <button
                        key={String(item.value)}
                        disabled={!!result}
                        onClick={() => setBoolAnswer(item.value)}
                        className={`flex-1 rounded-xl border px-3 py-2.5 text-sm font-black transition ${
                          boolAnswer === item.value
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
                  result ? (
                    <div className="rounded-xl bg-ivory border border-royal-deep/10 p-3 text-sm text-royal-deep">
                      إجابتك: <span className="font-bold">{textAnswer}</span>
                    </div>
                  ) : (
                    <input
                      value={textAnswer}
                      onChange={event => setTextAnswer(event.target.value)}
                      placeholder="اكتب إجابتك هنا..."
                      className="w-full border border-royal-deep/15 rounded-xl px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
                      onKeyDown={event => { if (event.key === 'Enter') submit(); }}
                    />
                  )
                )}

                {result && (
                  <div className={`rounded-2xl border p-3 space-y-1.5 ${
                    result.is_correct
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                      : 'bg-red-50 border-red-200 text-red-900'
                  }`}>
                    <div className="flex items-center gap-1.5 text-sm font-black">
                      {result.is_correct ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
                      {result.is_correct ? 'إجابة صحيحة' : 'إجابة غير صحيحة'}
                      <span className="text-[10px] font-bold opacity-70 mr-auto">
                        تصحيح: {result.graded_by === 'auto' ? 'آلي' : result.graded_by === 'ai' ? 'ذكاء اصطناعي' : 'مقارنة نصية'}
                      </span>
                    </div>
                    {result.feedback && <p className="text-xs leading-relaxed">{result.feedback}</p>}
                    {result.explanation && (
                      <p className="text-xs leading-relaxed bg-pure/60 rounded-lg p-2">
                        <span className="font-extrabold">الشرح: </span>{result.explanation}
                      </p>
                    )}
                  </div>
                )}

                <div className="flex items-center justify-between gap-2 pt-1">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={next}
                    disabled={loading}
                  >
                    سؤال آخر
                  </Button>
                  {result ? (
                    <Button size="sm" variant="gold" onClick={next}>
                      التالي <ChevronLeft className="w-4 h-4" />
                    </Button>
                  ) : (
                    <Button size="sm" onClick={submit} loading={checking} disabled={!canSubmit}>
                      صحّح إجابتي
                    </Button>
                  )}
                </div>
              </>
            )}
          </Card>

          {/* Weak topics */}
          <Card className="space-y-3 self-start">
            <div className="flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-gold-dark" />
              <h2 className="text-sm font-black text-royal-deep font-display">نقاط ضعفك</h2>
            </div>
            {!stats || stats.weak_topics.length === 0 ? (
              <p className="text-[11px] text-muted text-center py-4">ستظهر هنا المواضيع التي تحتاج مراجعة بعد أول محاولات.</p>
            ) : (
              <div className="space-y-2.5">
                {stats.weak_topics.slice(0, 6).map((item, index) => (
                  <div key={`${item.subject}-${item.topic || ''}-${index}`}>
                    <div className="flex justify-between text-[11px] mb-1">
                      <span className="font-bold text-royal-deep truncate max-w-[70%]">
                        {item.subject}{item.topic ? ` • ${item.topic}` : ''}
                      </span>
                      <span className="font-black text-royal">{Math.round(item.accuracy * 100)}%</span>
                    </div>
                    <div className="w-full h-2 rounded-full bg-ivoryWarm overflow-hidden">
                      <div
                        className={`h-full rounded-full ${item.accuracy >= 0.7 ? 'bg-emerald-500' : item.accuracy >= 0.4 ? 'bg-gold' : 'bg-red-400'}`}
                        style={{ width: `${Math.round(item.accuracy * 100)}%` }}
                      />
                    </div>
                    <div className="text-[9px] text-muted mt-0.5">{item.correct}/{item.attempts} إجابة صحيحة</div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      </main>
    </div>
  );
}
