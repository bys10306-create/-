import { useState } from 'react';
import { AppHeader, type NavKey } from '../components/AppHeader';
import { Badge } from '../components/Badge';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';
import {
  BrainCircuit,
  CreditCard,
  Cpu,
  Lock,
  Radio,
  Sparkles,
  Users,
  Zap,
} from 'lucide-react';

interface FeatureModule {
  id: number;
  title: string;
  subtitle: string;
  status: string;
  icon: typeof Radio;
  desc: string;
  schema: string;
}

const FUTURE_MODULES: FeatureModule[] = [
  {
    id: 0,
    title: 'البث المباشر التفاعلي مع السبورة الذكية',
    subtitle: 'Live WebRTC Streaming + Real-time Whiteboard',
    status: 'API Ready',
    icon: Radio,
    desc: 'بث محاضرات المراجعة المباشرة بزمن استجابة منخفض مع رفع اليد الصوتي ومشاركة السبورة التفاعلية وتسجيل البث تلقائياً.',
    schema: `POST /api/v1/live-sessions/create
WS   wss://stream.elite-academy.iq/room/{sessionId}
Payload: { courseId, whiteboardSync: true, lowLatency: true }`,
  },
  {
    id: 1,
    title: 'محرك الاختبارات التكيفية وبنك الوزاريات',
    subtitle: 'Adaptive Quiz & Spaced Repetition Engine',
    status: 'API Ready',
    icon: BrainCircuit,
    desc: 'خوارزمية تحلل إجابات الطالب في الأسئلة الوزارية وتُولّد اختبارات مخصصة تلقائياً لتقوية الفصول التي تقل نسبة إتقانها عن 75%.',
    schema: `GET  /api/v1/exams/adaptive?studentId={id}&subject=math
POST /api/v1/exams/submit-attempt
Response: { masteryScore, weakChapters[], nextRecommendedQuiz }`,
  },
  {
    id: 2,
    title: 'وضع الدراسة بدون إنترنت مع التشفير (DRM)',
    subtitle: 'Offline Encrypted Video Player & Anti-Piracy',
    status: 'API Ready',
    icon: Lock,
    desc: 'تحميل المحاضرات داخل التطبيق بصيغة مشفرة مرتبطة بجهاز الطالب مع علامة مائية ديناميكية برقم الطالب لمنع النسخ أو التسريب.',
    schema: `POST /api/v1/drm/issue-license
Body: { userId, lectureId, deviceFingerprint }
Storage: Encrypted IndexedDB / Native Secure Vault`,
  },
  {
    id: 3,
    title: 'المساعد الدراسي الذكي المرتبط بالمنهج',
    subtitle: 'Curriculum-Grounded AI Tutor (RAG)',
    status: 'API Ready',
    icon: Sparkles,
    desc: 'مساعد ذكي مربوط بكتب المنهج والملخصات المعتمدة للإجابة عن أسئلة الطالب حسب الدقيقة الزمنية للمحاضرة دون الخروج عن المنهج.',
    schema: `POST /api/v1/ai-tutor/ask
Body: { lectureId, timestampSec: 870, questionText }
Context: VectorSearch(Iraqi_Grade12_Curriculum)`,
  },
  {
    id: 4,
    title: 'لوحة ولي الأمر والتقارير الآلية',
    subtitle: 'Parent Progress Portal & WhatsApp/SMS Webhook',
    status: 'API Ready',
    icon: Users,
    desc: 'إرسال تقارير أسبوعية تلقائية لولي الأمر عبر واتساب أو الرسائل القصيرة تتضمن ساعات الدراسة ودرجات الاختبارات الوزارية.',
    schema: `POST /api/v1/webhooks/parent-weekly-report
Trigger: Every Friday 20:00 (Asia/Baghdad)
Metrics: { attendanceRate, watchedLectures, avgExamScore }`,
  },
  {
    id: 5,
    title: 'بوابات الدفع وتفعيل البطاقات التعليمية',
    subtitle: 'ZainCash / QiCard / Scratch Voucher API',
    status: 'API Ready',
    icon: CreditCard,
    desc: 'نظام متكامل لتفعيل الاشتراكات عبر بطاقات التعبئة المسبقة (كود التفعيل) أو الدفع الإلكتروني المباشر عبر زين كاش وكي كارد.',
    schema: `POST /api/v1/billing/redeem-voucher
POST /api/v1/billing/zaincash-checkout
Body: { studentId, voucherCode, courseBundleId }`,
  },
];

export function Features() {
  const [selected, setSelected] = useState<FeatureModule | null>(null);

  return (
    <div className="min-h-screen">
      <AppHeader active={'features' as NavKey} />

      <main className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8 py-4 sm:py-6 pb-24 lg:pb-10 space-y-4">
        <section className="rounded-3xl royal-academic-grid text-pure p-4 sm:p-6 shadow-royal-hero border border-gold/40 space-y-2">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-gold/20 border border-gold/50 text-gold-light text-[10px] font-extrabold">
            <Cpu className="w-3.5 h-3.5" />
            خارطة التطوير البرمجي
          </span>
          <h1 className="text-lg sm:text-xl font-black font-display">المميزات البرمجية الجاهزة للربط (API Hooks)</h1>
          <p className="text-[11px] sm:text-xs text-blue-100 leading-relaxed max-w-3xl">
            ست وحدات برمجية مصممة داخل الواجهة لتتمكن من ربطها بالخلفية وقواعد البيانات في المراحل القادمة بسهولة — كل وحدة
            تعرض مخطط نقاط الربط المقترحة.
          </p>
          <div className="flex flex-wrap gap-2 pt-1">
            <Badge variant="gold" size="sm">
              <Zap className="w-3 h-3" />
              6 وحدات
            </Badge>
            <Badge variant="info" size="sm">REST / WebSocket</Badge>
            <Badge variant="success" size="sm">جاهزة للربط</Badge>
          </div>
        </section>

        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {FUTURE_MODULES.map(module => {
            const Icon = module.icon;
            return (
              <article
                key={module.id}
                className="bg-pure rounded-3xl border border-royal-deep/10 shadow-card-clean p-4 space-y-3 hover:border-gold transition flex flex-col"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <div className="w-10 h-10 rounded-2xl bg-royal-tint text-royal flex items-center justify-center shrink-0">
                      <Icon className="w-5 h-5" />
                    </div>
                    <div className="min-w-0">
                      <h2 className="text-xs font-black text-royal-deep font-display leading-snug">{module.title}</h2>
                      <span dir="ltr" className="text-[9px] font-mono text-muted block mt-0.5 truncate text-left">{module.subtitle}</span>
                    </div>
                  </div>
                  <Badge variant="gold" size="sm" className="shrink-0">{module.status}</Badge>
                </div>

                <p className="text-[11px] text-muted leading-relaxed flex-1">{module.desc}</p>

                <div className="pt-2 border-t border-ivoryWarm flex items-center justify-between">
                  <span className="text-[10px] font-bold text-royal flex items-center gap-1">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                    جاهز للربط بالخلفية
                  </span>
                  <Button size="sm" variant="ghost" onClick={() => setSelected(module)}>
                    مخطط الـ API ←
                  </Button>
                </div>
              </article>
            );
          })}
        </div>

        <div className="rounded-3xl bg-gold-champagne/60 border border-gold/40 p-4 text-center">
          <p className="text-[11px] text-gold-dark font-bold">
            اعتماد أي وحدة يفعّلها كإطار واجهة جاهز — ربط الخلفية يتم لاحقاً دون تغيير تجربة المستخدم.
          </p>
        </div>
      </main>

      <Modal
        isOpen={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.title}
        description={selected?.subtitle}
        size="lg"
      >
        {selected && (
          <div className="space-y-4">
            <p className="text-sm text-muted leading-relaxed">{selected.desc}</p>

            <div className="rounded-2xl royal-academic-grid p-3.5 border border-gold/40 space-y-2">
              <div className="flex items-center justify-between text-[10px]">
                <span className="font-bold text-gold-light">نقاط الربط المقترحة (Endpoints & Schema)</span>
                <span className="font-mono text-blue-300">REST / WebSocket</span>
              </div>
              <pre dir="ltr" className="text-[10px] font-mono text-left text-blue-100 overflow-x-auto leading-relaxed whitespace-pre-wrap">
                {selected.schema}
              </pre>
            </div>

            <Button variant="gold" className="w-full" onClick={() => setSelected(null)}>
              اعتماد هذا الخطاف البرمجي
            </Button>
          </div>
        )}
      </Modal>
    </div>
  );
}
