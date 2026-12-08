import { useState } from 'react';
import { Volume2, Pause, Play, Sparkles, Loader2 } from 'lucide-react';
import { Button } from './Button';

interface NarrationProps {
  data: {
    script: string;
    paragraphs?: string[];
    language?: string;
    estimated_seconds?: number;
  };
  onRegenerate?: () => void;
  loading?: boolean;
}

export function Narration({ data, onRegenerate, loading }: NarrationProps) {
  const paragraphs = data.paragraphs && data.paragraphs.length > 0 ? data.paragraphs : (data.script ? [data.script] : []);
  const [currentPara, setCurrentPara] = useState(0);
  const [speaking, setSpeaking] = useState(false);

  const speak = (text: string) => {
    if (!('speechSynthesis' in window)) return;
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = data.language === 'en' ? 'en-US' : 'ar-SA';
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
    setSpeaking(true);
  };

  const stopAll = () => {
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    setSpeaking(false);
  };

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <h2 className="text-lg font-semibold text-royal-deep">نص سردي صوتي</h2>
          {data.estimated_seconds && (
            <span className="px-2 py-0.5 bg-royal-tint text-royal rounded-full text-xs font-medium">
              ~{Math.ceil(data.estimated_seconds / 60)} دقيقة
            </span>
          )}
        </div>
        {onRegenerate && (
          <Button variant="secondary" size="sm" onClick={onRegenerate} disabled={loading}>
            {loading ? <Loader2 className="w-4 h-4 animate-spin ml-1" /> : <Sparkles className="w-4 h-4 ml-1" />}
            إعادة توليد
          </Button>
        )}
      </div>

      {paragraphs.length === 0 ? (
        <div className="text-center py-8 text-muted">لا يوجد نص سردي مولّد</div>
      ) : (
        <div>
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2 text-sm text-muted">
              <Volume2 className="w-4 h-4" />
              قراءة صوتية متاحة عبر متصفحك
            </div>
            <div className="flex items-center gap-2">
              <Button variant="secondary" size="sm" onClick={() => speak(paragraphs.join(' '))}>
                {speaking ? <Pause className="w-4 h-4 ml-1" /> : <Play className="w-4 h-4 ml-1" />}
                {speaking ? 'إيقاف' : 'تشغيل الكل'}
              </Button>
              <Button variant="ghost" size="sm" onClick={stopAll} disabled={!speaking}>
                إيقاف
              </Button>
            </div>
          </div>

          {paragraphs.length > 1 && (
            <div className="flex gap-2 mb-4 overflow-x-auto pb-1">
              {paragraphs.map((_, i) => (
                <button
                  key={i}
                  onClick={() => setCurrentPara(i)}
                  className={`px-3 py-1 rounded-full text-xs font-medium whitespace-nowrap transition-colors ${
                    currentPara === i ? 'bg-royal text-white' : 'bg-ivoryWarm text-royal-deep/70 hover:bg-royal-deep/10'
                  }`}
                >
                  فقرة {i + 1}
                </button>
              ))}
            </div>
          )}

          <div className="bg-ivory border border-royal-deep/10 rounded-xl p-6">
            {paragraphs.length > 1 ? (
              <>
                <p className="text-royal-deep text-lg leading-relaxed whitespace-pre-wrap">{paragraphs[currentPara]}</p>
                <div className="flex justify-center mt-4">
                  <Button variant="secondary" size="sm" onClick={() => speak(paragraphs[currentPara])}>
                    <Play className="w-4 h-4 ml-1" />
                    تشغيل هذه الفقرة
                  </Button>
                </div>
              </>
            ) : (
              <p className="text-royal-deep text-lg leading-relaxed whitespace-pre-wrap">{paragraphs[0]}</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}