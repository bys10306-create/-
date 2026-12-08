import { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertTriangle, Camera, CheckCircle2, Loader2, PenLine, Save, Trash2, Upload } from 'lucide-react';
import toast from 'react-hot-toast';
import { gradingApi } from '../services/api';
import type { GradingStatus, HandwrittenStatus, HandwrittenSubmission, TranscriptLine } from '../types/handwritten';
import { Badge } from './Badge';
import { Button } from './Button';
import { Card } from './Card';

const STATUS: Record<HandwrittenStatus, { label: string; variant: 'default' | 'success' | 'warning' | 'danger' | 'info' }> = {
  queued: { label: 'في الانتظار', variant: 'info' },
  processing: { label: 'قيد التصحيح', variant: 'info' },
  graded: { label: 'مصحّحة', variant: 'success' },
  failed: { label: 'فشل التصحيح', variant: 'danger' },
  approved: { label: 'معتمدة', variant: 'success' },
};

const PENDING: HandwrittenStatus[] = ['queued', 'processing'];

interface Props {
  paperId: number;
  /** Quiz questions of the paper; q1, q2... follow this order. */
  quizQuestions: { question: string }[];
}

export function Transcript({ lines }: { lines: TranscriptLine[] }) {
  if (!lines.length) return <p className="text-xs text-muted">لم يُقرأ أي نص من الورقة.</p>;
  return (
    <div dir="rtl" className="space-y-1 text-sm leading-7 text-royal-deep">
      {lines.map(line => (
        <p key={`${line.page}-${line.line_no}`}>
          <span className="text-[10px] text-muted ml-2">
            ص{line.page}·{line.line_no}{line.question_id ? ` · ${line.question_id}` : ''}
          </span>
          {line.words.map((word, i) => {
            if (word.source === 'inferred') {
              return (
                <span
                  key={i}
                  className="bg-amber-100 text-amber-900 rounded px-0.5 mx-0.5 cursor-help"
                  title={`مستنتجة من السياق. القراءة الأصلية: ${word.original_read || '—'}${word.inference_reason ? ` · السبب: ${word.inference_reason}` : ''}`}
                >
                  {word.text}
                </span>
              );
            }
            if (word.source === 'needs_review') {
              return (
                <span
                  key={i}
                  className="bg-red-100 text-red-800 rounded px-0.5 mx-0.5 cursor-help"
                  title={`غير مقروءة بثقة${word.alternatives?.length ? ` · بدائل: ${word.alternatives.join('، ')}` : ''}`}
                >
                  {word.text}
                </span>
              );
            }
            return <span key={i} className="mx-0.5">{word.text}</span>;
          })}
        </p>
      ))}
    </div>
  );
}

function Review({ sub, quizQuestions, onSaved }: { sub: HandwrittenSubmission; quizQuestions: Props['quizQuestions']; onSaved: () => void }) {
  const [scores, setScores] = useState<Record<string, string>>({});
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const initial: Record<string, string> = {};
    for (const q of sub.questions || []) {
      initial[q.question_id] = String(sub.score_overrides?.[q.question_id] ?? q.total_score);
    }
    setScores(initial);
    setNote(sub.teacher_note || '');
  }, [sub.id, sub.status, sub.score_overrides, sub.teacher_note, sub.questions]);

  const total = useMemo(
    () => Object.values(scores).reduce((sum, value) => sum + (parseFloat(value) || 0), 0),
    [scores],
  );

  const save = async (approve: boolean) => {
    const parsed: Record<string, number> = {};
    for (const q of sub.questions || []) {
      const value = parseFloat(scores[q.question_id]);
      if (Number.isNaN(value) || value < 0 || value > q.max_score) {
        toast.error(`درجة ${q.question_id} يجب أن تكون بين 0 و${q.max_score}`);
        return;
      }
      parsed[q.question_id] = value;
    }
    try {
      setBusy(true);
      await gradingApi.review(sub.id, { scores: parsed, note: note.trim() || undefined, approve });
      toast.success(approve ? 'اعتُمدت الدرجة ونُشرت للطالب' : 'حُفظت التعديلات');
      onSaved();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر الحفظ');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      {sub.review_reasons && sub.review_reasons.length > 0 && sub.status !== 'approved' && (
        <div className="rounded-xl bg-amber-50 border border-amber-200 p-3 text-xs text-amber-900 space-y-1">
          <div className="flex items-center gap-1.5 font-bold">
            <AlertTriangle className="w-4 h-4" /> تحتاج مراجعتك قبل النشر
          </div>
          <ul className="list-disc pr-5 space-y-0.5">
            {sub.review_reasons.map((reason, i) => <li key={i}>{reason}</li>)}
          </ul>
        </div>
      )}

      <div className="rounded-xl border border-royal-deep/10 p-3">
        <div className="flex items-center justify-between mb-2">
          <h4 className="text-xs font-black text-royal-deep">نص الطالب كما قُرئ</h4>
          <div className="flex items-center gap-2 text-[10px] text-muted">
            <span className="bg-amber-100 text-amber-900 rounded px-1">مستنتجة</span>
            <span className="bg-red-100 text-red-800 rounded px-1">غير مؤكدة</span>
          </div>
        </div>
        <Transcript lines={sub.transcript || []} />
      </div>

      <div className="space-y-2">
        {(sub.questions || []).map((q, index) => {
          const label = quizQuestions[index]?.question;
          return (
            <div key={q.question_id} className="rounded-xl border border-royal-deep/10 p-3 space-y-2">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <span className="text-[10px] font-bold text-muted">{q.question_id}</span>
                  {label && <p className="text-sm font-bold text-royal-deep">{label}</p>}
                </div>
                <label className="flex items-center gap-1.5 text-xs font-bold text-royal-deep shrink-0">
                  الدرجة
                  <input
                    type="number"
                    min={0}
                    max={q.max_score}
                    step={0.25}
                    value={scores[q.question_id] ?? ''}
                    onChange={e => setScores(s => ({ ...s, [q.question_id]: e.target.value }))}
                    className="w-20 border border-royal-deep/15 rounded-lg px-2 py-1 text-sm text-center"
                  />
                  / {q.max_score}
                </label>
              </div>
              {q.criteria.map(c => (
                <div key={c.id} className="text-xs text-royal-deep/80 bg-ivory rounded-lg p-2">
                  <span className="font-bold">تقدير الذكاء: {c.score}/{c.max_points}</span> — {c.justification}
                  {c.evidence && <span className="block text-muted mt-0.5">الدليل: «{c.evidence}»</span>}
                  {c.depends_on_uncertain && (
                    <span className="block text-amber-700 font-bold mt-0.5">⚠ يعتمد على كلمات غير مؤكدة</span>
                  )}
                </div>
              ))}
              {q.feedback && <p className="text-xs text-muted">ملاحظة للطالب: {q.feedback}</p>}
            </div>
          );
        })}
      </div>

      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <input
          value={note}
          onChange={e => setNote(e.target.value)}
          placeholder="ملاحظة المعلم للطالب (اختيارية)"
          className="flex-1 border border-royal-deep/15 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
        />
        <span className="text-sm font-black text-royal-deep shrink-0">
          المجموع: {Math.round(total * 100) / 100} / {sub.max_score}
        </span>
      </div>
      <div className="flex items-center justify-end gap-2">
        <Button variant="secondary" size="sm" onClick={() => save(false)} loading={busy}>
          <Save className="w-4 h-4" /> حفظ دون نشر
        </Button>
        <Button size="sm" onClick={() => save(true)} loading={busy}>
          <CheckCircle2 className="w-4 h-4" /> {sub.status === 'approved' ? 'حفظ التعديل' : 'اعتماد ونشر للطالب'}
        </Button>
      </div>
    </div>
  );
}

/** Teacher panel: upload photos of a student's sheet, follow grading, review and approve. */
export function HandwrittenGrading({ paperId, quizQuestions }: Props) {
  const [status, setStatus] = useState<GradingStatus | null>(null);
  const [subs, setSubs] = useState<HandwrittenSubmission[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [studentName, setStudentName] = useState('');
  const [studentUsername, setStudentUsername] = useState('');
  const [uploading, setUploading] = useState(false);

  const load = useCallback(async () => {
    try {
      setSubs(await gradingApi.list(paperId));
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر تحميل أوراق الطلاب');
    }
  }, [paperId]);

  useEffect(() => {
    gradingApi.status().then(setStatus).catch(() => setStatus(null));
    load();
  }, [load]);

  // While a sheet is being graded, ask again every 5s (the server also polls the grader).
  const hasPending = subs.some(s => PENDING.includes(s.status));
  useEffect(() => {
    if (!hasPending) return;
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [hasPending, load]);

  const selected = subs.find(s => s.id === selectedId) || null;

  const upload = async () => {
    if (!files.length) return toast.error('اختر صور ورقة الطالب');
    if (!studentName.trim() && !studentUsername.trim()) return toast.error('اكتب اسم الطالب');
    try {
      setUploading(true);
      const sub = await gradingApi.submit(paperId, files, studentName.trim(), studentUsername.trim());
      toast.success('أُرسلت الورقة للتصحيح');
      setFiles([]);
      setStudentName('');
      setStudentUsername('');
      setSelectedId(sub.id);
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر رفع الورقة');
    } finally {
      setUploading(false);
    }
  };

  const remove = async (id: number) => {
    if (!window.confirm('حذف هذه الورقة ونتيجتها؟')) return;
    try {
      await gradingApi.remove(id);
      if (selectedId === id) setSelectedId(null);
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر الحذف');
    }
  };

  if (status && !status.enabled) {
    return (
      <Card className="mt-6 text-xs text-muted">
        تصحيح الأوراق المكتوبة غير مفعّل على الخادم (GRADER_URL و GRADER_API_KEY).
      </Card>
    );
  }

  return (
    <Card className="mt-6 space-y-4">
      <div className="flex items-center gap-2">
        <PenLine className="w-5 h-5 text-royal" />
        <h3 className="text-sm font-black text-royal-deep">تصحيح أوراق الطلاب المكتوبة بخط اليد</h3>
      </div>
      <p className="text-xs text-muted">
        صوّر ورقة إجابة الطالب على أسئلة الاختبار التدريبي لهذه الملزمة ({quizQuestions.length} سؤال).
        تُرسل الصور لخدمة التصحيح ولا تُحفظ في المنصة. لا يرى الطالب النتيجة قبل اعتمادك إن احتاجت مراجعة.
      </p>

      <div className="grid gap-2 sm:grid-cols-3">
        <input
          value={studentName}
          onChange={e => setStudentName(e.target.value)}
          placeholder="اسم الطالب"
          className="border border-royal-deep/15 rounded-lg px-3 py-2 text-sm"
        />
        <input
          value={studentUsername}
          onChange={e => setStudentUsername(e.target.value)}
          placeholder="اسم مستخدم الطالب في المنصة (اختياري)"
          dir="ltr"
          className="border border-royal-deep/15 rounded-lg px-3 py-2 text-sm"
        />
        <label className="flex items-center justify-center gap-2 border border-dashed border-royal-deep/25 rounded-lg px-3 py-2 text-xs font-bold text-royal-deep cursor-pointer hover:bg-ivory">
          <Camera className="w-4 h-4" />
          {files.length ? `${files.length} صفحة` : `صور الورقة (حتى ${status?.max_pages ?? 6})`}
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            multiple
            capture="environment"
            className="hidden"
            onChange={e => setFiles(Array.from(e.target.files || []))}
          />
        </label>
      </div>
      <div className="flex justify-end">
        <Button size="sm" onClick={upload} loading={uploading}>
          <Upload className="w-4 h-4" /> إرسال للتصحيح
        </Button>
      </div>

      {subs.length > 0 && (
        <div className="grid gap-4 lg:grid-cols-[18rem_1fr]">
          <ul className="space-y-1.5">
            {subs.map(sub => {
              const s = STATUS[sub.status];
              const needsReview = sub.status === 'graded' && sub.requires_review;
              return (
                <li key={sub.id}>
                  <button
                    onClick={() => setSelectedId(sub.id)}
                    className={`w-full text-right rounded-xl border p-2.5 transition-colors ${
                      selectedId === sub.id ? 'border-royal bg-royal-tint' : 'border-royal-deep/10 hover:bg-ivory'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-bold text-royal-deep truncate">{sub.student_name}</span>
                      {PENDING.includes(sub.status) && <Loader2 className="w-3.5 h-3.5 animate-spin text-royal" />}
                    </div>
                    <div className="flex items-center gap-1.5 mt-1 flex-wrap">
                      <Badge variant={needsReview ? 'warning' : s.variant}>{needsReview ? 'تحتاج مراجعة' : s.label}</Badge>
                      {sub.total_score !== null && (
                        <span className="text-[11px] font-bold text-muted">{sub.total_score} / {sub.max_score}</span>
                      )}
                    </div>
                  </button>
                </li>
              );
            })}
          </ul>

          <div className="min-w-0">
            {!selected ? (
              <p className="text-xs text-muted py-6 text-center">اختر ورقة من القائمة لعرض تصحيحها.</p>
            ) : (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-sm font-black text-royal-deep">{selected.student_name}</h4>
                  <Button variant="ghost" size="sm" onClick={() => remove(selected.id)}>
                    <Trash2 className="w-4 h-4" /> حذف
                  </Button>
                </div>
                {PENDING.includes(selected.status) ? (
                  <div className="flex items-center gap-2 text-xs text-royal py-6 justify-center">
                    <Loader2 className="w-4 h-4 animate-spin" /> جاري قراءة الورقة وتصحيحها...
                  </div>
                ) : selected.status === 'failed' ? (
                  <div className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-800">
                    فشل التصحيح: {selected.error}. احذف الورقة وارفعها مرة أخرى بصور أوضح.
                  </div>
                ) : (
                  <Review sub={selected} quizQuestions={quizQuestions} onSaved={load} />
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}
