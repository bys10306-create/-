import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, CheckCheck, Loader2, X } from 'lucide-react';
import { notificationsApi } from '../services/api';
import type { AppNotification } from '../types/notification';
import { NOTIFICATION_ICONS, formatRelativeTime } from '../types/notification';

/**
 * Header bell with the unread badge and a dropdown of recent notifications.
 * Polls the unread count so a notification raised elsewhere (a student joining a
 * course, a parent accepting a link) shows up without a manual refresh.
 */
const POLL_INTERVAL_MS = 60_000;

export function NotificationBell() {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<AppNotification[]>([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const refreshUnread = useCallback(async () => {
    try {
      setUnread(await notificationsApi.getUnreadCount());
    } catch {
      // A failing badge must never break the header.
    }
  }, []);

  const loadItems = useCallback(async () => {
    try {
      setLoading(true);
      const data = await notificationsApi.list(20);
      setItems(data.notifications);
      setUnread(data.unread);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUnread();
    const timer = setInterval(refreshUnread, POLL_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [refreshUnread]);

  // Close the dropdown on an outside click or Escape.
  useEffect(() => {
    if (!open) return;
    const handlePointer = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', handlePointer);
    document.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('mousedown', handlePointer);
      document.removeEventListener('keydown', handleKey);
    };
  }, [open]);

  const toggle = () => {
    const next = !open;
    setOpen(next);
    if (next) loadItems();
  };

  const handleRead = async (notification: AppNotification) => {
    if (!notification.is_read) {
      try {
        await notificationsApi.markRead(notification.id);
        setItems(current =>
          current.map(item => (item.id === notification.id ? { ...item, is_read: true } : item)),
        );
        setUnread(current => Math.max(current - 1, 0));
      } catch {
        // Ignore: the item stays marked as unread and can be retried.
      }
    }
    if (notification.link) {
      setOpen(false);
      navigate(notification.link);
    }
  };

  const handleReadAll = async () => {
    try {
      await notificationsApi.markAllRead();
      setItems(current => current.map(item => ({ ...item, is_read: true })));
      setUnread(0);
    } catch {
      // Ignore and let the next poll resync.
    }
  };

  const handleDismiss = async (notification: AppNotification) => {
    try {
      await notificationsApi.remove(notification.id);
      setItems(current => current.filter(item => item.id !== notification.id));
      if (!notification.is_read) setUnread(current => Math.max(current - 1, 0));
    } catch {
      // Ignore: keep the item visible if deletion failed.
    }
  };

  return (
    <div className="relative" ref={containerRef}>
      <button
        onClick={toggle}
        className="relative w-9 h-9 rounded-xl bg-gold-champagne border border-gold/40 flex items-center justify-center text-gold-dark hover:opacity-90 transition"
        title="الإشعارات"
        aria-label={`الإشعارات${unread ? ` (${unread} غير مقروء)` : ''}`}
      >
        <Bell className="w-4 h-4" />
        {unread > 0 && (
          <span className="absolute -top-1 -left-1 min-w-[16px] h-4 px-1 rounded-full bg-royal-deep text-gold-light text-[9px] font-bold flex items-center justify-center border border-pure">
            {unread > 99 ? '99+' : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute left-0 mt-2 w-80 sm:w-96 bg-pure rounded-3xl shadow-royal-hero border border-royal-deep/10 overflow-hidden z-50">
          <div className="flex items-center justify-between px-4 py-3 border-b border-royal-deep/10 bg-ivory">
            <span className="font-black text-royal-deep font-display">الإشعارات</span>
            {unread > 0 && (
              <button
                onClick={handleReadAll}
                className="text-[11px] text-royal hover:text-gold-dark font-bold hover:underline flex items-center gap-1"
              >
                <CheckCheck className="w-3.5 h-3.5" />
                تعليم الكل كمقروء
              </button>
            )}
          </div>

          <div className="max-h-96 overflow-y-auto">
            {loading && (
              <div className="flex items-center justify-center py-6">
                <Loader2 className="w-5 h-5 animate-spin text-royal" />
              </div>
            )}
            {!loading && items.length === 0 && (
              <p className="text-sm text-muted text-center py-6 px-4">لا توجد إشعارات بعد.</p>
            )}
            {!loading &&
              items.map(notification => (
                <div
                  key={notification.id}
                  className={`group flex items-start gap-3 px-4 py-3 border-b border-royal-deep/5 hover:bg-ivory/70 cursor-pointer ${
                    notification.is_read ? 'opacity-70' : 'bg-gold-champagne/40'
                  }`}
                  onClick={() => handleRead(notification)}
                >
                  <span className="text-lg leading-none mt-0.5">
                    {NOTIFICATION_ICONS[notification.type] || NOTIFICATION_ICONS.system}
                  </span>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-royal-deep truncate">{notification.title}</p>
                    {notification.body && (
                      <p className="text-xs text-royal-deep/70 mt-0.5 line-clamp-2">{notification.body}</p>
                    )}
                    <p className="text-[11px] text-muted mt-1">
                      {formatRelativeTime(notification.created_at)}
                    </p>
                  </div>
                  <button
                    onClick={event => {
                      event.stopPropagation();
                      handleDismiss(notification);
                    }}
                    className="opacity-0 group-hover:opacity-100 text-muted hover:text-red-500"
                    title="حذف"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              ))}
          </div>
        </div>
      )}
    </div>
  );
}
