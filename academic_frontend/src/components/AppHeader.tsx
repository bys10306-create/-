import { ReactNode, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { NotificationBell } from './NotificationBell';
import { GlobalSearch } from './GlobalSearch';
import {
  BarChart3,
  BrainCircuit,
  Flag,
  ListChecks,
  MessageCircle,
  BookOpen,
  CreditCard,
  Cpu,
  FileText,
  GraduationCap,
  Home,
  LogOut,
  Menu,
  PlaySquare,
  ShieldCheck,
  Users,
  X,
} from 'lucide-react';

const ROLE_LABELS: Record<string, string> = {
  admin: 'مدير',
  teacher: 'معلم',
  student: 'طالب',
  parent: 'ولي أمر',
};

export type NavKey =
  | 'home'
  | 'papers'
  | 'courses'
  | 'exams'
  | 'train'
  | 'question-bank'
  | 'features'
  | 'billing'
  | 'teacher'
  | 'children'
  | 'chat'
  | 'reviews';

interface NavItem {
  key: NavKey;
  label: string;
  shortLabel?: string;
  href: string;
  icon: typeof Home;
}

interface AppHeaderProps {
  /** Identifies the highlighted tab in the header navigation. */
  active?: NavKey;
  /** Extra actions rendered next to the notifications bell. */
  children?: ReactNode;
  /** Hides the mobile bottom navigation (e.g. inside a focused classroom). */
  hideBottomNav?: boolean;
}

/**
 * Elite Academy unified shell: branded header + desktop navigation + mobile
 * bottom navigation. All authenticated pages share it so the interface stays
 * consistent across student, teacher and parent workspaces.
 */
export function AppHeader({ active, children, hideBottomNav = false }: AppHeaderProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!menuOpen) return;
    const handlePointer = (event: MouseEvent) => {
      const target = event.target as Node;
      if (
        menuButtonRef.current?.contains(target) ||
        dropdownRef.current?.contains(target)
      ) {
        return;
      }
      setMenuOpen(false);
    };
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMenuOpen(false);
    };
    document.addEventListener('mousedown', handlePointer);
    document.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('mousedown', handlePointer);
      document.removeEventListener('keydown', handleKey);
    };
  }, [menuOpen]);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const isTeacher = user?.role === 'teacher' || user?.role === 'admin';
  const isParent = user?.role === 'parent';

  const mainNav: NavItem[] = isParent
    ? [
        { key: 'home', label: 'الرئيسية', href: '/', icon: Home },
        { key: 'children', label: 'أبنائي', href: '/parent', icon: Users },
        { key: 'courses', label: 'الدورات', href: '/courses', icon: BookOpen },
        { key: 'papers', label: 'الملازم', href: '/papers', icon: FileText },
        { key: 'billing', label: 'الاشتراك', href: '/billing', icon: CreditCard },
      ]
    : [
        { key: 'home', label: 'الرئيسية', href: '/', icon: Home },
        { key: 'courses', label: 'الدورات', href: '/courses', icon: BookOpen },
        { key: 'papers', label: 'الملازم الذكية', href: '/papers', icon: FileText },
        { key: 'exams', label: 'بنك الاختبارات', href: '/exams', icon: PlaySquare },
        { key: 'train', label: 'التدريب الوزاري', shortLabel: 'التدريب', href: '/train', icon: BrainCircuit },
        ...(isTeacher
          ? [{ key: 'teacher' as NavKey, label: 'لوحة الأستاذ', href: '/teacher', icon: BarChart3 }]
          : [{ key: 'chat' as NavKey, label: 'دردشة التصحيح', shortLabel: 'الدردشة', href: '/chat', icon: MessageCircle }]),
        { key: 'features', label: 'الميزات', href: '/features', icon: Cpu },
        ...(isTeacher
          ? [
              { key: 'reviews' as NavKey, label: 'اعتراضات الطلاب', shortLabel: 'الاعتراضات', href: '/reviews', icon: Flag },
              { key: 'question-bank' as NavKey, label: 'بنك الأسئلة', href: '/question-bank', icon: ListChecks },
            ]
          : []),
      ];

  const bottomNav: NavItem[] = isParent
    ? mainNav.slice(0, 5)
    : isTeacher
      ? [mainNav[0], mainNav[1], mainNav[2], mainNav[4] ?? mainNav[3], mainNav[5] ?? mainNav[3]]
      : mainNav.slice(0, 5);

  const desktopNav = mainNav.slice(0, 6);

  const tabClass = (item: NavItem, mobile = false) => {
    const isActive = active === item.key;
    if (mobile) {
      return `flex flex-col items-center justify-center gap-0.5 px-1 py-1 rounded-xl transition-colors ${
        isActive ? 'text-royal-deep' : 'text-muted'
      }`;
    }
    return `px-3 py-1.5 rounded-xl text-xs font-bold transition-colors whitespace-nowrap ${
      isActive
        ? 'bg-royal-deep text-pure shadow-sm'
        : 'text-royal-deep/70 hover:text-royal-deep hover:bg-ivory'
    }`;
  };

  const go = (item: NavItem) => {
    setMenuOpen(false);
    navigate(item.href);
  };

  return (
    <>
      <header className="sticky top-0 z-30 bg-pure/95 backdrop-blur border-b border-royal-deep/10">
        <div className="max-w-7xl mx-auto px-3 sm:px-5 lg:px-8">
          <div className="flex items-center justify-between gap-3 h-16">
            {/* Brand */}
            <button onClick={() => navigate('/')} className="flex items-center gap-2.5 shrink-0 text-right">
              <div className="relative w-10 h-10 rounded-2xl bg-royal-deep flex items-center justify-center text-gold-light shadow-sm ring-1 ring-gold/50">
                <GraduationCap className="w-5 h-5" />
                <span className="absolute -bottom-1 -left-1 w-4 h-4 rounded-full bg-gold text-royal-deep flex items-center justify-center font-black text-[9px]">
                  ★
                </span>
              </div>
              <div className="hidden xs:block sm:block">
                <div className="text-sm font-black text-royal-deep leading-none font-display">
                  أكاديمية النخبة
                </div>
                <div className="text-[9px] font-bold text-gold-dark tracking-wider mt-1">
                  ELITE ACADEMY • السادس العلمي
                </div>
              </div>
            </button>

            {/* Desktop navigation */}
            <nav className="hidden lg:flex items-center gap-1 bg-ivory/80 border border-royal-deep/10 rounded-2xl p-1">
              {desktopNav.map(item => (
                <button key={item.key} onClick={() => go(item)} className={tabClass(item)}>
                  {item.label}
                </button>
              ))}
            </nav>

            {/* Actions */}
            <div className="flex items-center gap-1.5 sm:gap-2">
              <GlobalSearch />

              {isTeacher && (
                <div className="hidden md:flex bg-ivory p-0.5 rounded-xl border border-royal-deep/10">
                  <button
                    onClick={() => navigate('/')}
                    className={`px-2.5 py-1 rounded-lg text-[10px] font-extrabold transition ${
                      active !== 'teacher' ? 'bg-royal-deep text-pure shadow-sm' : 'text-muted hover:text-royal-deep'
                    }`}
                  >
                    الطالب
                  </button>
                  <button
                    onClick={() => navigate('/teacher')}
                    className={`px-2.5 py-1 rounded-lg text-[10px] font-extrabold transition ${
                      active === 'teacher' ? 'bg-royal-deep text-pure shadow-sm' : 'text-muted hover:text-royal-deep'
                    }`}
                  >
                    الأستاذ
                  </button>
                </div>
              )}

              <NotificationBell />

              <div className="hidden xl:flex items-center gap-2 ps-1">
                <div className="text-left">
                  <div className="text-[11px] font-bold text-royal-deep leading-tight max-w-[120px] truncate">
                    {user?.full_name || user?.username}
                  </div>
                  <div className="text-[9px] text-gold-dark font-bold">
                    {ROLE_LABELS[user?.role || ''] || user?.role}
                  </div>
                </div>
              </div>

              <button
                onClick={() => setMenuOpen(current => !current)}
                ref={menuButtonRef}
                className="lg:hidden w-9 h-9 rounded-xl bg-ivory border border-royal-deep/10 flex items-center justify-center text-royal-deep"
                aria-label="القائمة"
              >
                {menuOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
              </button>

              <button
                onClick={handleLogout}
                className="hidden sm:flex w-9 h-9 rounded-xl bg-royal-tint border border-royal-deep/10 items-center justify-center text-royal hover:text-gold-dark transition"
                title="تسجيل الخروج"
              >
                <LogOut className="w-4 h-4" />
              </button>

              {children}
            </div>
          </div>
        </div>

        {/* Mobile dropdown menu */}
        {menuOpen && (
          <div
            ref={dropdownRef}
            className="lg:hidden absolute top-16 inset-x-3 bg-pure rounded-3xl border border-royal-deep/10 shadow-royal-hero overflow-hidden z-40"
          >
            <div className="p-2">
              {mainNav.map(item => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.key}
                    onClick={() => go(item)}
                    className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-2xl text-sm font-bold text-right ${
                      active === item.key ? 'bg-royal-tint text-royal-deep' : 'text-royal-deep/80 hover:bg-ivory'
                    }`}
                  >
                    <Icon className="w-4 h-4 text-gold-dark" />
                    {item.label}
                  </button>
                );
              })}
              <div className="h-px bg-royal-deep/10 my-1" />
              <button
                onClick={() => go({ key: 'billing', label: 'الاشتراك', href: '/billing', icon: CreditCard })}
                className="w-full flex items-center gap-3 px-3 py-2.5 rounded-2xl text-sm font-bold text-right text-royal-deep/80 hover:bg-ivory"
              >
                <ShieldCheck className="w-4 h-4 text-gold-dark" />
                الاشتراك والفوترة
              </button>
              <button
                onClick={handleLogout}
                className="w-full flex items-center gap-3 px-3 py-2.5 rounded-2xl text-sm font-bold text-right text-red-600 hover:bg-red-50"
              >
                <LogOut className="w-4 h-4" />
                تسجيل الخروج
              </button>
            </div>
            <div className="px-4 py-3 bg-ivory border-t border-royal-deep/10 flex items-center justify-between text-[11px]">
              <span className="font-bold text-royal-deep">{user?.full_name || user?.username}</span>
              <span className="text-gold-dark font-bold">{ROLE_LABELS[user?.role || ''] || user?.role}</span>
            </div>
          </div>
        )}
      </header>

      {/* Mobile bottom navigation */}
      {!hideBottomNav && (
        <nav className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-pure/98 backdrop-blur border-t border-royal-deep/10 pb-[env(safe-area-inset-bottom)]">
          <div className="max-w-lg mx-auto grid grid-cols-5 px-1 py-1.5">
            {bottomNav.map(item => {
              const Icon = item.icon;
              const isActive = active === item.key;
              return (
                <button key={item.key} onClick={() => go(item)} className={tabClass(item, true)}>
                  <span
                    className={`w-8 h-7 rounded-xl flex items-center justify-center ${
                      isActive ? 'bg-gold-champagne text-royal-deep' : ''
                    }`}
                  >
                    <Icon className={`w-[19px] h-[19px] ${isActive ? 'text-gold-dark' : ''}`} />
                  </span>
                  <span className="text-[9px] font-bold leading-tight">{item.shortLabel || item.label}</span>
                </button>
              );
            })}
          </div>
        </nav>
      )}
    </>
  );
}
