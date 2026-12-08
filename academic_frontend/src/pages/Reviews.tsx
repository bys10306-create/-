import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Flag, Inbox } from 'lucide-react';
import toast from 'react-hot-toast';
import { AppHeader } from '../components/AppHeader';
import { Badge } from '../components/Badge';
import { Button } from '../components/Button';
import { Card } from '../components/Card';
import { Transcript } from '../components/HandwrittenGrading';
import { chatApi } from '../services/api';
import type { HandwrittenSubmission } from '../types/handwritten';

function Detail({ sub, onResolved }: { sub: HandwrittenSubmission; onResolved: () => void }) {
  const [scores, setScores] = useState<Record<string, string>>({});
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const initial: Record<string, string> = {};
    for (const q of sub.questions || []) {
      initial[q.question_id] = String(sub.score_overrides?.[q.question_id] ?? q.total_score);
    }
    setScores(initial);
    setNote('');
  }, [sub.id, sub.questions, sub.score_overrides]);

  const submit = async () => {
    const parsed: Record<string, number> = {};
    for (const q of sub.questions || []) {
      const value = parseFloat(scores[q.question_id]);
      if (Number.isNaN(value) || value < 0 || value > q.max_score) {
        return toast.error(`درجة ${q.question_id} يجب أن تكون بين 0 و${q.max_score}`);
      }
      parsed[q.question_id] = value;
    }
    try {
      setBusy(true);
      await chatApi.resolve(sub.id, parsed, note.trim() || undefined);
      toast.success('أُرسل ردّك للطالب');
      onResolved();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر الحفظ');
    } finally {
      setBusy(false);
    }
  };

  const total = Object.values(scores).reduce((sum, v) => sum + (parseFloat(v) || 0), 0);

  return (
    <div className="space-y-3">
      <div className="rounded-xl bg-amber-50 border border-amber-200 p-3 text-xs text-amber-900">
        <div className="font-bold mb-0.5">اعتراض الطالب {sub.student_name} على «{sub.paper_title}»</div>
        {sub.objection_text}
      </div>
      <div className="rounded-xl border border-royal-deep/10 p-3">
        <h4 className="text-xs font-black text-royal-deep mb-2">نص الطالب كما قرأه الذكاء الاصطناعي</h4>
        <Transcript lines={sub.transcript || []} />
      </div>
      {(sub.questions || []).map(q => (
        <div key={q.question_id} className="rounded-xl border border-royal-deep/10 p-3 space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-bold text-royal-deep">{q.question_id}</span>
            <label className="flex items-center gap-1.5 text-xs font-bold text-royal-deep">
              الدرجة
              <input
                type="number" min={0} max={q.max_score} step={0.25}
                value={scores[q.question_id] ?? ''}
                onChange={e => setScores(s => ({ ...s, [q.question_id]: e.target.value }))}
                className="w-20 border border-royal-deep/15 rounded-lg px-2 py-1 text-sm text-center"
              />
              / {q.max_score}
            </label>
          </div>
          {q.criteria.map(c => (
            <p key={c.id} className="text-xs text-royal-deep/80 bg-ivory rounded-lg p-2">
              تقدير الذكاء: {c.score}/{c.max_points} — {c.justification}
              {c.evidence && <span className="block text-muted">الدليل: «{c.evidence}»</span>}
            </p>
          ))}
        </div>
      ))}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <input
          value={note}
          onChange={e => setNote(e.target.value)}
          placeholder="ملاحظة للطالب (اختيارية)"
          className="flex-1 border border-royal-deep/15 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
        />
        <span className="text-sm font-black text-royal-deep shrink-0">
          المجموع: {Math.round(total * 100) / 100} / {sub.max_score}
        </span>
      </div>
      <div className="flex justify-end">
        <Button size="sm" onClick={submit} loading={busy}>
          <CheckCircle2 className="w-4 h-4" /> اعتماد الدرجة وإرسال الرد
        </Button>
      </div>
    </div>
  );
}

/** Teachers and admins: objections students raised against the AI grade in their chat. */
export function Reviews() {
  const [items, setItems] = useState<HandwrittenSubmission[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const load = useCallback(async () => {
    try {
      setItems(await chatApi.objections());
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر تحميل الاعتراضات');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const selected = items.find(i => i.id === selectedId) || null;

  return (
    <div className="min-h-screen">
      <AppHeader active="reviews" />
      <main className="max-w-6xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10 space-y-4">
        <section className="rounded-2xl bg-pure border border-royal-deep/10 shadow-card-clean p-3 flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-royal-deep text-gold-light flex items-center justify-center">
            <Flag className="w-4 h-4" />
          </div>
          <div>
            <h1 className="text-sm font-black text-royal-deep font-display">اعتراضات الطلاب على التصحيح</h1>
            <p className="text-[11px] text-muted">أوراق صحّحها الذكاء الاصطناعي واعترض عليها أصحابها. يظهر ردّك للطالب في دردشته.</p>
          </div>
        </section>

        {loading ? null : items.length === 0 ? (
          <Card className="text-center py-12">
            <Inbox className="w-10 h-10 text-royal/30 mx-auto mb-2" />
            <p className="text-sm text-muted">لا توجد اعتراضات مفتوحة.</p>
          </Card>
        ) : (
          <div className="grid gap-4 lg:grid-cols-[18rem_1fr]">
            <ul className="space-y-1.5">
              {items.map(item => (
                <li key={item.id}>
                  <button
                    onClick={() => setSelectedId(item.id)}
                    className={`w-full text-right rounded-xl border p-2.5 transition-colors ${
                      selectedId === item.id ? 'border-royal bg-royal-tint' : 'border-royal-deep/10 bg-pure hover:bg-ivory'
                    }`}
                  >
                    <div className="text-sm font-bold text-royal-deep truncate">{item.student_name}</div>
                    <div className="text-[11px] text-muted truncate">{item.paper_title}</div>
                    <Badge variant="warning" className="mt-1">بانتظار مراجعتك</Badge>
                  </button>
                </li>
              ))}
            </ul>
            <Card>
              {selected ? (
                <Detail sub={selected} onResolved={() => { setSelectedId(null); load(); }} />
              ) : (
                <p className="text-xs text-muted text-center py-8">اختر اعتراضاً من القائمة.</p>
              )}
            </Card>
          </div>
        )}
      </main>
    </div>
  );
}
