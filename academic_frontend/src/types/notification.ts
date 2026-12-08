export type NotificationType =
  | 'course.enrolled'
  | 'lesson.video'
  | 'course.completed'
  | 'parent.link'
  | 'content.review'
  | 'subscription'
  | 'system';

export interface AppNotification {
  id: number;
  type: NotificationType;
  title: string;
  body: string | null;
  link: string | null;
  is_read: boolean;
  created_at: string;
}

export interface NotificationList {
  notifications: AppNotification[];
  unread: number;
}

export const NOTIFICATION_ICONS: Record<string, string> = {
  'course.enrolled': '👨‍🎓',
  'lesson.video': '🎬',
  'course.completed': '🎉',
  'parent.link': '👨‍👩‍👧',
  'content.review': '📝',
  subscription: '💳',
  system: '🔔',
};

export function formatRelativeTime(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return '';
  const diffSeconds = Math.round((Date.now() - parsed.getTime()) / 1000);
  if (diffSeconds < 60) return 'الآن';
  if (diffSeconds < 3600) return `قبل ${Math.floor(diffSeconds / 60)} دقيقة`;
  if (diffSeconds < 86400) return `قبل ${Math.floor(diffSeconds / 3600)} ساعة`;
  if (diffSeconds < 604800) return `قبل ${Math.floor(diffSeconds / 86400)} يوم`;
  return parsed.toLocaleDateString('ar-EG', { dateStyle: 'medium' });
}
