import { Image as ImageIcon, Sparkles, Loader2 } from 'lucide-react';
import { Button } from './Button';

interface Illustration {
  title: string;
  type: string;
  description: string;
}

interface IllustrationsProps {
  data: {
    illustrations: Illustration[];
    language?: string;
  };
  onRegenerate?: () => void;
  loading?: boolean;
}

const TYPE_LABELS: Record<string, { label: string; icon: string; color: string }> = {
  diagram: { label: 'مخطط', icon: '📊', color: 'bg-blue-100 text-blue-700' },
  chart: { label: 'رسم بياني', icon: '📈', color: 'bg-green-100 text-green-700' },
  illustration: { label: 'رسم توضيحي', icon: '🎨', color: 'bg-purple-100 text-purple-700' },
  table: { label: 'جدول', icon: '📋', color: 'bg-yellow-100 text-yellow-700' },
  image: { label: 'صورة', icon: '🖼️', color: 'bg-pink-100 text-pink-700' },
};

export function Illustrations({ data, onRegenerate, loading }: IllustrationsProps) {
  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-lg font-semibold text-royal-deep">الرسوم التوضيحية المقترحة</h2>
        {onRegenerate && (
          <Button variant="secondary" size="sm" onClick={onRegenerate} disabled={loading}>
            {loading ? <Loader2 className="w-4 h-4 animate-spin ml-1" /> : <Sparkles className="w-4 h-4 ml-1" />}
            إعادة توليد
          </Button>
        )}
      </div>

      {data.illustrations.length === 0 ? (
        <div className="text-center py-8">
          <ImageIcon className="w-12 h-12 text-royal/25 mx-auto mb-3" />
          <p className="text-muted">لا توجد رسوم توضيحية مقترحة</p>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {data.illustrations.map((ill, i) => {
            const typeConfig = TYPE_LABELS[ill.type] || TYPE_LABELS.diagram;
            return (
              <div key={i} className="border border-royal-deep/10 rounded-xl p-4 hover:shadow-md transition-shadow">
                <div className="flex items-start gap-3 mb-3">
                  <div className="w-12 h-12 rounded-lg bg-ivory border border-royal-deep/10 flex items-center justify-center flex-shrink-0">
                    <span className="text-2xl">{typeConfig.icon}</span>
                  </div>
                  <div className="flex-1 min-w-0">
                    <h3 className="font-medium text-royal-deep truncate">{ill.title}</h3>
                    <div className="mt-1">
                      <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${typeConfig.color}`}>
                        {typeConfig.label}
                      </span>
                    </div>
                  </div>
                </div>
                <p className="text-sm text-royal-deep/70 line-clamp-3">{ill.description}</p>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}