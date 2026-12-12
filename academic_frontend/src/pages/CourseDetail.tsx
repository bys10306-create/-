import { useEffect, useRef, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { coursesApi, reviewsApi } from '../services/api';
import { useAuth } from '../context/AuthContext';
import type { Course, Lesson, Enrollment, LessonProgress, CourseProgressReport } from '../types/course';
import type { PurchaseCheckout } from '../types/marketplace';
import type { ReviewList } from '../types/review';
import { Button } from '../components/Button';
import { Badge } from '../components/Badge';
import { Input } from '../components/Input';
import { Modal } from '../components/Modal';
import { AppHeader } from '../components/AppHeader';
import { ArrowRight, PlayCircle, Plus, Trash2, Video, Link2, Upload, FileText, Clock, GraduationCap, Pencil, Sparkles, Loader2 } from 'lucide-react';
import { ContentProtection, ProtectionNoticeBar } from '../components/ContentProtection';
import toast from 'react-hot-toast';

const LEVEL_LABELS: Record<string, string> = {
  beginner: 'مبتدئ',
  intermediate: 'متوسط',
  advanced: 'متقدم',
};

function getYouTubeEmbed(url: string): string | null {
  if (!url) return null;
  const match = url.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([\w-]{6,})/);
  return match ? `https://www.youtube.com/embed/${match[1]}` : null;
}

export function CourseDetail() {
  const { id } = useParams();
  const courseId = Number(id);
  const navigate = useNavigate();
  const { user } = useAuth();
  const [course, setCourse] = useState<Course | null>(null);
  const [loading, setLoading] = useState(true);
  const [showLesson, setShowLesson] = useState(false);
  const [editingLesson, setEditingLesson] = useState<Lesson | null>(null);
  const [selectedLessonId, setSelectedLessonId] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [canManage, setCanManage] = useState(false);
  const [summarizing, setSummarizing] = useState(false);
  const [videoFile, setVideoFile] = useState<File | null>(null);
  const [enrollment, setEnrollment] = useState<Enrollment | null>(null);
  const [progressReport, setProgressReport] = useState<CourseProgressReport | null>(null);
  const [lessonProgress, setLessonProgress] = useState<Record<number, LessonProgress>>({});
  const [enrolling, setEnrolling] = useState(false);
  const [purchase, setPurchase] = useState<PurchaseCheckout | null>(null);
  const [showPurchase, setShowPurchase] = useState(false);
  const [buying, setBuying] = useState(false);
  const [reviewList, setReviewList] = useState<ReviewList | null>(null);
  const [reviewRating, setReviewRating] = useState(5);
  const [reviewComment, setReviewComment] = useState('');
  const [savingReview, setSavingReview] = useState(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const lastProgressSentAt = useRef(0);

  const [form, setForm] = useState({
    title: '',
    description: '',
    video_url: '',
    video_type: 'link',
    is_free: false,
  });

  const loadCourse = async () => {
    try {
      setLoading(true);
      const data = await coursesApi.get(courseId);
      setCourse(data);
      if (data.lessons && data.lessons.length > 0 && selectedLessonId === null) {
        setSelectedLessonId(data.lessons[0].id);
      }
      setCanManage(
        (user !== null && data.instructor_id === user.id) ||
        user?.role === 'admin'
      );

      if (user && !((user.id === data.instructor_id) || user.role === 'admin')) {
        try {
          const progress = await coursesApi.getMyProgress(courseId);
          setEnrollment(progress);
          setLessonProgress(
            Object.fromEntries(progress.lesson_progress.map(item => [item.lesson_id, item])),
          );
          setProgressReport(await coursesApi.getProgressReport(courseId));
        } catch {
          setEnrollment(null);
          setProgressReport(null);
          setLessonProgress({});
        }
        if (data.price > 0) {
          try {
            setPurchase(await coursesApi.getPurchase(courseId));
          } catch {
            setPurchase(null);
          }
        } else {
          setPurchase(null);
        }
      }
      try {
        setReviewList(await reviewsApi.listCourse(courseId));
      } catch {
        setReviewList(null);
      }
    } catch (e: any) {
      toast.error(e.message || 'فشل تحميل الدورة');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCourse();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [courseId, user?.id, user?.role]);

  const selectedLesson = course?.lessons?.find(l => l.id === selectedLessonId) || null;
  const embedUrl = selectedLesson ? getYouTubeEmbed(selectedLesson.video_url || '') : null;

  useEffect(() => {
    lastProgressSentAt.current = 0;
    videoRef.current = null;
  }, [selectedLessonId]);

  const openAddLesson = () => {
    setEditingLesson(null);
    setVideoFile(null);
    setForm({ title: '', description: '', video_url: '', video_type: 'link', is_free: false });
    setShowLesson(true);
  };

  const openEditLesson = (lesson: Lesson) => {
    setEditingLesson(lesson);
    setVideoFile(null);
    setForm({
      title: lesson.title,
      description: lesson.description || '',
      video_url: lesson.video_url || '',
      video_type: lesson.video_type || 'link',
      is_free: lesson.is_free,
    });
    setShowLesson(true);
  };

  const handleSaveLesson = async () => {
    if (!form.title.trim()) {
      toast.error('أدخل عنوان الدرس');
      return;
    }
    if (!videoFile && !form.video_url.trim() && form.video_type === 'upload') {
      toast.error('اختر ملف الفيديو أو اكتب رابطًا مباشرًا');
      return;
    }

    try {
      setSaving(true);
      let lesson: Lesson;
      if (editingLesson) {
        lesson = await coursesApi.updateLesson(courseId, editingLesson.id, {
          title: form.title.trim(),
          description: form.description.trim() || undefined,
          video_url: form.video_url.trim() || undefined,
          video_type: videoFile ? 'upload' : form.video_type,
          is_free: form.is_free,
        });
        toast.success('تم تحديث الدرس');
      } else {
        lesson = await coursesApi.addLesson(courseId, {
          title: form.title.trim(),
          description: form.description.trim() || undefined,
          video_url: form.video_url.trim() || undefined,
          video_type: videoFile ? 'upload' : form.video_type,
          is_free: form.is_free,
          order: (course?.lessons?.length || 0) + 1,
        });
        setSelectedLessonId(lesson.id);
        toast.success('تمت إضافة الدرس');
      }

      if (videoFile) {
        await coursesApi.uploadLessonVideo(courseId, lesson.id, videoFile);
        toast.success('تم رفع فيديو الدرس');
      }

      setShowLesson(false);
      setVideoFile(null);
      await loadCourse();
    } catch (e: any) {
      toast.error(e.message || 'فشل حفظ الدرس');
    } finally {
      setSaving(false);
    }
  };

  const handleEnroll = async () => {
    try {
      setEnrolling(true);
      const result = await coursesApi.enroll(courseId);
      setEnrollment(result);
      setProgressReport(await coursesApi.getProgressReport(courseId));
      toast.success('تم التسجيل في الدورة');
    } catch (e: any) {
      toast.error(e.message || 'فشل التسجيل في الدورة');
    } finally {
      setEnrolling(false);
    }
  };

  const handlePurchase = async () => {
    try {
      setBuying(true);
      const checkout = await coursesApi.purchase(courseId);
      setPurchase(checkout);
      setShowPurchase(true);
      toast.success(`تم إنشاء فاتورة الدفع ${checkout.invoice.number}`);
    } catch (e: any) {
      toast.error(e.message || 'فشل إنشاء فاتورة الشراء');
    } finally {
      setBuying(false);
    }
  };

  const handleRefreshPurchase = async () => {
    try {
      setBuying(true);
      const result = await coursesApi.getPurchase(courseId);
      setPurchase(result);
      if (result.purchase.status === 'paid') {
        setShowPurchase(false);
        toast.success('تم تأكيد الدفع وفتح الدورة');
        await loadCourse();
      } else {
        toast('لم يصل تأكيد الدفع بعد', { icon: '⏳' });
      }
    } catch (e: any) {
      toast.error(e.message || 'تعذر تحديث حالة الدفع');
    } finally {
      setBuying(false);
    }
  };

  const handleSubmitReview = async () => {
    if (!enrollment) {
      toast.error('سجّل في الدورة قبل التقييم');
      return;
    }
    try {
      setSavingReview(true);
      await reviewsApi.createCourse(courseId, reviewRating, reviewComment.trim() || undefined);
      toast.success('تم حفظ تقييمك');
      setReviewComment('');
      setReviewList(await reviewsApi.listCourse(courseId));
    } catch (e: any) {
      toast.error(e.message || 'تعذر حفظ التقييم');
    } finally {
      setSavingReview(false);
    }
  };

  const persistLessonProgress = async (completed = false) => {
    const video = videoRef.current;
    if (!enrollment || !selectedLesson || !video || !Number.isFinite(video.duration) || video.duration <= 0) return;

    const progressPercent = completed
      ? 100
      : Math.min(99, Math.round((video.currentTime / video.duration) * 100));
    const now = Date.now();
    const elapsedSeconds = lastProgressSentAt.current
      ? Math.max(1, Math.round((now - lastProgressSentAt.current) / 1000))
      : 1;
    lastProgressSentAt.current = now;
    const result = await coursesApi.updateLessonProgress(courseId, selectedLesson.id, {
      progress_percent: progressPercent,
      last_position_seconds: Math.floor(video.currentTime),
      watch_time_seconds: elapsedSeconds,
      completed,
    });
    setLessonProgress(prev => ({ ...prev, [selectedLesson.id]: result }));

    if (completed) {
      try {
        const refreshed = await coursesApi.getMyProgress(courseId);
        setEnrollment(refreshed);
        setProgressReport(await coursesApi.getProgressReport(courseId));
      } catch {
        // Keep the local lesson progress even if the summary refresh fails.
      }
    }
  };

  const handleVideoTimeUpdate = () => {
    if (Date.now() - lastProgressSentAt.current < 10000) return;
    persistLessonProgress(false).catch(() => undefined);
  };

  const handleVideoEnded = () => {
    persistLessonProgress(true).catch(() => undefined);
  };

  const handleVideoLoadedMetadata = () => {
    const video = videoRef.current;
    if (!video) return;
    const saved = lessonProgress[selectedLesson?.id || 0];
    if (saved?.last_position_seconds && saved.last_position_seconds < video.duration - 5) {
      video.currentTime = saved.last_position_seconds;
    }
  };

  const handleDeleteLesson = async (lesson: Lesson) => {
    if (!confirm(`حذف الدرس "${lesson.title}"؟`)) return;
    try {
      await coursesApi.deleteLesson(courseId, lesson.id);
      toast.success('تم حذف الدرس');
      setSelectedLessonId(null);
      loadCourse();
    } catch (e: any) {
      toast.error(e.message || 'فشل حذف الدرس');
    }
  };

  const handleSummarize = async (lesson: Lesson) => {
    if (!lesson.content && !lesson.description) {
      toast.error('هذا الدرس لا يحتوي محتوى نصياً للتلخيص');
      return;
    }
    setSummarizing(true);
    try {
      toast.loading('جاري التلخيص بالذكاء الاصطناعي...', { id: 'summarize' });
      await coursesApi.summarizeLesson(courseId, lesson.id);
      toast.success('تم إنشاء الملخص', { id: 'summarize' });
      await loadCourse();
    } catch (e: any) {
      toast.error(e.message || 'فشل التلخيص', { id: 'summarize' });
    } finally {
      setSummarizing(false);
    }
  };

  const togglePublish = async () => {
    if (!course) return;
    try {
      await coursesApi.update(courseId, { is_published: !course.is_published });
      toast.success(course.is_published ? 'تم إلغاء النشر' : 'تم نشر الدورة');
      loadCourse();
    } catch (e: any) {
      toast.error(e.message || 'فشل تحديث حالة النشر');
    }
  };

  const handleDeleteCourse = async () => {
    if (!confirm('حذف هذه الدورة نهائياً؟')) return;
    try {
      await coursesApi.delete(courseId);
      toast.success('تم حذف الدورة');
      navigate('/courses');
    } catch (e: any) {
      toast.error(e.message || 'فشل حذف الدورة');
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-royal font-bold">جاري التحميل...</div>
      </div>
    );
  }

  if (!course) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <p className="text-muted mb-4">الدورة غير موجودة</p>
          <Button onClick={() => navigate('/courses')}>العودة للدورات</Button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen">
      <AppHeader active="courses" />

      <main className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10">
        <section className="mb-4 rounded-3xl royal-academic-grid text-pure p-4 sm:p-5 border border-gold/40 shadow-royal-hero">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <div className="w-10 h-10 rounded-2xl bg-pure/10 border border-gold/40 flex items-center justify-center text-gold-light shrink-0">
                <GraduationCap className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <h1 className="text-base sm:text-lg font-black font-display truncate">{course.title}</h1>
                <div className="flex items-center gap-2 flex-wrap mt-1">
                  {!course.is_published && <Badge variant="warning">مسودة</Badge>}
                  {course.category && (
                    <span className="px-2 py-0.5 rounded-full bg-pure/10 border border-pure/15 text-[9px] font-bold text-blue-100">
                      {course.category}
                    </span>
                  )}
                  <span className="text-[10px] text-blue-200">
                    {course.lessons.length} درس · {LEVEL_LABELS[course.level || ''] || course.level || 'عام'}
                  </span>
                </div>
              </div>
            </div>

            <div className="flex items-center gap-2 flex-wrap">
              {!canManage && course.is_published && !enrollment && (
                course.price > 0 ? (
                  <Button
                    size="sm"
                    variant="gold"
                    onClick={() => (purchase ? setShowPurchase(true) : handlePurchase())}
                    loading={buying}
                  >
                    {purchase ? 'متابعة الدفع' : `شراء الدورة · ${course.price} د.ع`}
                  </Button>
                ) : (
                  <Button size="sm" variant="gold" onClick={handleEnroll} loading={enrolling}>
                    التسجيل في الدورة
                  </Button>
                )
              )}
              {!canManage && enrollment && (
                <div className="w-40 bg-pure/10 border border-pure/15 rounded-xl px-2.5 py-1.5">
                  <div className="flex justify-between text-[9px] text-blue-200 mb-1">
                    <span>تقدمي</span>
                    <span className="font-bold text-gold-light">{enrollment.progress_percent}%</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-royal/60 overflow-hidden">
                    <div className="h-full bg-gradient-to-l from-gold-light to-gold" style={{ width: `${enrollment.progress_percent}%` }} />
                  </div>
                </div>
              )}
              {canManage && (
                <>
                  <Button variant="secondary" size="sm" className="!bg-pure/10 !text-pure !border-pure/25" onClick={togglePublish}>
                    {course.is_published ? 'إلغاء النشر' : 'نشر الدورة'}
                  </Button>
                  <Button variant="danger" size="sm" onClick={handleDeleteCourse}>
                    <Trash2 className="w-4 h-4" />
                  </Button>
                </>
              )}
              <Button variant="secondary" size="sm" className="!bg-pure/10 !text-pure !border-pure/25" onClick={() => navigate('/courses')}>
                <ArrowRight className="w-4 h-4" />
                الدورات
              </Button>
            </div>
          </div>
        </section>

        <div className="grid lg:grid-cols-3 gap-4">
          {/* Lesson list */}
          <div className="lg:col-span-1 order-2 lg:order-1">
            <div className="bg-pure rounded-3xl border border-royal-deep/10 shadow-card-clean overflow-hidden">
              <div className="flex items-center justify-between px-5 py-4 border-b border-royal-deep/10 bg-ivory/60">
                <h2 className="font-black text-royal-deep font-display">فصول الدرس</h2>
                {canManage && (
                  <Button size="sm" onClick={openAddLesson}>
                    <Plus className="w-4 h-4 ml-1" />
                    درس جديد
                  </Button>
                )}
              </div>
              <div className="divide-y divide-royal-deep/5">
                {course.lessons.length === 0 ? (
                  <div className="p-8 text-center">
                    <Video className="w-10 h-10 text-royal/30 mx-auto mb-3" />
                    <p className="text-muted text-sm">لا توجد دروس بعد</p>
                    {canManage && (
                      <Button size="sm" className="mt-3" onClick={openAddLesson}>
                        أضف أول فيديو
                      </Button>
                    )}
                  </div>
                ) : (
                  course.lessons.map((lesson, index) => (
                    <div
                      key={lesson.id}
                      onClick={() => setSelectedLessonId(lesson.id)}
                      className={`flex items-center gap-3 px-5 py-3 cursor-pointer transition-colors border-r-4 ${
                        selectedLessonId === lesson.id
                          ? 'bg-gold-champagne/60 border-r-gold'
                          : 'border-r-transparent hover:bg-ivory'
                      }`}
                    >
                      <div className="flex-shrink-0 w-9 h-9 rounded-full bg-royal-tint flex items-center justify-center">
                        {lesson.video_url ? (
                          <PlayCircle className="w-5 h-5 text-royal" />
                        ) : (
                          <FileText className="w-5 h-5 text-royal" />
                        )}
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-bold text-royal-deep truncate">
                          {index + 1}. {lesson.title}
                        </p>
                        {lesson.duration && (
                          <p className="text-xs text-muted flex items-center gap-1">
                            <Clock className="w-3 h-3" /> {lesson.duration} دقيقة
                          </p>
                        )}
                        {lessonProgress[lesson.id] && (
                          <p className="text-xs text-gold-dark font-bold">
                            {lessonProgress[lesson.id].completed ? 'مكتمل' : `${lessonProgress[lesson.id].progress_percent}%`}
                          </p>
                        )}
                      </div>
                      {lesson.is_free && <Badge variant="success" size="sm">مجاني</Badge>}
                      {canManage && (
                        <div className="flex items-center gap-1" onClick={e => e.stopPropagation()}>
                          <button
                            onClick={() => openEditLesson(lesson)}
                            className="p-1 text-muted hover:text-royal rounded"
                            aria-label="تعديل"
                          >
                            <Pencil className="w-4 h-4" />
                          </button>
                          <button
                            onClick={() => handleDeleteLesson(lesson)}
                            className="p-1 text-muted hover:text-red-600 rounded"
                            aria-label="حذف"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Video player */}
          <div className="lg:col-span-2 order-1 lg:order-2">
            <div className="bg-pure rounded-3xl border border-royal-deep/10 shadow-card-clean overflow-hidden">
              {selectedLesson ? (
                <ContentProtection
                  watermarkText={`@${'مستخدم'} · ${selectedLesson.title}`}
                  onViolation={(type) => {
                    if (type === 'screenshot' || type === 'copy' || type === 'context') {
                      toast.error('هذا المحتوى محمي — يُمنع التصوير أو النسخ');
                    }
                  }}
                >
                  <div className="aspect-video bg-black border-b-2 border-gold">
                    {embedUrl ? (
                      <iframe
                        className="w-full h-full"
                        src={embedUrl}
                        title={selectedLesson.title}
                        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                        allowFullScreen
                      />
                    ) : selectedLesson.video_url ? (
                      <video
                        ref={videoRef}
                        className="w-full h-full"
                        controls
                        src={selectedLesson.video_url}
                        onLoadedMetadata={handleVideoLoadedMetadata}
                        onTimeUpdate={handleVideoTimeUpdate}
                        onPause={() => persistLessonProgress(false).catch(() => undefined)}
                        onEnded={handleVideoEnded}
                      />
                    ) : (
                      <div className="w-full h-full flex items-center justify-center">
                        <FileText className="w-16 h-16 text-royal/40" />
                      </div>
                    )}
                  </div>
                  <div className="p-6">
                    <div className="flex items-start justify-between mb-3">
                      <h2 className="text-xl sm:text-2xl font-black text-royal-deep font-display">{selectedLesson.title}</h2>
                      <div className="flex items-center gap-2">
                        {selectedLesson.is_free && <Badge variant="success">مجاني</Badge>}
                        <Button variant="secondary" size="sm" onClick={() => handleSummarize(selectedLesson)} disabled={summarizing}>
                          {summarizing ? <Loader2 className="w-4 h-4 animate-spin ml-1" /> : <Sparkles className="w-4 h-4 ml-1" />}
                          تلخيص بالذكاء
                        </Button>
                      </div>
                    </div>
                    <div className="mb-4">
                      <ProtectionNoticeBar text="محتوى الدورة محمي — يُمنع تصوير الشاشة أو الالتقاط" />
                    </div>
                    <p className="text-muted whitespace-pre-wrap leading-relaxed">{selectedLesson.description || 'لا يوجد وصف'}</p>
                    {selectedLesson.summary && (
                      <div className="mt-4 p-4 bg-gold-champagne/70 border border-gold/40 rounded-2xl">
                        <h4 className="font-black text-royal-deep mb-2 flex items-center gap-2 text-sm">
                          <Sparkles className="w-4 h-4 text-gold-dark" />
                          ملخص الدرس (بالذكاء الاصطناعي)
                        </h4>
                        <p className="text-sm text-royal-deep/80 whitespace-pre-wrap leading-relaxed">{selectedLesson.summary}</p>
                      </div>
                    )}
                    {selectedLesson.content && (
                      <div className="mt-4 p-4 bg-ivory rounded-2xl border border-royal-deep/10">
                        <p className="text-sm text-royal-deep/80 whitespace-pre-wrap leading-relaxed">{selectedLesson.content}</p>
                      </div>
                    )}
                  </div>
                </ContentProtection>
              ) : (
                <div className="flex flex-col items-center justify-center py-32 text-center">
                  <PlayCircle className="w-16 h-16 text-royal/20 mb-4" />
                  <h3 className="text-lg font-bold text-royal-deep mb-1">اختر درساً للمشاهدة</h3>
                  <p className="text-sm text-muted">
                    {canManage ? 'أضف فيديو جديداً من زر "درس جديد"' : 'اختر درساً من القائمة'}
                  </p>
                </div>
              )}
            </div>

            <div className="bg-pure rounded-3xl border border-royal-deep/10 shadow-card-clean p-6 mt-4">
              <h3 className="font-black text-royal-deep font-display mb-2">عن الدورة</h3>
              <p className="text-muted leading-relaxed">{course.description || 'لا يوجد وصف'}</p>
              <div className="flex flex-wrap items-center gap-3 mt-4 text-sm text-muted">
                {course.category && <Badge variant="info">{course.category}</Badge>}
                <span className="inline-flex items-center gap-1">
                  <Clock className="w-4 h-4" /> {LEVEL_LABELS[course.level || ''] || course.level || 'عام'}
                </span>
                <span className="font-bold text-gold-dark">
                  {course.price === 0 ? 'مجاني' : `${course.price} د.ع`}
                </span>
              </div>
            </div>

            <div className="bg-pure rounded-3xl border border-royal-deep/10 shadow-card-clean p-6 mt-4">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-black text-royal-deep font-display">تقييمات الطلاب</h3>
                <span className="text-sm font-bold text-gold-dark">
                  ★ {reviewList?.average_rating ?? 0}
                  <span className="text-muted font-normal"> ({reviewList?.ratings_count ?? 0})</span>
                </span>
              </div>

              {!reviewList || reviewList.items.length === 0 ? (
                <p className="text-sm text-muted">لا توجد تقييمات بعد.</p>
              ) : (
                <div className="space-y-3">
                  {reviewList.items.map(review => (
                    <div key={review.id} className="rounded-2xl bg-ivory/70 border border-royal-deep/10 p-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-bold text-royal-deep">
                          {review.full_name || review.username || `#${review.user_id}`}
                        </span>
                        <span className="text-gold-dark text-xs tracking-tight">
                          {'★'.repeat(review.rating)}{'☆'.repeat(5 - review.rating)}
                        </span>
                      </div>
                      {review.comment && (
                        <p className="text-sm text-muted mt-1 leading-relaxed">{review.comment}</p>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {enrollment && !canManage && (
                <div className="mt-4 border-t border-royal-deep/10 pt-4 space-y-3">
                  <div className="flex items-center gap-1">
                    {[1, 2, 3, 4, 5].map(value => (
                      <button
                        key={value}
                        type="button"
                        onClick={() => setReviewRating(value)}
                        className={`text-2xl leading-none transition-colors ${
                          value <= reviewRating ? 'text-gold-dark' : 'text-royal-deep/20'
                        }`}
                        aria-label={`${value} نجوم`}
                      >
                        ★
                      </button>
                    ))}
                  </div>
                  <textarea
                    rows={3}
                    placeholder="اكتب رأيك في الدورة (اختياري)"
                    value={reviewComment}
                    onChange={event => setReviewComment(event.target.value)}
                    className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30 focus:border-royal"
                  />
                  <div className="flex justify-end">
                    <Button size="sm" onClick={handleSubmitReview} loading={savingReview}>
                      حفظ التقييم
                    </Button>
                  </div>
                </div>
              )}
            </div>

            {progressReport && !canManage && (
              <div className="bg-pure rounded-3xl border border-royal-deep/10 shadow-card-clean p-6 mt-4">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="font-black text-royal-deep font-display">تقرير تقدمي</h3>
                  <span className="text-sm text-gold-dark font-black">{progressReport.progress_percent}%</span>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-5">
                  <div className="rounded-2xl bg-royal-tint p-3 text-center">
                    <div className="text-lg font-black text-royal">{progressReport.completed_lessons}</div>
                    <div className="text-[10px] text-muted">دروس مكتملة</div>
                  </div>
                  <div className="rounded-2xl bg-ivory p-3 text-center">
                    <div className="text-lg font-black text-royal-deep">{progressReport.total_lessons}</div>
                    <div className="text-[10px] text-muted">إجمالي الدروس</div>
                  </div>
                  <div className="rounded-2xl bg-ivory p-3 text-center">
                    <div className="text-lg font-black text-royal-deep">
                      {Math.round(progressReport.total_watch_time_seconds / 60)}
                    </div>
                    <div className="text-[10px] text-muted">دقيقة مشاهدة</div>
                  </div>
                  <div className="rounded-2xl bg-ivory p-3 text-center">
                    <div className="text-lg font-black text-royal-deep">
                      {progressReport.status === 'completed' ? 'مكتمل' : 'نشط'}
                    </div>
                    <div className="text-[10px] text-muted">حالة التقدم</div>
                  </div>
                </div>
                <div className="space-y-2">
                  {progressReport.lessons.map(lesson => (
                    <div key={lesson.lesson_id} className="flex items-center justify-between text-sm py-2 border-b border-royal-deep/5">
                      <span className="text-royal-deep/80">{lesson.order}. {lesson.title}</span>
                      <span className={lesson.completed ? 'text-emerald-600 font-bold' : 'text-muted'}>
                        {lesson.completed ? 'مكتمل' : lesson.progress_percent > 0 ? `${lesson.progress_percent}%` : 'لم يبدأ'}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </main>

      <Modal
        isOpen={showLesson}
        onClose={() => setShowLesson(false)}
        title={editingLesson ? 'تعديل الدرس' : 'إضافة درس جديد'}
        description="ارفع فيديو مسجلاً أو ألصق رابط فيديو، وأضف محتوى نصياً"
      >
        <div className="space-y-4">
          <Input
            label="عنوان الدرس"
            placeholder="مثال: الدرس الأول - مقدمة"
            value={form.title}
            onChange={e => setForm({ ...form, title: e.target.value })}
          />
          <div>
            <label className="block text-xs font-bold text-royal-deep mb-1.5">طريقة إضافة الفيديو</label>
            <select
              className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30 focus:border-royal"
              value={form.video_type}
              onChange={e => {
                const videoType = e.target.value;
                setVideoFile(null);
                setForm({ ...form, video_type: videoType, video_url: videoType === 'upload' ? '' : form.video_url });
              }}
            >
              <option value="link">رابط خارجي</option>
              <option value="upload">رفع فيديو مسجل</option>
            </select>
          </div>
          {form.video_type === 'upload' ? (
            <div>
              <label className="block text-xs font-bold text-royal-deep mb-1.5">ملف الفيديو</label>
              <label className="flex items-center gap-3 p-3 border-2 border-dashed border-royal-deep/20 rounded-lg cursor-pointer hover:border-royal/40">
                <Upload className="w-5 h-5 text-royal" />
                <span className="text-sm text-royal-deep/70">
                  {videoFile ? videoFile.name : 'اختر MP4 أو WebM أو MOV'}
                </span>
                <input
                  type="file"
                  accept="video/mp4,video/webm,video/quicktime,video/x-m4v,.mp4,.webm,.mov,.m4v"
                  className="hidden"
                  onChange={e => setVideoFile(e.target.files?.[0] || null)}
                />
              </label>
              <p className="text-xs text-muted mt-1">الحد الأقصى: 500MB</p>
            </div>
          ) : (
            <div>
              <label className="block text-xs font-bold text-royal-deep mb-1.5">رابط الفيديو</label>
            <div className="relative">
              <Link2 className="absolute right-3 top-3 w-4 h-4 text-muted" />
              <input
                className="w-full pl-4 pr-10 py-2 border border-royal-deep/20 rounded-lg focus:outline-none focus:ring-2 focus:ring-royal/30"
                placeholder="https://www.youtube.com/watch?v=... أو رابط مباشر"
                value={form.video_url}
                onChange={e => setForm({ ...form, video_url: e.target.value })}
                dir="ltr"
              />
            </div>
          </div>
          )}
          <div>
            <label className="block text-xs font-bold text-royal-deep mb-1.5">الوصف</label>
            <textarea
              className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30 focus:border-royal"
              rows={3}
              placeholder="وصف الدرس"
              value={form.description}
              onChange={e => setForm({ ...form, description: e.target.value })}
            />
          </div>
          <label className="flex items-center gap-2 text-sm text-royal-deep cursor-pointer">
            <input
              type="checkbox"
              checked={form.is_free}
              onChange={e => setForm({ ...form, is_free: e.target.checked })}
              className="w-4 h-4 text-royal"
            />
            درس مجاني
          </label>
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="secondary" onClick={() => setShowLesson(false)}>إلغاء</Button>
            <Button onClick={handleSaveLesson} loading={saving}>
              {editingLesson ? 'حفظ التعديل' : 'إضافة الدرس'}
            </Button>
          </div>
        </div>
      </Modal>

      <Modal
        isOpen={showPurchase && purchase !== null}
        onClose={() => setShowPurchase(false)}
        title="إتمام شراء الدورة"
        description="حوّل المبلغ ثم انتظر تأكيد الإدارة أو بوابة الدفع"
      >
        {purchase && (
          <div className="space-y-4 text-sm">
            <div className="rounded-2xl bg-ivory border border-royal-deep/10 p-4 space-y-2">
              <div className="flex justify-between gap-3">
                <span className="text-muted">رقم الفاتورة</span>
                <span className="font-mono font-bold text-royal-deep">{purchase.invoice.number}</span>
              </div>
              <div className="flex justify-between gap-3">
                <span className="text-muted">المبلغ</span>
                <span className="font-bold text-gold-dark">
                  {purchase.invoice.amount} {purchase.invoice.currency}
                </span>
              </div>
              <div className="flex justify-between gap-3 items-center">
                <span className="text-muted">الحالة</span>
                <Badge variant={purchase.purchase.status === 'paid' ? 'success' : 'warning'}>
                  {purchase.purchase.status === 'paid' ? 'مدفوع' : 'بانتظار الدفع'}
                </Badge>
              </div>
            </div>
            <p className="text-muted leading-relaxed">{purchase.instructions}</p>
            {purchase.checkout_url && (
              <a href={purchase.checkout_url} target="_blank" rel="noreferrer" className="text-royal underline">
                فتح صفحة الدفع
              </a>
            )}
            <div className="flex flex-wrap gap-2 justify-end">
              <Button variant="secondary" onClick={() => setShowPurchase(false)}>إغلاق</Button>
              <Button onClick={handleRefreshPurchase} loading={buying}>
                تحققت من الدفع — تحديث الحالة
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
