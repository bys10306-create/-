import { useCallback, useEffect, useState } from 'react';
import { AppHeader } from '../components/AppHeader';
import { Badge } from '../components/Badge';
import { Button } from '../components/Button';
import { Card } from '../components/Card';
import { Input } from '../components/Input';
import { questionBankApi } from '../services/api';
import type { ImportResult, Question, QuestionCreate, QuestionStatus } from '../types/question-bank';
import { CheckCircle2, ChevronDown, FileUp, Plus, RefreshCw, Trash2, XCircle } from 'lucide-react';
import toast from 'react-hot-toast';

const STATUS_LABELS: Record<QuestionStatus, string> = {
  pending: 'بانتظار المراجعة',
  approved: 'معتمد',
  rejected: 'مرفوض',
};

const STATUS_VARIANTS: Record<QuestionStatus, 'warning' | 'success' | 'danger'> = {
  pending: 'warning',
  approved: 'success',
  rejected: 'danger',
};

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

const EMPTY_OPTIONS = ['', '', '', ''];

/** Teachers and admins: add, import, review and delete ministry questions. */
export function QuestionBankManage() {
  const [questions, setQuestions] = useState<Question[]>([]);
  const [status, setStatus] = useState<QuestionStatus | ''>('');
  const [subjectFilter, setSubjectFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [rejectNotes, setRejectNotes] = useState<Record<number, string>>({});
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [importing, setImporting] = useState(false);

  // ---- create form state ----
  const [form, setForm] = useState({
    subject: '',
    chapter: '',
    topic: '',
    year: '',
    difficulty: 'medium',
    question_type: 'mcq',
    question_text: '',
    explanation: '',
    source: 'ministry',
  });
  const [options, setOptions] = useState<string[]>(EMPTY_OPTIONS);
  const [correctIndex, setCorrectIndex] = useState(0);
  const [boolCorrect, setBoolCorrect] = useState(true);
  const [shortCorrect, setShortCorrect] = useState('');
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      setLoading(true);
      const data = await questionBankApi.list({
        status: status || undefined,
        subject: subjectFilter.trim() || undefined,
        limit: 200,
      });
      setQuestions(data);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر تحميل بنك الأسئلة');
    } finally {
      setLoading(false);
    }
  }, [status, subjectFilter]);

  useEffect(() => { load(); }, [load]);

  const setField = (key: keyof typeof form, value: string) =>
    setForm(current => ({ ...current, [key]: value }));

  const submit = async () => {
    const payload: QuestionCreate = {
      subject: form.subject.trim(),
      chapter: form.chapter.trim() || null,
      topic: form.topic.trim() || null,
      year: form.year ? Number(form.year) : null,
      difficulty: form.difficulty as QuestionCreate['difficulty'],
      question_type: form.question_type as QuestionCreate['question_type'],
      question_text: form.question_text.trim(),
      options: null,
      correct_answer: null,
      explanation: form.explanation.trim() || null,
      source: form.source as QuestionCreate['source'],
    };
    if (!payload.subject || !payload.question_text) {
      toast.error('المادة ونص السؤال مطلوبان');
      return;
    }
    if (form.question_type === 'mcq') {
      const cleaned = options.map(option => option.trim());
      const filled = cleaned.filter(Boolean);
      if (filled.length < 2) {
        toast.error('أدخل خيارين على الأقل');
        return;
      }
      if (cleaned.slice(0, Math.max(correctIndex + 1, filled.length)).some(option => !option)) {
        toast.error('الخيارات قبل الإجابة الصحيحة يجب أن تكون مكتملة');
        return;
      }
      payload.options = cleaned.slice(0, filled.length);
      payload.correct_answer = correctIndex;
    } else if (form.question_type === 'true_false') {
      payload.correct_answer = boolCorrect;
    } else {
      if (!shortCorrect.trim()) {
        toast.error('أدخل الإجابة النموذجية');
        return;
      }
      payload.correct_answer = shortCorrect.trim();
    }
    try {
      setSaving(true);
      await questionBankApi.create(payload);
      toast.success('أُضيف السؤال (بانتظار المراجعة)');
      setForm(current => ({ ...current, question_text: '', explanation: '' }));
      setOptions(EMPTY_OPTIONS);
      setCorrectIndex(0);
      setShortCorrect('');
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر الحفظ');
    } finally {
      setSaving(false);
    }
  };

  const review = async (question: Question, approve: boolean) => {
    try {
      setBusyId(question.id);
      if (approve) {
        await questionBankApi.approve(question.id);
        toast.success('اعتُمد السؤال');
      } else {
        await questionBankApi.reject(question.id, rejectNotes[question.id]?.trim() || undefined);
        toast.success('رُفض السؤال');
      }
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذرت المراجعة');
    } finally {
      setBusyId(null);
    }
  };

  const remove = async (question: Question) => {
    if (!window.confirm('حذف هذا السؤال نهائياً؟')) return;
    try {
      setBusyId(question.id);
      await questionBankApi.remove(question.id);
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر الحذف');
    } finally {
      setBusyId(null);
    }
  };

  const importFile = async (file: File) => {
    try {
      setImporting(true);
      setImportResult(await questionBankApi.importCsv(file));
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر الاستيراد');
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="min-h-screen">
      <AppHeader active="question-bank" />
      <main className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10 space-y-4">
        <section className="rounded-2xl bg-pure border border-royal-deep/10 shadow-card-clean p-3 flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-royal-deep text-gold-light flex items-center justify-center">
            <CheckCircle2 className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <h1 className="text-sm font-black text-royal-deep font-display">بنك الأسئلة الوزاري</h1>
            <p className="text-[11px] text-muted">أضف الأسئلة واستوردها واعتمدها — لا يراها الطالب قبل اعتمادها.</p>
          </div>
          <Button size="sm" variant="secondary" className="mr-auto" onClick={load} loading={loading}>
            <RefreshCw className="w-4 h-4" /> تحديث
          </Button>
        </section>

        {/* Import + create actions */}
        <div className="grid gap-3 md:grid-cols-2">
          <Card padding="sm" className="flex items-center justify-between gap-3">
            <div>
              <div className="text-xs font-black text-royal-deep">استيراد CSV</div>
              <div className="text-[10px] text-muted">الأعمدة المطلوبة: subject, chapter, question_text, correct_answer</div>
            </div>
            <label className="shrink-0">
              <input
                type="file"
                accept=".csv,text/csv"
                className="hidden"
                onChange={event => {
                  const file = event.target.files?.[0];
                  if (file) importFile(file);
                  event.target.value = '';
                }}
              />
              <span className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-sm font-semibold cursor-pointer transition ${
                importing ? 'bg-royal-tint text-muted' : 'bg-royal-deep text-pure hover:bg-royal'
              }`}>
                <FileUp className="w-4 h-4" /> {importing ? 'جاري الاستيراد...' : 'اختر ملفاً'}
              </span>
            </label>
          </Card>

          <Card padding="sm" className="flex items-center justify-between gap-3">
            <div>
              <div className="text-xs font-black text-royal-deep">إضافة سؤال واحد</div>
              <div className="text-[10px] text-muted">سؤال جديد يبدأ بانتظار المراجعة</div>
            </div>
            <Button size="sm" onClick={() => setShowForm(current => !current)}>
              <Plus className="w-4 h-4" /> {showForm ? 'إغلاق' : 'فتح النموذج'}
            </Button>
          </Card>
        </div>

        {importResult && (
          <Card padding="sm" className="text-xs space-y-1">
            <div className="font-black text-royal-deep">
              نتيجة الاستيراد: أُضيف {importResult.created} • تُخطي {importResult.skipped}
            </div>
            {importResult.errors.map(error => (
              <div key={error.row} className="text-red-600">صف {error.row}: {error.message}</div>
            ))}
          </Card>
        )}

        {/* Create form */}
        {showForm && (
          <Card className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Input label="المادة" value={form.subject} onChange={event => setField('subject', event.target.value)} placeholder="رياضيات" />
              <Input label="الفصل" value={form.chapter} onChange={event => setField('chapter', event.target.value)} placeholder="الفصل الأول" />
              <Input label="الموضوع" value={form.topic} onChange={event => setField('topic', event.target.value)} placeholder="المشتقات" />
              <Input label="سنة الوزاري" type="number" value={form.year} onChange={event => setField('year', event.target.value)} placeholder="2024" />
              <div>
                <label className="block text-xs font-bold text-royal-deep mb-1.5">الصعوبة</label>
                <select value={form.difficulty} onChange={event => setField('difficulty', event.target.value)}
                  className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30">
                  <option value="easy">سهل</option>
                  <option value="medium">متوسط</option>
                  <option value="hard">صعب</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-bold text-royal-deep mb-1.5">نوع السؤال</label>
                <select value={form.question_type} onChange={event => setField('question_type', event.target.value)}
                  className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30">
                  <option value="mcq">اختيار من متعدد</option>
                  <option value="true_false">صح وخطأ</option>
                  <option value="short_answer">إجابة قصيرة</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-bold text-royal-deep mb-1.5">المصدر</label>
                <select value={form.source} onChange={event => setField('source', event.target.value)}
                  className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30">
                  <option value="ministry">وزاري</option>
                  <option value="custom">مخصص</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold text-royal-deep mb-1.5">نص السؤال</label>
              <textarea
                value={form.question_text}
                onChange={event => setField('question_text', event.target.value)}
                rows={2}
                placeholder="ما هو مشتق الدالة x^2؟"
                className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
              />
            </div>

            {form.question_type === 'mcq' && (
              <div className="space-y-2">
                <div className="text-xs font-bold text-royal-deep">الخيارات (اختر دائرة الإجابة الصحيحة)</div>
                {options.map((option, index) => (
                  <div key={index} className="flex items-center gap-2">
                    <input
                      type="radio"
                      name="correct-option"
                      checked={correctIndex === index}
                      onChange={() => setCorrectIndex(index)}
                      className="w-4 h-4 accent-gold"
                      aria-label={`الخيار ${index + 1} صحيح`}
                    />
                    <input
                      value={option}
                      onChange={event => setOptions(current => current.map((item, i) => (i === index ? event.target.value : item)))}
                      placeholder={`الخيار ${index + 1}`}
                      className="flex-1 px-3 py-2 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
                    />
                  </div>
                ))}
              </div>
            )}

            {form.question_type === 'true_false' && (
              <div className="flex items-center gap-4 text-sm font-bold text-royal-deep">
                الإجابة الصحيحة:
                <label className="flex items-center gap-1.5">
                  <input type="radio" checked={boolCorrect} onChange={() => setBoolCorrect(true)} className="accent-gold" /> صح
                </label>
                <label className="flex items-center gap-1.5">
                  <input type="radio" checked={!boolCorrect} onChange={() => setBoolCorrect(false)} className="accent-gold" /> خطأ
                </label>
              </div>
            )}

            {form.question_type === 'short_answer' && (
              <Input label="الإجابة النموذجية" value={shortCorrect} onChange={event => setShortCorrect(event.target.value)} placeholder="النيوتن" />
            )}

            <div>
              <label className="block text-xs font-bold text-royal-deep mb-1.5">الشرح (اختياري)</label>
              <textarea
                value={form.explanation}
                onChange={event => setField('explanation', event.target.value)}
                rows={2}
                className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
              />
            </div>

            <div className="flex justify-end">
              <Button size="sm" onClick={submit} loading={saving}>
                <Plus className="w-4 h-4" /> إضافة إلى البنك
              </Button>
            </div>
          </Card>
        )}

        {/* Filters */}
        <div className="flex flex-wrap items-center gap-2">
          {(['', 'pending', 'approved', 'rejected'] as const).map(key => (
            <button
              key={key || 'all'}
              onClick={() => setStatus(key)}
              className={`px-3 py-1 rounded-full text-[11px] font-extrabold transition ${
                status === key ? 'bg-royal-deep text-gold-light' : 'bg-pure border border-royal-deep/10 text-royal-deep/70'
              }`}
            >
              {key === '' ? 'الكل' : STATUS_LABELS[key as QuestionStatus]}
            </button>
          ))}
          <input
            value={subjectFilter}
            onChange={event => setSubjectFilter(event.target.value)}
            placeholder="تصفية بالمادة..."
            className="px-3 py-1 rounded-full text-[11px] border border-royal-deep/10 bg-pure focus:outline-none focus:ring-2 focus:ring-royal/30"
          />
        </div>

        {/* Question list */}
        {loading ? (
          <Card padding="sm" className="text-center text-xs text-muted py-8">جاري التحميل...</Card>
        ) : questions.length === 0 ? (
          <Card padding="sm" className="text-center text-xs text-muted py-8">لا توجد أسئلة بهذا الفلتر.</Card>
        ) : (
          <div className="space-y-3">
            {questions.map(question => (
              <Card key={question.id} padding="sm" className="space-y-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge variant="royal">{question.subject}</Badge>
                  {question.chapter && <Badge variant="info">{question.chapter}</Badge>}
                  <Badge variant="gold">{TYPE_LABELS[question.question_type]}</Badge>
                  <Badge variant="default">{DIFFICULTY_LABELS[question.difficulty]}</Badge>
                  <Badge variant={STATUS_VARIANTS[question.status]}>{STATUS_LABELS[question.status]}</Badge>
                  {question.year && <span className="text-[10px] text-muted">وزاري {question.year}</span>}
                  <span className="text-[10px] text-muted mr-auto">#{question.id}</span>
                </div>
                <p className="text-sm font-bold text-royal-deep leading-relaxed">{question.question_text}</p>
                {(question.options || []).length > 0 && (
                  <ul className="grid gap-1 sm:grid-cols-2">
                    {(question.options || []).map((option, index) => (
                      <li key={index} className={`text-xs rounded-lg px-2 py-1 border ${
                        Number(question.correct_answer) === index
                          ? 'border-emerald-300 bg-emerald-50 text-emerald-800 font-bold'
                          : 'border-royal-deep/10 text-royal-deep/80'
                      }`}>
                        {index + 1}. {option}
                      </li>
                    ))}
                  </ul>
                )}
                {question.question_type !== 'mcq' && (
                  <div className="text-xs text-royal-deep/80">
                    الإجابة: <span className="font-bold">{String(question.correct_answer)}</span>
                  </div>
                )}
                {question.explanation && (
                  <p className="text-[11px] text-muted bg-ivory rounded-lg p-2">{question.explanation}</p>
                )}

                {question.status === 'pending' && (
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <input
                      value={rejectNotes[question.id] || ''}
                      onChange={event => setRejectNotes(current => ({ ...current, [question.id]: event.target.value }))}
                      placeholder="سبب الرفض (اختياري)"
                      className="flex-1 min-w-[10rem] px-3 py-1.5 text-xs border border-royal-deep/15 rounded-lg focus:outline-none focus:ring-2 focus:ring-royal/30"
                    />
                    <Button size="sm" onClick={() => review(question, true)} loading={busyId === question.id}>
                      <CheckCircle2 className="w-4 h-4" /> اعتماد
                    </Button>
                    <Button size="sm" variant="danger" onClick={() => review(question, false)} loading={busyId === question.id}>
                      <XCircle className="w-4 h-4" /> رفض
                    </Button>
                  </div>
                )}

                {question.status !== 'pending' && (
                  <div className="flex justify-end">
                    <Button size="sm" variant="ghost" onClick={() => remove(question)} loading={busyId === question.id}>
                      <Trash2 className="w-4 h-4" /> حذف
                    </Button>
                  </div>
                )}
              </Card>
            ))}
          </div>
        )}

        <div className="flex justify-center">
          <Button size="sm" variant="secondary" onClick={load}>
            <ChevronDown className="w-4 h-4" /> إعادة تحميل القائمة
          </Button>
        </div>
      </main>
    </div>
  );
}
