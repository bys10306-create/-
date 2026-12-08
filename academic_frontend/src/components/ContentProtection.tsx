import { useEffect, useRef, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { Camera } from 'lucide-react';

interface ContentProtectionProps {
  children: React.ReactNode;
  className?: string;
  watermarkText?: string;
  /** شدة التمويه عند مغادرة النافذة — افتراضياً نشط */
  blurOnHidden?: boolean;
  /** منع قائمة الزر الأيمن */
  disableContextMenu?: boolean;
  /** منع نسخ النص */
  disableCopy?: boolean;
  /** رسالة تظهر عند محاولة التصوير/النسخ */
  onViolation?: (type: 'screenshot' | 'copy' | 'context' | 'hidden') => void;
}

/**
 * نظام الحماية وعدم التصوير:
 * - علامة مائية باسم المستخدم على كامل المحتوى.
 * - تعتيم فوري عند مغادرة النافذة أو التبويب (يمنع تصوير الشاشة).
 * - منع قائمة الزر الأيمن / النسخ / السحب.
 * - منع الطباعة عبر CSS.
 */
export function ContentProtection({
  children,
  className = '',
  watermarkText,
  blurOnHidden = true,
  disableContextMenu = true,
  disableCopy = true,
  onViolation,
}: ContentProtectionProps) {
  const { user } = useAuth();
  const containerRef = useRef<HTMLDivElement>(null);
  const [hidden, setHidden] = useState(false);

  const identity = watermarkText || `@${user?.username || 'مستخدم'} · منصة الملازم`;

  useEffect(() => {
    if (!blurOnHidden) return;

    const handleVisibility = () => {
      if (document.visibilityState === 'hidden') {
        setHidden(true);
        onViolation?.('hidden');
      } else {
        setHidden(false);
      }
    };

    const handleBlur = () => {
      setHidden(true);
      onViolation?.('hidden');
    };

    const handleFocus = () => setHidden(false);

    document.addEventListener('visibilitychange', handleVisibility);
    window.addEventListener('blur', handleBlur);
    window.addEventListener('focus', handleFocus);

    return () => {
      document.removeEventListener('visibilitychange', handleVisibility);
      window.removeEventListener('blur', handleBlur);
      window.removeEventListener('focus', handleFocus);
    };
  }, [blurOnHidden, onViolation]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const blockContext = (e: MouseEvent) => {
      if (disableContextMenu) {
        e.preventDefault();
        onViolation?.('context');
      }
    };

    const blockCopy = (e: ClipboardEvent) => {
      if (disableCopy) {
        e.preventDefault();
        onViolation?.('copy');
      }
    };

    const blockDrag = (e: DragEvent) => e.preventDefault();

    const blockKeys = (e: KeyboardEvent) => {
      // PrtSc (key 44) + اختصارات النسخ
      if (e.key === 'PrintScreen' || e.keyCode === 44) {
        e.preventDefault();
        onViolation?.('screenshot');
        return;
      }
      if (disableCopy && (e.ctrlKey || e.metaKey) && ['c', 'x'].includes(e.key.toLowerCase())) {
        e.preventDefault();
        onViolation?.('copy');
      }
    };

    el.addEventListener('contextmenu', blockContext);
    el.addEventListener('copy', blockCopy);
    el.addEventListener('cut', blockCopy);
    el.addEventListener('dragstart', blockDrag);
    el.addEventListener('keydown', blockKeys);

    return () => {
      el.removeEventListener('contextmenu', blockContext);
      el.removeEventListener('copy', blockCopy);
      el.removeEventListener('cut', blockCopy);
      el.removeEventListener('dragstart', blockDrag);
      el.removeEventListener('keydown', blockKeys);
    };
  }, [disableContextMenu, disableCopy, onViolation]);

  return (
    <div ref={containerRef} className={`protected-root ${className}`} tabIndex={-1} data-owner={identity}>
      {children}
      <div className="protected-watermark" aria-hidden="true" />
      <div className="absolute top-2 left-2 z-10 text-[11px] text-red-700/60 font-semibold bg-pure/70 rounded px-1.5 py-0.5" aria-hidden="true">
        {identity}
      </div>
      {hidden && blurOnHidden && (
        <div className="protected-blur-overlay" aria-hidden="true">
          <span className="protected-lock-icon">📵</span>
          <span className="font-semibold text-lg">المحتوى محمي</span>
          <span className="text-sm opacity-90">يُمنع تصوير الشاشة أو مغادرة الصفحة أثناء القراءة</span>
        </div>
      )}
    </div>
  );
}

export function ProtectionNoticeBar({ text }: { text?: string }) {
  return (
    <div className="protected-notice-bar">
      <Camera className="w-4 h-4 flex-shrink-0" />
      <span>{text || 'هذا المحتوى محمي بحقوق المنصة — يُمنع التصوير أو الالتقاط أو الطباعة'}</span>
    </div>
  );
}
