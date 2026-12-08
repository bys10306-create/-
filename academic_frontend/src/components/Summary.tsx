import { Copy, Check, Sparkles, Loader2 } from 'lucide-react';
import { useState } from 'react';
import { Button } from './Button';
import ReactMarkdown from 'react-markdown';

interface SummaryProps {
  data: {
    summary: string;
    key_points?: string[];
    word_count?: number;
    language?: string;
  };
  onRegenerate?: () => void;
  loading?: boolean;
}

export function Summary({ data, onRegenerate, loading }: SummaryProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(data.summary);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard not available
    }
  };

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-lg font-semibold text-royal-deep">ملخص الملزمة</h2>
        <div className="flex items-center gap-2">
          {data.word_count && (
            <span className="text-sm text-muted">{data.word_count} كلمة</span>
          )}
          <Button variant="secondary" size="sm" onClick={handleCopy}>
            {copied ? <Check className="w-4 h-4 text-green-600 ml-1" /> : <Copy className="w-4 h-4 ml-1" />}
            {copied ? 'تم النسخ' : 'نسخ'}
          </Button>
          {onRegenerate && (
            <Button variant="secondary" size="sm" onClick={onRegenerate} disabled={loading}>
              {loading ? <Loader2 className="w-4 h-4 animate-spin ml-1" /> : <Sparkles className="w-4 h-4 ml-1" />}
              إعادة توليد
            </Button>
          )}
        </div>
      </div>

      <div className="prose prose-lg max-w-none prose-h2:text-lg prose-h2:font-bold prose-h2:text-royal-deep prose-h3:text-base prose-p:text-royal-deep/80 prose-li:text-royal-deep/80">
        <ReactMarkdown>{data.summary}</ReactMarkdown>
      </div>

      {data.key_points && data.key_points.length > 0 && (
        <div className="mt-8">
          <h3 className="text-base font-semibold text-royal-deep mb-3">النقاط الرئيسية</h3>
          <div className="space-y-2">
            {data.key_points.map((point, i) => (
              <div key={i} className="flex items-start gap-2 bg-royal-tint border border-royal-deep/10 rounded-lg p-3">
                <span className="w-6 h-6 rounded-full bg-royal text-white flex items-center justify-center text-xs font-bold flex-shrink-0">
                  {i + 1}
                </span>
                <span className="text-royal-deep">{point}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}