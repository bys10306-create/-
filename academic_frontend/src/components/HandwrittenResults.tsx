import { useEffect, useState } from 'react';
import { PenLine } from 'lucide-react';
import { gradingApi } from '../services/api';
import type { HandwrittenStudentResult } from '../types/handwritten';

/** The student's published results for handwritten sheets corrected by their teachers. */
export function HandwrittenResults() {
  const [results, setResults] = useState<HandwrittenStudentResult[] | null>(null);

  useEffect(() => {
    gradingApi.mine().then(setResults).catch(() => setResults([]));
  }, []);

  if (!results || results.length === 0) return null;

  return (
    <section className="rounded-2xl bg-pure border border-royal-deep/10 shadow-card-clean p-4 space-y-3">
      <div className="flex items-center gap-2">
        <PenLine className="w-4 h-4 text-royal" />
        <h2 className="text-sm font-black text-royal-deep">نتائج أوراقي المكتوبة</h2>
      </div>
      <ul className="space-y-2">
        {results.map(r => {
          const percent = r.max_score ? Math.round(((r.total_score || 0) / r.max_score) * 100) : 0;
          return (
            <li key={r.id} className="rounded-xl border border-royal-deep/10 p-3 space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-bold text-royal-deep">{r.paper_title}</span>
                <span className="text-sm font-black text-royal-deep">
                  {r.total_score} / {r.max_score} <span className="text-[11px] text-muted">({percent}%)</span>
                </span>
              </div>
              {r.teacher_note && <p className="text-xs text-royal-deep">ملاحظة المعلم: {r.teacher_note}</p>}
              {r.feedback && <p className="text-xs text-muted whitespace-pre-line">{r.feedback}</p>}
              <div className="flex flex-wrap gap-1.5">
                {r.questions.map(q => (
                  <span key={q.question_id} className="text-[10px] font-bold bg-ivory rounded-full px-2 py-0.5 text-royal-deep">
                    {q.question_id}: {q.score}/{q.max_score}
                  </span>
                ))}
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
