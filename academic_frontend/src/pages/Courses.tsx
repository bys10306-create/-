import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { coursesApi } from '../services/api';
import type { Course } from '../types/course';
import { AppHeader } from '../components/AppHeader';
import { Button } from '../components/Button';
import { Badge } from '../components/Badge';
import { Input } from '../components/Input';
import { Modal } from '../components/Modal';
import { BookOpen, Clock, Plus, Eye, Layers, Users, Sparkles } from 'lucide-react';
import toast from 'react-hot-toast';

const LEVEL_LABELS: Record<string, string> = {
  beginner: 'مبتدئ',
  intermediate: 'متوسط',
  advanced: 'متقدم',
};

export function Courses() {
  const navigate = useNavigate();
  const [courses, setCourses] = useState<Course[]>([]);
  const [loading, setLoading] = useState(true);
  const [mineOnly, setMineOnly] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [saving, setSaving] = useState(false);

  const [form, setForm] = useState({
    title: '',
    description: '',
    category: '',
    level: 'beginner',
    price: 0,
  });

  const loadCourses = async () => {
    try {
      setLoading(true);
      const data = await coursesApi.list({ mine_only: mineOnly || undefined });
      setCourses(data);
    } catch (e: any) {
      toast.error(e.message || 'فشل في تحميل الدورات');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCourses();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mineOnly]);

  const handleCreate = async () => {
    if (!form.title.trim()) {
      toast.error('أدخل عنوان الدورة');
      return;
    }
    try {
      setSaving(true);
      const course = await coursesApi.create({
        title: form.title.trim(),
        description: form.description.trim() || undefined,
        category: form.category.trim() || undefined,
        level: form.level,
        price: Number(form.price) || 0,
        is_published: false,
      });
      toast.success('تم إنشاء الدورة بنجاح');
      setShowCreate(false);
      setForm({ title: '', description: '', category: '', level: 'beginner', price: 0 });
      navigate(`/courses/${course.id}`);
    } catch (e: any) {
      toast.error(e.message || 'فشل إنشاء الدورة');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="min-h-screen">
      <AppHeader active="courses" />

      <main className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10 space-y-4">
        {/* Header card */}
        <section className="rounded-3xl royal-academic-grid text-pure p-4 sm:p-6 shadow-royal-hero border border-gold/40">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <span className="px-2.5 py-0.5 rounded-full bg-gold/20 border border-gold/50 text-gold-light text-[10px] font-extrabold">
                القاعات الدراسية
              </span>
              <h1 className="text-lg sm:text-xl font-black font-display mt-2">الدورات التعليمية والقاعات الذكية</h1>
              <p className="text-[11px] text-blue-200 mt-1">محاضرات مسجلة، ملخصات، وتتبّع تقدمك في كل مادة.</p>
            </div>
            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant="secondary"
                className="!bg-pure/10 !text-pure !border-pure/25"
                onClick={() => setMineOnly(!mineOnly)}
              >
                <Layers className="w-4 h-4" />
                {mineOnly ? 'كل الدورات' : 'دوراتي'}
              </Button>
              <Button size="sm" variant="gold" onClick={() => setShowCreate(true)}>
                <Plus className="w-4 h-4" />
                دورة جديدة
              </Button>
            </div>
          </div>
        </section>

        <div className="flex items-center justify-between px-0.5">
          <h2 className="text-sm font-black text-royal-deep font-display">
            {mineOnly ? 'دوراتي' : 'كل الدورات المتاحة'}
          </h2>
          <Badge variant="gold">{courses.length} دورة</Badge>
        </div>

        {loading ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map(i => (
              <div key={i} className="bg-pure rounded-3xl border border-royal-deep/10 p-4 space-y-3">
                <div className="h-20 rounded-2xl wireframe-bar-light" />
                <div className="h-3 w-3/4 rounded-full wireframe-bar-light" />
                <div className="h-3 w-1/2 rounded-full wireframe-bar-light" />
              </div>
            ))}
          </div>
        ) : courses.length === 0 ? (
          <div className="bg-pure rounded-3xl border border-royal-deep/10 shadow-card-clean p-10 text-center space-y-3">
            <BookOpen className="w-12 h-12 text-royal/40 mx-auto" />
            <h3 className="text-sm font-black text-royal-deep">
              {mineOnly ? 'لم تنشئ أي دورة بعد' : 'لا توجد دورات بعد'}
            </h3>
            <p className="text-xs text-muted">ابدأ بإنشاء دورة جديدة لعرض محاضراتك وفيديوهاتك.</p>
            <Button size="sm" onClick={() => setShowCreate(true)}>
              <Plus className="w-4 h-4" />
              إنشاء دورة
            </Button>
          </div>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {courses.map((course, index) => (
              <article
                key={course.id}
                onClick={() => navigate(`/courses/${course.id}`)}
                className="group cursor-pointer bg-pure rounded-3xl border border-royal-deep/10 shadow-card-clean overflow-hidden hover:border-gold transition flex flex-col"
              >
                <div
                  className={`relative h-24 flex items-center justify-center ${
                    index % 2 === 0 ? 'royal-academic-grid' : 'bg-royal'
                  }`}
                >
                  <div className="w-12 h-12 rounded-2xl bg-pure/10 border border-gold/40 flex items-center justify-center text-gold-light">
                    <BookOpen className="w-6 h-6" />
                  </div>
                  <span className="absolute top-2.5 right-3 px-2 py-0.5 rounded-full bg-pure/15 text-pure text-[9px] font-bold">
                    {course.price === 0 ? 'مجاني' : `${course.price} د.ع`}
                  </span>
                  {!course.is_published && (
                    <span className="absolute top-2.5 left-3 px-2 py-0.5 rounded-full bg-gold text-royal-deep text-[9px] font-black">
                      مسودة
                    </span>
                  )}
                </div>

                <div className="p-4 flex-1 flex flex-col gap-3">
                  <div>
                    <div className="flex items-center gap-1.5 flex-wrap mb-1.5">
                      {course.category && <Badge variant="royal" size="sm">{course.category}</Badge>}
                      <Badge variant="default" size="sm">
                        {LEVEL_LABELS[course.level || ''] || course.level || 'عام'}
                      </Badge>
                    </div>
                    <h3 className="text-sm font-black text-royal-deep font-display line-clamp-1">{course.title}</h3>
                    <p className="text-[11px] text-muted line-clamp-2 mt-1 leading-relaxed">
                      {course.description || 'لا يوجد وصف'}
                    </p>
                  </div>

                  <div className="mt-auto flex items-center justify-between text-[10px] text-muted border-t border-ivoryWarm pt-2.5">
                    <span className="flex items-center gap-1">
                      <Users className="w-3.5 h-3.5" />
                      {course.lessons?.length || 0} درس
                    </span>
                    <span className="flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5" />
                      {course.is_published ? 'منشورة' : 'مخفية'}
                    </span>
                    <span className="font-extrabold text-gold-dark group-hover:underline">دخول ←</span>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}

        <div className="rounded-3xl bg-pure border border-dashed-hook p-4 flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-gold-champagne text-gold-dark flex items-center justify-center shrink-0">
            <Sparkles className="w-4 h-4" />
          </div>
          <p className="text-[11px] text-muted leading-relaxed">
            كل دورة تدعم المساعد الذكي، تلخيص المحاضرات، والاختبارات الوزارية — اربط المحتوى من لوحة الأستاذ.
          </p>
        </div>
      </main>

      <Modal isOpen={showCreate} onClose={() => setShowCreate(false)} title="إنشاء دورة جديدة" description="أنشئ دورة لعرض فيديوهاتك التعليمية">
        <div className="space-y-4">
          <Input
            label="عنوان الدورة"
            placeholder="مثال: رياضيات الصف السادس"
            value={form.title}
            onChange={e => setForm({ ...form, title: e.target.value })}
          />
          <div>
            <label className="block text-xs font-bold text-royal-deep mb-1.5">الوصف</label>
            <textarea
              className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30 focus:border-royal"
              rows={3}
              placeholder="وصف مختصر للدورة"
              value={form.description}
              onChange={e => setForm({ ...form, description: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <Input
              label="التصنيف"
              placeholder="مثال: رياضيات"
              value={form.category}
              onChange={e => setForm({ ...form, category: e.target.value })}
            />
            <div>
              <label className="block text-xs font-bold text-royal-deep mb-1.5">المستوى</label>
              <select
                className="w-full px-4 py-2.5 bg-pure border border-royal-deep/15 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-royal/30 focus:border-royal"
                value={form.level}
                onChange={e => setForm({ ...form, level: e.target.value })}
              >
                <option value="beginner">مبتدئ</option>
                <option value="intermediate">متوسط</option>
                <option value="advanced">متقدم</option>
              </select>
            </div>
          </div>
          <Input
            label="السعر (0 = مجاني)"
            type="number"
            min={0}
            value={form.price}
            onChange={e => setForm({ ...form, price: Number(e.target.value) })}
          />
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="secondary" onClick={() => setShowCreate(false)}>إلغاء</Button>
            <Button onClick={handleCreate} loading={saving}>
              <Eye className="w-4 h-4" />
              إنشاء الدورة
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
