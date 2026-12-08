import { Clock, Sparkles, Loader2, Copy, Check } from 'lucide-react';
import { useState } from 'react';
import { Button } from './Button';

interface Scene {
  title: string;
  content: string;
  duration?: number;
}

interface VideoScriptProps {
  data: {
    script: string;
    duration_minutes?: number;
    scenes?: Scene[];
    language?: string;
  };
  onRegenerate?: () => void;
  loading?: boolean;
}

export function VideoScript({ data, onRegenerate, loading }: VideoScriptProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(data.script);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard not available
    }
  };

  const totalDuration = data.scenes?.reduce((sum, s) => sum + (s.duration || 0), 0) || 0;

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <h2 className="text-lg font-semibold text-royal-deep">سيناريو الفيديو التعليمي</h2>
          {data.duration_minutes && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 bg-royal-tint text-royal rounded-full text-xs font-medium">
              <Clock className="w-3 h-3" />
              {data.duration_minutes} دقائق
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={handleCopy}>
            {copied ? <Check className="w-4 h-4 text-green-600 ml-1" /> : <Copy className="w-4 h-4 ml-1" />}
            {copied ? 'تم النسخ' : 'نسخ السيناريو'}
          </Button>
          {onRegenerate && (
            <Button variant="secondary" size="sm" onClick={onRegenerate} disabled={loading}>
              {loading ? <Loader2 className="w-4 h-4 animate-spin ml-1" /> : <Sparkles className="w-4 h-4 ml-1" />}
              إعادة توليد
            </Button>
          )}
        </div>
      </div>

      {data.scenes && data.scenes.length > 0 ? (
        <div className="space-y-4">
          <div className="flex items-center gap-2 text-sm text-muted">
            <Clock className="w-4 h-4" />
            إجمالي مدة المشاهد: {Math.round(totalDuration / 60)} دقيقة
          </div>
          {data.scenes.map((scene, i) => (
            <div key={i} className="bg-ivory border border-royal-deep/10 rounded-xl overflow-hidden">
              <div className="flex items-center justify-between px-4 py-3 bg-ivoryWarm">
                <div className="flex items-center gap-3">
                  <span className="w-8 h-8 rounded-lg bg-royal text-white flex items-center justify-center text-sm font-bold">
                    {i + 1}
                  </span>
                  <span className="font-medium text-royal-deep">{scene.title}</span>
                </div>
                {scene.duration && (
                  <span className="text-xs text-muted">
                    {scene.duration >= 60 ? `${Math.round(scene.duration / 60)} دقيقة` : `${scene.duration} ثانية`}
                  </span>
                )}
              </div>
              <div className="p-4 text-sm text-royal-deep/80 whitespace-pre-wrap">
                {scene.content}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="prose prose-lg max-w-none">
          <p className="whitespace-pre-wrap text-royal-deep/80">{data.script}</p>
        </div>
      )}
    </div>
  );
}