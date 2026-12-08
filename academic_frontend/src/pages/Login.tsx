import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { Eye, EyeOff, GraduationCap, LogIn, Sparkles, BadgeCheck, PlayCircle, BrainCircuit } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { Button } from '../components/Button';
import { Input } from '../components/Input';
import toast from 'react-hot-toast';

export function Login() {
  const navigate = useNavigate();
  const { login } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await login(username, password);
      toast.success('تم تسجيل الدخول بنجاح');
      navigate('/');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'فشل تسجيل الدخول');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <div className="w-full max-w-4xl bg-pure rounded-[32px] border border-gold/30 shadow-phone-frame overflow-hidden grid md:grid-cols-2">
        {/* Brand panel */}
        <div className="relative royal-academic-grid text-pure p-6 sm:p-8 flex flex-col justify-between gap-8 overflow-hidden">
          <div className="absolute -top-16 -left-16 w-48 h-48 rounded-full bg-gold/15 blur-3xl" />
          <div className="relative space-y-4">
            <div className="flex items-center gap-3">
              <div className="relative w-12 h-12 rounded-2xl bg-pure/10 border border-gold/50 flex items-center justify-center text-gold-light">
                <GraduationCap className="w-6 h-6" />
                <span className="absolute -bottom-1 -left-1 w-5 h-5 rounded-full bg-gold text-royal-deep flex items-center justify-center font-black text-[10px]">
                  ★
                </span>
              </div>
              <div>
                <div className="text-lg font-black font-display leading-none">أكاديمية النخبة</div>
                <div className="text-[10px] font-bold text-gold-light tracking-wider mt-1">
                  ELITE ACADEMY • السادس العلمي
                </div>
              </div>
            </div>

            <h1 className="text-xl sm:text-2xl font-black font-display leading-snug pt-4">
              منصتك المتكاملة للملازم والدورات والوزاريات
            </h1>
            <p className="text-[11px] text-blue-100 leading-relaxed">
              تعلّم بذكاء: ملازم تتحوّل تلقائياً إلى ملخصات وخرائط ذهنية واختبارات، مع متابعة دقيقة لتقدمك.
            </p>

            <div className="space-y-2 pt-1">
              {[
                { icon: Sparkles, text: 'توليد ذكي للمحتوى من ملفاتك' },
                { icon: PlayCircle, text: 'قاعات دروس وفيديوهات محمية' },
                { icon: BrainCircuit, text: 'اختبارات وزارية بتصحيح فوري' },
                { icon: BadgeCheck, text: 'تقارير تقدم لولي الأمر' },
              ].map(item => {
                const Icon = item.icon;
                return (
                  <div key={item.text} className="flex items-center gap-2 text-[11px] text-blue-100">
                    <span className="w-6 h-6 rounded-lg bg-pure/10 border border-gold/30 text-gold-light flex items-center justify-center shrink-0">
                      <Icon className="w-3.5 h-3.5" />
                    </span>
                    {item.text}
                  </div>
                );
              })}
            </div>
          </div>

          <div className="relative text-[10px] text-blue-200/80 font-bold">
            منهج معتمد · تعلم بلا حدود · <span dir="ltr">2026 — 2027</span>
          </div>
        </div>

        {/* Form panel */}
        <div className="p-6 sm:p-8 flex flex-col justify-center">
          <div className="mb-6">
            <h2 className="text-xl font-black text-royal-deep font-display">تسجيل الدخول</h2>
            <p className="text-xs text-muted mt-1">أدخل بياناتك للوصول إلى لوحة التعلّم.</p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <Input
              label="اسم المستخدم"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="أدخل اسم المستخدم"
              required
            />

            <div className="relative">
              <Input
                label="كلمة المرور"
                type={showPassword ? 'text' : 'password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="أدخل كلمة المرور"
                required
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute left-3 top-[34px] text-muted hover:text-royal-deep"
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>

            <Button type="submit" variant="gold" className="w-full" loading={loading}>
              <LogIn className="w-4 h-4" />
              تسجيل الدخول
            </Button>
          </form>

          <p className="text-center text-xs text-muted mt-6">
            ليس لديك حساب؟{' '}
            <Link to="/register" className="text-gold-dark hover:underline font-bold">
              أنشئ حساباً جديداً
            </Link>
          </p>

          <div className="mt-6 p-3 rounded-2xl bg-ivory border border-royal-deep/10 text-[10px] text-muted leading-relaxed text-center">
            المنصة تدعم أدوار الطالب والمعلم وولي الأمر — تُدار الصلاحيات تلقائياً حسب نوع حسابك.
          </div>
        </div>
      </div>
    </div>
  );
}
