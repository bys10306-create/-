import { useCallback, useEffect, useRef, useState } from 'react';
import { AlertTriangle, Bot, Camera, ChevronDown, Flag, Loader2, Send, UserCheck, X } from 'lucide-react';
import toast from 'react-hot-toast';
import { AppHeader } from '../components/AppHeader';
import { Button } from '../components/Button';
import { Transcript } from '../components/HandwrittenGrading';
import { chatApi } from '../services/api';
import type { ChatMessage, ChatPaperOption, ChatResult } from '../types/handwritten';

function ResultCard({ result, onObjected }: { result: ChatResult; onObjected: () => void }) {
  const [showText, setShowText] = useState(false);
  const [objecting, setObjecting] = useState(false);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);

  const sendObjection = async () => {
    if (reason.trim().length < 3) return toast.error('اكتب سبب اعتراضك');
    try {
      setBusy(true);
      await chatApi.object(result.id, reason.trim());
      setObjecting(false);
      setReason('');
      onObjected();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر إرسال الاعتراض');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mt-2 rounded-xl bg-ivory border border-royal-deep/10 p-3 space-y-2.5 text-royal-deep">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-bold truncate">{result.paper_title}</span>
        <span className="text-base font-black shrink-0">{result.total_score} / {result.max_score}</span>
      </div>

      <ul className="space-y-1.5">
        {result.questions.map(q => (
          <li key={q.question_id} className="bg-pure rounded-lg p-2 text-xs">
            <div className="flex items-start justify-between gap-2">
              <span className="font-bold">{q.question || q.question_id}</span>
              <span className="font-black shrink-0">{q.score}/{q.max_score}</span>
            </div>
            {q.feedback && <p className="text-muted mt-0.5">{q.feedback}</p>}
          </li>
        ))}
      </ul>

      {result.review_reasons.length > 0 && !result.reviewed_by_human && (
        <div className="rounded-lg bg-amber-50 border border-amber-200 p-2 text-[11px] text-amber-900">
          <div className="flex items-center gap-1 font-bold mb-0.5">
            <AlertTriangle className="w-3.5 h-3.5" /> قد لا تكون هذه النتيجة دقيقة تماماً
          </div>
          <ul className="list-disc pr-4">
            {result.review_reasons.map((reason, i) => <li key={i}>{reason}</li>)}
          </ul>
        </div>
      )}

      <button
        onClick={() => setShowText(v => !v)}
        className="flex items-center gap-1 text-[11px] font-bold text-royal"
      >
        <ChevronDown className={`w-3.5 h-3.5 transition-transform ${showText ? 'rotate-180' : ''}`} />
        ما الذي قرأه الذكاء الاصطناعي من ورقتي؟
      </button>
      {showText && (
        <div className="bg-pure rounded-lg p-2">
          <Transcript lines={result.transcript} />
        </div>
      )}

      {result.reviewed_by_human ? (
        <div className="flex items-center gap-1.5 text-[11px] font-bold text-green-700">
          <UserCheck className="w-3.5 h-3.5" /> راجعها مدقّق بشري
          {result.reviewer_note && <span className="font-normal text-muted">— {result.reviewer_note}</span>}
        </div>
      ) : result.objection_status === 'open' ? (
        <div className="flex items-center gap-1.5 text-[11px] font-bold text-amber-700">
          <Loader2 className="w-3.5 h-3.5 animate-spin" /> اعتراضك قيد مراجعة المدقّق
        </div>
      ) : objecting ? (
        <div className="space-y-1.5">
          <textarea
            value={reason}
            onChange={e => setReason(e.target.value)}
            rows={2}
            maxLength={2000}
            placeholder="ما الخطأ برأيك؟ مثلاً: قرأ كلمة خطأ في السؤال 2"
            className="w-full border border-royal-deep/15 rounded-lg px-2.5 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-royal/30"
          />
          <div className="flex gap-2 justify-end">
            <Button variant="secondary" size="sm" onClick={() => setObjecting(false)}>إلغاء</Button>
            <Button size="sm" onClick={sendObjection} loading={busy}>إرسال للمدقّق</Button>
          </div>
        </div>
      ) : (
        <Button variant="secondary" size="sm" onClick={() => setObjecting(true)}>
          <Flag className="w-3.5 h-3.5" /> اعتراض وطلب تدقيق بشري
        </Button>
      )}
    </div>
  );
}

export function Chat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [papers, setPapers] = useState<ChatPaperOption[]>([]);
  const [paperId, setPaperId] = useState<number | null>(null);
  const [text, setText] = useState('');
  const [files, setFiles] = useState<File[]>([]);
  const [sending, setSending] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const lastId = useRef(0);

  const load = useCallback(async () => {
    try {
      const data = await chatApi.messages();
      setMessages(data);
    } catch {
      /* the next poll retries */
    }
  }, []);

  useEffect(() => {
    load();
    chatApi.papers().then(list => {
      setPapers(list);
      setPaperId(current => current ?? list[0]?.id ?? null);
    }).catch(() => setPapers([]));
    const timer = setInterval(load, 4000);
    return () => clearInterval(timer);
  }, [load]);

  useEffect(() => {
    const newest = messages[messages.length - 1]?.id ?? 0;
    if (newest !== lastId.current) {
      lastId.current = newest;
      bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages]);

  const send = async () => {
    if (!files.length && !text.trim()) return;
    if (files.length && paperId === null) return toast.error('اختر الملزمة أولاً');
    try {
      setSending(true);
      await chatApi.send(text.trim(), files.length ? paperId : null, files);
      setText('');
      setFiles([]);
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'تعذر الإرسال');
    } finally {
      setSending(false);
    }
  };

  const bubble = (m: ChatMessage) => {
    const mine = m.role === 'student';
    const human = m.role === 'reviewer';
    return (
      <div key={m.id} className={`flex ${mine ? 'justify-start' : 'justify-end'}`}>
        <div
          className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-sm leading-6 whitespace-pre-line ${
            mine
              ? 'bg-royal-deep text-pure rounded-tr-sm'
              : human
                ? 'bg-green-50 border border-green-200 text-green-900 rounded-tl-sm'
                : 'bg-pure border border-royal-deep/10 text-royal-deep rounded-tl-sm'
          }`}
        >
          {!mine && (
            <div className="flex items-center gap-1 text-[10px] font-bold text-muted mb-0.5">
              {human ? <UserCheck className="w-3 h-3" /> : <Bot className="w-3 h-3" />}
              {human ? 'مدقّق بشري' : 'المصحّح الذكي'}
            </div>
          )}
          {m.kind === 'sheet' && <Camera className="inline w-4 h-4 ml-1.5 -mt-0.5" />}
          {m.content}
          {m.result && <ResultCard result={m.result} onObjected={load} />}
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen">
      <AppHeader active="chat" />
      <main className="max-w-3xl mx-auto px-3 sm:px-5 py-4 pb-28 lg:pb-8 flex flex-col gap-3">
        <section className="rounded-2xl bg-pure border border-royal-deep/10 shadow-card-clean p-3 flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-royal-deep text-gold-light flex items-center justify-center">
            <Bot className="w-4 h-4" />
          </div>
          <div>
            <h1 className="text-sm font-black text-royal-deep font-display">دردشة التصحيح</h1>
            <p className="text-[11px] text-muted">أرسل صور ورقتك المكتوبة بخط اليد، فيصحّحها الذكاء الاصطناعي فوراً. وإن اعترضت يراجعها مدقّق بشري.</p>
          </div>
        </section>

        <section className="flex flex-col gap-2.5 min-h-[40vh]">
          {messages.length === 0 && (
            <p className="text-center text-xs text-muted py-10">
              ابدأ بإرسال صورة ورقة إجاباتك. اختر الملزمة التي تتبعها الأسئلة، وابدأ كل إجابة برقم سؤالها.
            </p>
          )}
          {messages.map(bubble)}
          <div ref={bottomRef} />
        </section>

        <section className="sticky bottom-20 lg:bottom-3 rounded-2xl bg-pure border border-royal-deep/15 shadow-card-clean p-2.5 space-y-2">
          {papers.length === 0 ? (
            <p className="text-[11px] text-muted">
              لا توجد لديك ملازم بها أسئلة اختبار بعد. ارفع ملزمة من «الملازم الذكية» وولّد لها اختباراً، ثم عد لإرسال ورقتك.
            </p>
          ) : (
            <select
              value={paperId ?? ''}
              onChange={e => setPaperId(Number(e.target.value))}
              className="w-full border border-royal-deep/15 rounded-lg px-2.5 py-1.5 text-xs bg-pure"
            >
              {papers.map(p => (
                <option key={p.id} value={p.id}>{p.title} ({p.question_count} سؤال)</option>
              ))}
            </select>
          )}
          {files.length > 0 && (
            <div className="flex items-center gap-2 text-[11px] text-royal-deep bg-ivory rounded-lg px-2.5 py-1.5">
              <Camera className="w-3.5 h-3.5" /> {files.length} صورة جاهزة للإرسال
              <button onClick={() => setFiles([])} aria-label="إزالة الصور" className="mr-auto text-muted hover:text-royal-deep">
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
          <div className="flex items-end gap-2">
            <label className="w-10 h-10 shrink-0 rounded-xl border border-royal-deep/15 flex items-center justify-center cursor-pointer hover:bg-ivory" title="إرفاق صور الورقة">
              <Camera className="w-4 h-4 text-royal-deep" />
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                multiple
                capture="environment"
                className="hidden"
                onChange={e => setFiles(Array.from(e.target.files || []))}
              />
            </label>
            <textarea
              value={text}
              onChange={e => setText(e.target.value)}
              rows={1}
              placeholder="اكتب رسالة (اختياري)"
              className="flex-1 border border-royal-deep/15 rounded-xl px-3 py-2 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-royal/30"
            />
            <Button onClick={send} loading={sending} disabled={!files.length && !text.trim()} className="h-10">
              <Send className="w-4 h-4" /> إرسال
            </Button>
          </div>
        </section>
      </main>
    </div>
  );
}
