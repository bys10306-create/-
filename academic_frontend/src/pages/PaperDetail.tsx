import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import { useState, useEffect } from 'react';
import {
  ArrowRight, FileText, Loader2, AlertCircle, Sparkles,
  ListOrdered, Brain, BookOpen, Image as ImageIcon, Video,
  HelpCircle, Layers, Volume2, FileText as OriginalTextIcon, Download,
} from 'lucide-react';
import { useExamPaper, usePaperContents, useProcessPaper } from '../hooks/useExamPapers';
import { examPapersApi } from '../services/api';
import { AppHeader } from '../components/AppHeader';
import { Button } from '../components/Button';
import { Badge } from '../components/Badge';
import { Card, CardContent } from '../components/Card';
import { Modal } from '../components/Modal';
import { Summary } from '../components/Summary';
import { MindMap } from '../components/MindMap';
import { Explanation } from '../components/Explanation';
import { Illustrations } from '../components/Illustrations';
import { VideoScript } from '../components/VideoScript';
import { Quiz } from '../components/Quiz';
import { Flashcards } from '../components/Flashcards';
import { Narration } from '../components/Narration';
import { ContentProtection, ProtectionNoticeBar } from '../components/ContentProtection';
import { ContentReviewPanel, contentReviewDot } from '../components/ContentReviewPanel';
import { HandwrittenGrading } from '../components/HandwrittenGrading';
import { useAuth } from '../context/AuthContext';
import type { ContentType } from '../types/exam-paper';
import toast from 'react-hot-toast';

const CONTENT_TABS: { value: ContentType; label: string; icon: React.ReactNode }[] = [
  { value: 'summary', label: 'الملخص', icon: <ListOrdered className="w-4 h-4" /> },
  { value: 'mind_map', label: 'الخريطة الذهنية', icon: <Brain className="w-4 h-4" /> },
  { value: 'explanation', label: 'الشرح', icon: <BookOpen className="w-4 h-4" /> },
  { value: 'illustration', label: 'الرسوم التوضيحية', icon: <ImageIcon className="w-4 h-4" /> },
  { value: 'video_script', label: 'سيناريو الفيديو', icon: <Video className="w-4 h-4" /> },
  { value: 'quiz', label: 'اختبار تدريبي', icon: <HelpCircle className="w-4 h-4" /> },
  { value: 'flashcards', label: 'بطاقات تعليمية', icon: <Layers className="w-4 h-4" /> },
  { value: 'narration', label: 'نص سردي صوتي', icon: <Volume2 className="w-4 h-4" /> },
];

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

const PROCESSABLE_TYPES: ContentType[] = CONTENT_TABS.map(t => t.value);

export function PaperDetail() {
  const { id } = useParams<{ id: string }>();
  const paperId = id ? parseInt(id) : null;
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const { paper, loading, error, refetch } = useExamPaper(paperId);
  const { contents, loading: contentsLoading, refetch: refetchContents } = usePaperContents(paperId);
  const { process, processing } = useProcessPaper();
  const { user } = useAuth();

  const requestedTab = CONTENT_TABS.find(tab => tab.value === searchParams.get('tab'))?.value;
  const [activeTab, setActiveTab] = useState<ContentType>(requestedTab || 'summary');
  const [selectedTypes, setSelectedTypes] = useState<ContentType[]>(PROCESSABLE_TYPES);
  const [showProcessModal, setShowProcessModal] = useState(false);
  const [showOriginalText, setShowOriginalText] = useState(false);
  const [originalText, setOriginalText] = useState<string | null>(null);
  const [textLoading, setTextLoading] = useState(false);
  const [exporting, setExporting] = useState(false);

  const getContent = (type: ContentType) => {
    return contents.find(c => c.content_type === type);
  };

  // Teachers grade students' handwritten sheets against this paper's quiz.
  const quizQuestions = ((getContent('quiz')?.content_data as { questions?: { question: string }[] } | undefined)
    ?.questions) || [];
  const canGradeHandwritten =
    (user?.role === 'teacher' || user?.role === 'admin') && quizQuestions.length > 0;

  useEffect(() => {
    if (paper?.status === 'processing') {
      const interval = setInterval(refetch, 5000);
      return () => clearInterval(interval);
    }
  }, [paper?.status, refetch]);

  const handleProcess = async (types: ContentType[]) => {
    if (!paperId) return;
    try {
      toast.loading('جاري المعالجة...', { id: 'process' });
      await process(paperId, types);
      toast.success('تم بدء المعالجة', { id: 'process' });
      await refetch();
      await refetchContents();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'فشل في المعالجة', { id: 'process' });
    }
  };

  const handleRegenerate = async (type: ContentType) => {
    if (!paperId) return;
    try {
      toast.loading('جاري إعادة التوليد...', { id: 'regenerate' });
      await process(paperId, [type]);
      toast.success('تم إعادة التوليد', { id: 'regenerate' });
      await refetchContents();
      await refetch();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'فشل في إعادة التوليد', { id: 'regenerate' });
    }
  };

  const handleViewOriginalText = async () => {
    if (!paperId) return;
    setShowOriginalText(true);
    setTextLoading(true);
    setOriginalText(null);
    try {
      const text = await examPapersApi.getOriginalText(paperId);
      setOriginalText(text);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'فشل في تحميل النص الأصلي');
      setShowOriginalText(false);
    } finally {
      setTextLoading(false);
    }
  };

  const handleExport = async (type: ContentType) => {
    if (!paperId) return;
    try {
      setExporting(true);
      const blob = await examPapersApi.exportContent(paperId, type);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${paper?.title || 'ملزمة'}_${type}.md`.replace(/ /g, '_');
      a.click();
      URL.revokeObjectURL(url);
      toast.success('تم التصدير بنجاح');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'فشل في التصدير');
    } finally {
      setExporting(false);
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / 1024 / 1024).toFixed(1) + ' MB';
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-royal" />
      </div>
    );
  }

  if (error || !paper) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center">
        <AlertCircle className="w-16 h-16 text-red-500 mb-4" />
        <h2 className="text-2xl font-bold text-royal-deep mb-2">لم يتم العثور على الملزمة</h2>
        <p className="text-muted mb-6">{error || 'الملزمة غير موجودة'}</p>
        <Button onClick={() => navigate('/')}>العودة للقائمة</Button>
      </div>
    );
  }

  return (
    <div className="min-h-screen">
      <AppHeader active="papers" />

      <main className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10">
        {/* Paper banner */}
        <section className="mb-4 rounded-2xl bg-pure border border-royal-deep/10 shadow-card-clean p-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              onClick={() => navigate('/papers')}
              className="w-8 h-8 rounded-xl bg-ivory text-royal-deep hover:bg-ivoryWarm flex items-center justify-center shrink-0"
              aria-label="رجوع"
            >
              <ArrowRight className="w-4 h-4" />
            </button>
            <div className="w-9 h-9 rounded-xl bg-royal-deep text-gold-light flex items-center justify-center shrink-0">
              <FileText className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <h1 className="text-sm font-black text-royal-deep font-display truncate">{paper.title}</h1>
              <div className="flex items-center gap-2 mt-0.5 flex-wrap">
                <Badge variant={STATUS_VARIANTS[paper.status] || 'default'} dot>
                  {STATUS_LABELS[paper.status] || paper.status}
                </Badge>
                <span className="text-[10px] text-muted">{paper.file_name} · {formatFileSize(paper.file_size)}</span>
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <Button variant="secondary" size="sm" onClick={handleViewOriginalText} className="gap-1.5">
              <OriginalTextIcon className="w-4 h-4" />
              النص الأصلي
            </Button>
            {paper.status === 'uploaded' || paper.status === 'failed' ? (
              <Button size="sm" variant="gold" onClick={() => setShowProcessModal(true)} loading={processing} className="gap-1.5">
                <Sparkles className="w-4 h-4" />
                توليد المحتوى
              </Button>
            ) : paper.status === 'completed' ? (
              <Button variant="secondary" size="sm" onClick={() => handleExport(activeTab)} loading={exporting} className="gap-1.5">
                <Download className="w-4 h-4" />
                تصدير
              </Button>
            ) : paper.status === 'processing' ? (
              <div className="flex items-center gap-2 text-royal text-xs font-bold">
                <Loader2 className="w-4 h-4 animate-spin" />
                جاري المعالجة...
              </div>
            ) : null}
          </div>
        </section>
        {paper.status === 'uploaded' && (
          <Card className="mb-6 bg-royal-tint border-royal-deep/10">
            <div className="flex items-center gap-4">
              <div className="w-12 h-12 rounded-xl bg-royal-tint flex items-center justify-center flex-shrink-0">
                <Sparkles className="w-6 h-6 text-royal" />
              </div>
              <div className="flex-1">
                <h3 className="font-semibold text-royal-deep">هذه الملزمة لم تُعالج بعد</h3>
                <p className="text-sm text-royal">
                  اضغط على "توليد المحتوى" لإنشاء الملخص، الخريطة الذهنية، الشرح، الرسوم التوضيحية،
                  سيناريو الفيديو، اختبار تدريبي، بطاقات تعليمية، والنص السردي.
                </p>
              </div>
              <Button onClick={() => setShowProcessModal(true)} loading={processing}>
                <Sparkles className="w-4 h-4 ml-2" />
                توليد المحتوى
              </Button>
            </div>
          </Card>
        )}

        {paper.status === 'processing' && (
          <Card className="mb-6">
            <div className="flex items-center gap-4">
              <Loader2 className="w-8 h-8 animate-spin text-royal" />
              <div>
                <h3 className="font-semibold text-royal-deep">جاري معالجة الملزمة</h3>
                <p className="text-sm text-muted">يتم استخراج النص وإنشاء المحتوى، قد يستغرق هذا بعض الوقت...</p>
              </div>
            </div>
          </Card>
        )}

        {/* Content Tabs */}
        <div className="flex flex-wrap gap-2 mb-6 bg-pure p-2 rounded-2xl border border-royal-deep/10 shadow-card-clean">
          {CONTENT_TABS.map(tab => {
            const content = getContent(tab.value);
            return (
              <button
                key={tab.value}
                onClick={() => setActiveTab(tab.value)}
                className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold transition-colors ${
                  activeTab === tab.value
                    ? 'bg-royal-deep text-pure'
                    : 'text-royal-deep/70 hover:bg-ivory'
                } ${!content && paper.status === 'completed' ? 'opacity-50' : ''}`}
              >
                {tab.icon}
                {tab.label}
                {content && (
                  <span className={`w-2 h-2 rounded-full ${
                    activeTab === tab.value ? 'bg-pure' : contentReviewDot(content)
                  }`} />
                )}
              </button>
            );
          })}
        </div>

        {/* Content Area */}
        {contentsLoading ? (
          <Card className="flex items-center justify-center py-16">
            <Loader2 className="w-8 h-8 animate-spin text-royal" />
          </Card>
        ) : paper.status === 'completed' ? (
          <ContentProtection
            watermarkText={`@${'مستخدم'} · ${paper.title}`}
            onViolation={(type) => {
              if (type === 'screenshot' || type === 'copy' || type === 'context') {
                toast.error('هذا المحتوى محمي — يُمنع التصوير أو النسخ');
              }
            }}
          >
            <div className="mb-4">
              <ProtectionNoticeBar />
            </div>
            <ContentReviewPanel content={getContent(activeTab)} onReviewed={refetchContents} />
            {(() => {
            const content = getContent(activeTab);
            if (!content) {
              return (
                <Card className="text-center py-12">
                  <Sparkles className="w-12 h-12 text-royal/25 mx-auto mb-3" />
                  <h3 className="text-lg font-medium text-royal-deep mb-1">
                    لا يوجد {CONTENT_TABS.find(t => t.value === activeTab)?.label} لهذه الملزمة
                  </h3>
                  <p className="text-muted mb-4">يمكنك إعادة توليد هذا النوع من المحتوى</p>
                  <Button onClick={() => handleRegenerate(activeTab)} loading={processing}>
                    <Sparkles className="w-4 h-4 ml-2" />
                    توليد {CONTENT_TABS.find(t => t.value === activeTab)?.label}
                  </Button>
                </Card>
              );
            }

            const onRegenerate = () => handleRegenerate(activeTab);

            switch (activeTab) {
              case 'summary':
                return <Card><Summary data={content.content_data as any} onRegenerate={onRegenerate} loading={processing} /></Card>;
              case 'mind_map':
                return <Card><MindMap data={content.content_data as any} onRegenerate={onRegenerate} loading={processing} /></Card>;
              case 'explanation':
                return <Card><Explanation data={content.content_data as any} onRegenerate={onRegenerate} loading={processing} /></Card>;
              case 'illustration':
                return <Card><Illustrations data={content.content_data as any} onRegenerate={onRegenerate} loading={processing} /></Card>;
              case 'video_script':
                return <Card><VideoScript data={content.content_data as any} onRegenerate={onRegenerate} loading={processing} /></Card>;
              case 'quiz':
                return <Card><Quiz data={content.content_data as any} onRegenerate={onRegenerate} loading={processing} paperId={paperId} /></Card>;
              case 'flashcards':
                return <Card><Flashcards data={content.content_data as any} onRegenerate={onRegenerate} loading={processing} /></Card>;
              case 'narration':
                return <Card><Narration data={content.content_data as any} onRegenerate={onRegenerate} loading={processing} /></Card>;
              default:
                return null;
            }
          })()}
          </ContentProtection>
        ) : (
          <Card className="text-center py-16">
            <Sparkles className="w-16 h-16 text-royal/25 mx-auto mb-4" />
            <h3 className="text-xl font-bold text-royal-deep mb-2">لا يوجد محتوى بعد</h3>
            <p className="text-muted mb-6">
              {paper.status === 'uploaded' ? 'قم بتوليد المحتوى لعرض الملخص والمخططات' : 'حدث خطأ أثناء المعالجة، حاول مرة أخرى'}
            </p>
            <Button onClick={() => setShowProcessModal(true)} loading={processing}>
              <Sparkles className="w-4 h-4 ml-2" />
              توليد المحتوى
            </Button>
          </Card>
        )}

        {canGradeHandwritten && paperId && (
          <HandwrittenGrading paperId={paperId} quizQuestions={quizQuestions} />
        )}
      </main>

      {/* Process Modal */}
      <Modal
        isOpen={showProcessModal}
        onClose={() => setShowProcessModal(false)}
        title="توليد المحتوى"
        description="اختر أنواع المحتوى المراد إنشاؤها لهذه الملزمة"
        size="lg"
      >
        <div className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-2">
            {PROCESSABLE_TYPES.map((type) => {
              const tab = CONTENT_TABS.find(t => t.value === type)!;
              return (
                <label
                  key={type}
                  className={`relative flex items-center p-4 border-2 rounded-xl cursor-pointer transition-all ${
                    selectedTypes.includes(type)
                      ? 'border-royal bg-royal-tint'
                      : 'border-royal-deep/15 hover:border-royal/30'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={selectedTypes.includes(type)}
                    onChange={(e) => {
                      if (e.target.checked) {
                        setSelectedTypes(prev => [...prev, type]);
                      } else {
                        setSelectedTypes(prev => prev.filter(t => t !== type));
                      }
                    }}
                    className="sr-only"
                  />
                  <div className="flex items-center gap-3 w-full">
                    <span className="text-royal">{tab.icon}</span>
                    <span className="font-medium text-royal-deep">{tab.label}</span>
                  </div>
                  {selectedTypes.includes(type) && (
                    <div className="absolute top-2 left-2 w-5 h-5 rounded-full bg-royal flex items-center justify-center">
                      <svg className="w-3 h-3 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                      </svg>
                    </div>
                  )}
                </label>
              );
            })}
          </div>

          <div className="flex justify-end gap-3 pt-4 border-t border-royal-deep/10">
            <Button variant="secondary" onClick={() => setShowProcessModal(false)} disabled={processing}>
              إلغاء
            </Button>
            <Button
              onClick={() => {
                if (selectedTypes.length === 0) {
                  toast.error('يرجى اختيار نوع محتوى واحد على الأقل');
                  return;
                }
                setShowProcessModal(false);
                handleProcess(selectedTypes);
              }}
              loading={processing}
              disabled={selectedTypes.length === 0}
            >
              بدء المعالجة
            </Button>
          </div>
        </div>
      </Modal>

      {/* Original Text Modal */}
      <Modal
        isOpen={showOriginalText}
        onClose={() => setShowOriginalText(false)}
        title="النص الأصلي"
        description="النص المستخرج من ملف الملزمة"
        size="xl"
      >
        {textLoading ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="w-8 h-8 animate-spin text-royal" />
          </div>
        ) : originalText ? (
          <ContentProtection>
            <CardContent>
              <pre className="whitespace-pre-wrap font-sans text-royal-deep/80 leading-relaxed text-sm max-h-[60vh] overflow-y-auto">
                {originalText}
              </pre>
              <div className="flex justify-end mt-4 pt-4 border-t border-royal-deep/10">
                <Button variant="secondary" onClick={() => handleExport('summary')} loading={exporting}>
                  <Download className="w-4 h-4 ml-2" />
                  تصدير
                </Button>
              </div>
            </CardContent>
          </ContentProtection>
        ) : (
          <div className="text-center py-8 text-muted">لا يوجد نص مستخرج</div>
        )}
      </Modal>
    </div>
  );
}