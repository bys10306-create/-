import { Plus, Search, Filter, Eye, Trash2, Loader2, RefreshCw, FileText, X, Download } from 'lucide-react';
import { useState, useEffect } from 'react';
import { useExamPapers, useProcessPaper } from '../hooks/useExamPapers';
import { examPapersApi } from '../services/api';
import { Button } from '../components/Button';
import { Input } from '../components/Input';
import { Card, CardContent } from '../components/Card';
import { Badge } from '../components/Badge';
import { Modal } from '../components/Modal';
import { AppHeader } from '../components/AppHeader';
import { StepProgress } from '../components/Progress';
import { Dropzone } from '../components/Dropzone';
import type { ExamPaper, ContentType } from '../types/exam-paper';
import toast from 'react-hot-toast';

const CONTENT_TYPES: { value: ContentType; label: string; icon: string }[] = [
  { value: 'summary', label: 'تلخيص', icon: '📝' },
  { value: 'mind_map', label: 'خريطة ذهنية', icon: '🧠' },
  { value: 'explanation', label: 'شرح', icon: '📖' },
  { value: 'illustration', label: 'رسوم توضيحية', icon: '🎨' },
  { value: 'video_script', label: 'سيناريو فيديو', icon: '🎬' },
  { value: 'quiz', label: 'اختبار تدريبي', icon: '📝' },
  { value: 'flashcards', label: 'بطاقات تعليمية', icon: '🃏' },
  { value: 'narration', label: 'نص صوتي', icon: '🔊' },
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

export function ExamPapersList() {
  const { papers, loading, refetch, uploadPaper, deletePaper } = useExamPapers();
  const { process, processing, error: processError } = useProcessPaper();

  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [tagFilter, setTagFilter] = useState<string>('');
  const [allTags, setAllTags] = useState<string[]>([]);
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [showProcessModal, setShowProcessModal] = useState<ExamPaper | null>(null);
  const [selectedContentTypes, setSelectedContentTypes] = useState<ContentType[]>(
    CONTENT_TYPES.map(c => c.value)
  );
  const [uploadTitle, setUploadTitle] = useState('');
  const [uploadDescription, setUploadDescription] = useState('');
  const [uploadTags, setUploadTags] = useState('');
  const [uploadFiles, setUploadFiles] = useState<File[]>([]);

  useEffect(() => {
    examPapersApi.getTags().then(setAllTags).catch(() => {});
  }, [papers]);

  const filteredPapers = papers.filter(paper => {
    const matchesSearch = paper.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      paper.file_name.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesStatus = !statusFilter || paper.status === statusFilter;
    const paperTags = (paper.tags || '').split(',').map(t => t.trim()).filter(Boolean);
    const matchesTag = !tagFilter || paperTags.includes(tagFilter);
    return matchesSearch && matchesStatus && matchesTag;
  });

  const handleUploadFiles = (files: File[]) => {
    setUploadFiles(files);
    if (files.length > 0 && !uploadTitle) {
      setUploadTitle(files[0].name.replace(/\.[^/.]+$/, ''));
    }
  };

  const handleUploadSubmit = async () => {
    if (uploadFiles.length === 0) {
      toast.error('يرجى اختيار ملف');
      return;
    }
    if (!uploadTitle.trim()) {
      toast.error('يرجى إدخال عنوان للملزمة');
      return;
    }

    try {
      await uploadPaper(uploadFiles[0], uploadTitle, uploadDescription, uploadTags);
      toast.success('تم رفع الملزمة بنجاح');
      setShowUploadModal(false);
      setUploadFiles([]);
      setUploadTitle('');
      setUploadDescription('');
      setUploadTags('');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'فشل في رفع الملزمة');
    }
  };

  const handleProcessClick = (paper: ExamPaper) => {
    setShowProcessModal(paper);
    setSelectedContentTypes(CONTENT_TYPES.map(c => c.value));
  };

  const handleProcessSubmit = async () => {
    if (!showProcessModal) return;
    if (selectedContentTypes.length === 0) {
      toast.error('يرجى اختيار نوع محتوى واحد على الأقل');
      return;
    }

    try {
      await process(showProcessModal.id, selectedContentTypes);
      toast.success('تم بدء المعالجة');
      setShowProcessModal(null);
      refetch();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'فشل في بدء المعالجة');
    }
  };

  const handleExportAll = async (paper: ExamPaper) => {
    if (!paper) return;
    try {
      const blob = await examPapersApi.exportContent(paper.id, 'summary');
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${paper.title}_ملف_تصدير.md`.replace(/ /g, '_');
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'فشل في التصدير');
    }
  };

  const handleDelete = async (id: number) => {
    if (window.confirm('هل أنت متأكد من حذف هذه الملزمة؟')) {
      try {
        await deletePaper(id);
        toast.success('تم حذف الملزمة');
      } catch (err) {
        toast.error(err instanceof Error ? err.message : 'فشل في الحذف');
      }
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / 1024 / 1024).toFixed(1) + ' MB';
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('ar-SA', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  return (
    <div className="min-h-screen">
      <AppHeader active="papers" />

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10">
        <section className="mb-4 rounded-3xl royal-academic-grid text-pure p-4 sm:p-6 shadow-royal-hero border border-gold/40 flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="px-2.5 py-0.5 rounded-full bg-gold/20 border border-gold/50 text-gold-light text-[10px] font-extrabold">
              الملازم الذكية
            </span>
            <h1 className="text-lg sm:text-xl font-black font-display mt-2">حوّل ملزمتك إلى منصة تعلّم متكاملة</h1>
            <p className="text-[11px] text-blue-200 mt-1">
              تلخيص، خرائط ذهنية، شروحات، اختبارات مصححة تلقائياً، وبطاقات حفظ — من ملف واحد.
            </p>
          </div>
          <Button size="sm" variant="gold" onClick={() => setShowUploadModal(true)}>
            <Plus className="w-4 h-4" />
            إضافة ملزمة جديدة
          </Button>
        </section>
        {/* Search and Filter */}
        <div className="flex flex-col lg:flex-row gap-4 mb-6">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gold-dark" />
            <Input
              placeholder="البحث في الملازم..."
              value={searchQuery}
              onChange={(e: React.ChangeEvent<HTMLInputElement>) => setSearchQuery(e.target.value)}
              className="pl-10"
            />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Filter className="w-5 h-5 text-gold-dark" />
            <select
              value={statusFilter}
              onChange={(e: React.ChangeEvent<HTMLSelectElement>) => setStatusFilter(e.target.value)}
              className="input py-2 px-3 text-sm w-auto min-w-[9rem]"
            >
              <option value="">جميع الحالات</option>
              <option value="uploaded">مُرفَع</option>
              <option value="processing">قيد المعالجة</option>
              <option value="completed">مكتمل</option>
              <option value="failed">فشل</option>
            </select>
            {allTags.length > 0 && (
              <select
                value={tagFilter}
                onChange={(e: React.ChangeEvent<HTMLSelectElement>) => setTagFilter(e.target.value)}
                className="input py-2 px-3 text-sm w-auto min-w-[9rem]"
              >
                <option value="">كل الوسوم</option>
                {allTags.map(tag => <option key={tag} value={tag}>{tag}</option>)}
              </select>
            )}
            <Button variant="secondary" onClick={refetch} disabled={loading}>
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            </Button>
          </div>
        </div>

        {/* Papers List */}
        {loading ? (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map(i => (
              <Card key={i} className="animate-pulse">
                <CardContent>
                  <div className="h-6 bg-royal-deep/10 rounded w-3/4 mb-4" />
                  <div className="h-4 bg-royal-deep/10 rounded w-1/2 mb-2" />
                  <div className="h-4 bg-royal-deep/10 rounded w-1/3" />
                </CardContent>
              </Card>
            ))}
          </div>
        ) : filteredPapers.length === 0 ? (
          <Card className="text-center py-12">
            <div className="mx-auto w-16 h-16 rounded-full bg-royal-tint flex items-center justify-center mb-4">
              <FileText className="w-8 h-8 text-royal/60" />
            </div>
            <h3 className="text-lg font-bold text-royal-deep mb-1">لا توجد ملازم</h3>
            <p className="text-muted mb-4">
              {searchQuery || statusFilter || tagFilter ? 'لم يتم العثور على ملازم مطابقة للبحث' : 'ابدأ بإضافة ملزمة جديدة'}
            </p>
            {!searchQuery && !statusFilter && !tagFilter && (
              <Button onClick={() => setShowUploadModal(true)}>
                <Plus className="w-4 h-4 ml-2" />
                إضافة ملزمة أولى
              </Button>
            )}
          </Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {filteredPapers.map(paper => {
              const paperTags = (paper.tags || '').split(',').map(t => t.trim()).filter(Boolean);
              return (
                <Card key={paper.id} variant="elevated">
                  <CardContent>
                    <div className="flex items-start justify-between gap-2 mb-3">
                      <div className="flex-1 min-w-0">
                        <h3 className="font-bold text-royal-deep truncate">{paper.title}</h3>
                        <p className="text-xs text-muted truncate">{paper.file_name}</p>
                      </div>
                      <Badge variant={STATUS_VARIANTS[paper.status] || 'default'} dot>
                        {STATUS_LABELS[paper.status] || paper.status}
                      </Badge>
                    </div>

                    {paperTags.length > 0 && (
                      <div className="flex flex-wrap gap-1 mb-3">
                        {paperTags.map((tag, i) => (
                          <button
                            key={i}
                            onClick={() => setTagFilter(tag)}
                            className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-gold-champagne text-gold-dark border border-gold/30 hover:bg-gold/20"
                          >
                            #{tag}
                          </button>
                        ))}
                      </div>
                    )}

                    <div className="space-y-2 text-xs text-royal-deep/70 mb-4">
                      <div className="flex items-center gap-2">
                        <span className="w-16 text-muted">الحجم:</span>
                        <span>{formatFileSize(paper.file_size)}</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="w-16 text-muted">النوع:</span>
                        <span>{paper.file_type.toUpperCase()}</span>
                      </div>
                      {paper.page_count && (
                        <div className="flex items-center gap-2">
                          <span className="w-16 text-muted">الصفحات:</span>
                          <span>{paper.page_count}</span>
                        </div>
                      )}
                      <div className="flex items-center gap-2">
                        <span className="w-16 text-muted">التاريخ:</span>
                        <span>{formatDate(paper.created_at)}</span>
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-2">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => handleProcessClick(paper)}
                        disabled={paper.status === 'processing' || paper.status === 'completed'}
                        className="flex-1 min-w-[100px]"
                      >
                        {paper.status === 'processing' ? (
                          <>
                            <Loader2 className="w-4 h-4 animate-spin ml-1" />
                            قيد المعالجة
                          </>
                        ) : paper.status === 'completed' ? (
                          'مُعالج'
                        ) : (
                          'معالجة'
                        )}
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => window.open(`/papers/${paper.id}`, '_blank')}
                        className="flex-1 min-w-[100px]"
                      >
                        <Eye className="w-4 h-4 ml-1" />
                        عرض
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleExportAll(paper)}
                        title="تصدير"
                        className="text-gold-dark hover:bg-gold-champagne"
                      >
                        <Download className="w-4 h-4" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleDelete(paper.id)}
                        className="text-red-600 hover:bg-red-50"
                      >
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        )}

        {/* Upload Modal */}
        <Modal
          isOpen={showUploadModal}
          onClose={() => setShowUploadModal(false)}
          title="رفع ملزمة جديدة"
          description="اختر ملف الملزمة أو الكتاب وأدخل البيانات المطلوبة"
          size="lg"
        >
          <div className="space-y-6">
            <Dropzone
              onFilesSelect={handleUploadFiles}
              accept={['.pdf', '.doc', '.docx', '.txt', '.md']}
              maxFiles={1}
              maxSize={50 * 1024 * 1024}
            />

            {uploadFiles.length > 0 && (
              <div className="bg-green-50 border border-green-200 rounded-lg p-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <FileText className="w-6 h-6 text-green-600" />
                    <div>
                      <p className="font-medium text-green-900">{uploadFiles[0].name}</p>
                      <p className="text-sm text-green-700">{formatFileSize(uploadFiles[0].size)}</p>
                    </div>
                  </div>
                  <button
                    onClick={() => setUploadFiles([])}
                    className="text-green-600 hover:text-green-800"
                  >
                    <X className="w-5 h-5" />
                  </button>
                </div>
              </div>
            )}

            <Input
              label="عنوان الملزمة *"
              value={uploadTitle}
              onChange={(e: React.ChangeEvent<HTMLInputElement>) => setUploadTitle(e.target.value)}
              placeholder="مثال: ملزمة رياضيات الصف الثالث - الفصل الأول"
              required
            />

            <div>
              <label className="block text-sm font-medium text-royal-deep mb-1">الوسوم (مفصولة بفاصلة)</label>
              <Input
                value={uploadTags}
                onChange={(e: React.ChangeEvent<HTMLInputElement>) => setUploadTags(e.target.value)}
                placeholder="رياضيات، الصف الثالث، الفصل الأول"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-royal-deep mb-1">الوصف</label>
              <textarea
                value={uploadDescription}
                onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) => setUploadDescription(e.target.value)}
                placeholder="وصف مختصر لمحتوى الملزمة..."
                rows={3}
                className="input"
              />
            </div>

            <div className="flex justify-end gap-3 pt-4 border-t border-royal-deep/10">
              <Button variant="secondary" onClick={() => setShowUploadModal(false)}>
                إلغاء
              </Button>
              <Button onClick={handleUploadSubmit} disabled={uploadFiles.length === 0 || !uploadTitle.trim()}>
                رفع الملزمة
              </Button>
            </div>
          </div>
        </Modal>

        {/* Process Modal */}
        <Modal
          isOpen={!!showProcessModal}
          onClose={() => setShowProcessModal(null)}
          title="معالجة الملزمة"
          description={`اختر أنواع المحتوى المراد إنشاؤها لـ "${showProcessModal?.title}"`}
          size="lg"
        >
          <div className="space-y-6">
            <div>
              <label className="block text-sm font-medium text-royal-deep mb-3">
                أنواع المحتوى المراد إنشاؤها
              </label>
              <div className="grid gap-3 sm:grid-cols-2">
                {CONTENT_TYPES.map(type => (
                  <label
                    key={type.value}
                    className={`relative flex items-center p-4 border-2 rounded-xl cursor-pointer transition-all ${
                      selectedContentTypes.includes(type.value)
                        ? 'border-royal bg-royal-tint'
                        : 'border-royal-deep/15 hover:border-royal/30'
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={selectedContentTypes.includes(type.value)}
                      onChange={(e) => {
                        if (e.target.checked) {
                          setSelectedContentTypes(prev => [...prev, type.value]);
                        } else {
                          setSelectedContentTypes(prev => prev.filter(t => t !== type.value));
                        }
                      }}
                      className="sr-only"
                    />
                    <div className="flex items-center gap-3 w-full">
                      <span className="text-3xl">{type.icon}</span>
                      <span className="font-medium text-royal-deep">{type.label}</span>
                    </div>
                    {selectedContentTypes.includes(type.value) && (
                      <div className="absolute top-2 left-2 w-5 h-5 rounded-full bg-royal flex items-center justify-center">
                        <svg className="w-3 h-3 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                        </svg>
                      </div>
                    )}
                  </label>
                ))}
              </div>
            </div>

            <StepProgress
              steps={[
                { label: 'استخراج النص', completed: false, current: true },
                { label: 'إنشاء المحتوى', completed: false, current: false },
                { label: 'حفظ النتائج', completed: false, current: false },
              ]}
            />

            <div className="flex justify-end gap-3 pt-4 border-t border-royal-deep/10">
              <Button variant="secondary" onClick={() => setShowProcessModal(null)} disabled={processing}>
                إلغاء
              </Button>
              <Button onClick={handleProcessSubmit} loading={processing} disabled={selectedContentTypes.length === 0}>
                بدء المعالجة
              </Button>
            </div>
          </div>
        </Modal>

        {processError && (
          <div className="fixed bottom-4 right-4 z-50" role="alert">
            <div className="bg-red-600 text-white px-4 py-3 rounded-lg shadow-lg flex items-center gap-3">
              <span>{processError}</span>
              <button onClick={() => toast.dismiss()} className="text-white/80 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}