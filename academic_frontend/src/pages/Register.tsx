import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { GraduationCap, UserPlus, Sparkles, ShieldCheck, Users, BookOpen } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { Button } from '../components/Button';
import { Input } from '../components/Input';
import toast from 'react-hot-toast';

const ROLES = [
  { value: 'student', label: 'طالب', desc: 'ملازم ودورات واختبارات', icon: BookOpen },
  { value: 'teacher', label: 'معلم', desc: 'دورات وإحصائيات طلابك', icon: Users },
  { value: 'parent', label: 'ولي أمر', desc: 'متابعة تقارير الأبناء', icon: ShieldCheck },
] as const;

export function Register() {
  const navigate = useNavigate();
  const { register } = useAuth();
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [role, setRole] = useState<'student' | 'teacher' | 'parent'>('student');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await register({ username, email, password, full_name: fullName, role });
      toast.success('تم إنشاء الحساب بنجاح');
      navigate('/');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'فشل إنشاء الحساب');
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
              انضم إلى نخبة الطلبة وابدأ مسارك الذكي
            </h1>
            <p className="text-[11px] text-blue-100 leading-relaxed">
              حساب واحد يفتح لك الملازم الذكية، القاعات الدراسية، بنك الوزاريات، وتقارير التقدم.
            </p>

            <div className="grid grid-cols-2 gap-2 pt-1">
              {[
                { icon: Sparkles, text: 'محتوى مولّد بالذكاء' },
                { icon: BookOpen, text: 'ملازم لا نهائية' },
                { icon: ShieldCheck, text: 'محتوى محمي' },
                { icon: Users, text: 'متابعة أولياء الأمور' },
              ].map(item => {
                const Icon = item.icon;
                return (
                  <div key={item.text} className="p-2.5 rounded-xl bg-pure/10 border border-pure/15 space-y-1">
                    <Icon className="w-3.5 h-3.5 text-gold-light" />
                    <div className="text-[10px] text-blue-100 font-bold leading-tight">{item.text}</div>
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
          <div className="mb-5">
            <h2 className="text-xl font-black text-royal-deep font-display">إنشاء حساب جديد</h2>
            <p className="text-xs text-muted mt-1">اختر نوع حسابك ثم أكمل بياناتك.</p>
          </div>

          <div className="grid grid-cols-3 gap-2 mb-4">
            {ROLES.map(item => {
              const Icon = item.icon;
              const selected = role === item.value;
              return (
                <button
                  key={item.value}
                  type="button"
                  onClick={() => setRole(item.value)}
                  className={`p-2.5 rounded-2xl border text-center transition ${
                    selected
                      ? 'bg-royal-deep text-pure border-royal-deep shadow-sm'
                      : 'bg-pure text-royal-deep/70 border-royal-deep/10 hover:border-gold'
                  }`}
                >
                  <Icon className={`w-4 h-4 mx-auto mb-1 ${selected ? 'text-gold-light' : 'text-gold-dark'}`} />
                  <div className="text-[11px] font-black">{item.label}</div>
                  <div className={`text-[8px] mt-0.5 ${selected ? 'text-blue-200' : 'text-muted'}`}>{item.desc}</div>
                </button>
              );
            })}
          </div>

          <form onSubmit={handleSubmit} className="space-y-3.5">
            <Input
              label="الاسم الكامل"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="أدخل اسمك الكامل"
            />
            <Input
              label="اسم المستخدم"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="اختر اسم مستخدم"
              required
            />
            <Input
              label="البريد الإلكتروني"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="أدخل بريدك الإلكتروني"
              required
            />
            <Input
              label="كلمة المرور"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="اختر كلمة مرور (6 أحرف على الأقل)"
              required
              minLength={6}
            />

            <Button type="submit" variant="gold" className="w-full" loading={loading}>
              <UserPlus className="w-4 h-4" />
              إنشاء الحساب
            </Button>
          </form>

          <p className="text-center text-xs text-muted mt-5">
            لديك حساب بالفعل؟{' '}
            <Link to="/login" className="text-gold-dark hover:underline font-bold">
              سجّل الدخول
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
