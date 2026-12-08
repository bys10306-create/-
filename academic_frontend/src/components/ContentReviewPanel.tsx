import { useEffect, useState } from 'react';
import { Button } from './Button';
import { Badge } from './Badge';
import { Modal } from './Modal';
import { examPapersApi } from '../services/api';
import type { PaperContent, ReviewStatus } from '../types/exam-paper';
import { CheckCircle2, Eye, PencilLine, ShieldCheck, XCircle } from 'lucide-react';
import toast from 'react-hot-toast';

const STATUS_LABELS: Record<ReviewStatus, string> = {
  pending: 'بانتظار المراجعة',
  approved: 'معتمد',
  rejected: 'مرفوض',
  edited: 'معدّل يدوياً',
};

const STATUS_VARIANTS: Record<ReviewStatus, 'default' | 'success' | 'warning' | 'danger' | 'info'> = {
  pending: 'warning',
  approved: 'success',
  rejected: 'danger',
  edited: 'info',
};

const STATUS_DOT: Record<ReviewStatus, string> = {
  pending: 'bg-amber-500',
  approved: 'bg-green-500',
  rejected: 'bg-red-500',
  edited: 'bg-blue-500',
};

export function reviewStatusOf(content?: PaperContent): ReviewStatus {
  return (content?.review_status as ReviewStatus) || 'pending';
}

export function contentReviewDot(content?: PaperContent): string {
  return STATUS_DOT[reviewStatusOf(content)];
}

interface ContentReviewPanelProps {
  content?: PaperContent;
  onReviewed: () => void | Promise<void>;
}

/**
 * Human-in-the-loop review for a single AI generated content block:
 * approve, reject with a reason, or edit the content manually.
 */
export function ContentReviewPanel({ content, onReviewed }: ContentReviewPanelProps) {
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [showEdit, setShowEdit] = useState(false);
  const [draft, setDraft] = useState('{}');
  const [showAiVersion, setShowAiVersion] = useState(false);

  useEffect(() => {
    setNote(content?.review_note || '');
    setShowAiVersion(false);
  }, [content?.id, content?.review_status, content?.review_note]);

  useEffect(() => {
    if (showEdit && content) {
      setDraft(JSON.stringify(content.content_data ?? {}, null, 2));
    }
  }, [showEdit, content]);

  if (!content) return null;

  const status = reviewStatusOf(content);
  const wasEdited = status === 'edited' && content.ai_content_data !== null;

  const run = async (action: () => Promise<PaperContent>, successMessage: string) => {
    try {
      setBusy(true);
      await action();
      toast.success(successMessage);
      await onReviewed();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'فشل تنفيذ الإجراء');
    } finally {
      setBusy(false);
    }
  };

  const handleApprove = () =>
    run(
      () => examPapersApi.approveContent(content.id, note.trim() || undefined),
      'تم اعتماد المحتوى',
    );

  const handleReject = () => {
    if (!note.trim()) {
      toast.error('يرجى كتابة سبب الرفض');
      return;
    }
    return run(() => examPapersApi.rejectContent(content.id, note.trim()), 'تم رفض المحتوى');
  };

  const handleSaveEdit = () => {
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(draft);
    } catch {
      toast.error('صيغة JSON غير صحيحة');
      return;
    }
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      toast.error('المحتوى يجب أن يكون كائن JSON');
      return;
    }
    return run(
      () => examPapersApi.editContent(content.id, parsed, note.trim() || undefined),
      'تم حفظ التعديل',
    );
  };

  return (
    <div className="bg-pure rounded-xl border border-royal-deep/10 p-4 mb-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-royal" />
          <span className="text-sm font-semibold text-royal-deep">مراجعة المحتوى قبل النشر</span>
          <Badge variant={STATUS_VARIANTS[status]}>{STATUS_LABELS[status]}</Badge>
          {content.reviewed_at && (
            <span className="text-xs text-muted">
              آخر مراجعة: {new Date(content.reviewed_at).toLocaleString('ar-EG')}
            </span>
          )}
        </div>
        {wasEdited && (
          <Button variant="ghost" size="sm" onClick={() => setShowAiVersion(value => !value)}>
            <Eye className="w-4 h-4" />
            {showAiVersion ? 'إخفاء نسخة الذكاء الاصطناعي' : 'عرض نسخة الذكاء الاصطناعي'}
          </Button>
        )}
      </div>

      {showAiVersion && wasEdited && (
        <pre
          dir="ltr"
          className="mt-3 max-h-64 overflow-auto bg-ivory border border-royal-deep/10 rounded-lg p-3 text-xs text-royal-deep/80 whitespace-pre-wrap"
        >
          {JSON.stringify(content.ai_content_data, null, 2)}
        </pre>
      )}

      <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center">
        <input
          value={note}
          onChange={event => setNote(event.target.value)}
          placeholder="ملاحظة للمراجعة (مطلوبة عند الرفض)"
          className="flex-1 border border-royal-deep/15 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-royal/30"
        />
        <div className="flex items-center gap-2">
          <Button size="sm" onClick={handleApprove} loading={busy} variant="secondary">
            <CheckCircle2 className="w-4 h-4" />
            اعتماد
          </Button>
          <Button size="sm" onClick={handleReject} loading={busy} variant="danger">
            <XCircle className="w-4 h-4" />
            رفض
          </Button>
          <Button size="sm" onClick={() => setShowEdit(true)} loading={busy}>
            <PencilLine className="w-4 h-4" />
            تعديل
          </Button>
        </div>
      </div>

      {content.review_note && status !== 'pending' && (
        <p className="mt-2 text-xs text-muted">ملاحظة المراجعة: {content.review_note}</p>
      )}

      <Modal
        isOpen={showEdit}
        onClose={() => setShowEdit(false)}
        title="تعديل المحتوى يدوياً"
        description="سيتم حفظ نسختك بدلاً من مخرجات الذكاء الاصطناعي، مع الاحتفاظ بالنسخة الأصلية للمراجعة"
        size="xl"
      >
        <textarea
          dir="ltr"
          value={draft}
          onChange={event => setDraft(event.target.value)}
          className="w-full h-80 border border-royal-deep/15 rounded-lg p-3 font-mono text-xs focus:outline-none focus:ring-2 focus:ring-royal/30"
        />
        <div className="mt-4 flex items-center justify-end gap-2">
          <Button variant="secondary" onClick={() => setShowEdit(false)}>
            إلغاء
          </Button>
          <Button onClick={handleSaveEdit} loading={busy}>
            حفظ التعديل
          </Button>
        </div>
      </Modal>
    </div>
  );
}
