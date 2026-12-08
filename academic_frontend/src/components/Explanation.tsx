import { Sparkles, Loader2 } from 'lucide-react';
import { Button } from './Button';
import ReactMarkdown from 'react-markdown';

interface ExplanationProps {
  data: {
    explanation: string;
    level?: string;
    sections?: { title: string; content: string }[];
    language?: string;
  };
  onRegenerate?: () => void;
  loading?: boolean;
}

export function Explanation({ data, onRegenerate, loading }: ExplanationProps) {
  const levelLabels: Record<string, string> = {
    beginner: 'مبتدئ',
    intermediate: 'متوسط',
    advanced: 'متقدم',
  };

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <h2 className="text-lg font-semibold text-royal-deep">شرح المحتوى</h2>
          {data.level && (
            <span className="px-2 py-0.5 bg-royal-tint text-royal rounded-full text-xs font-medium">
              المستوى: {levelLabels[data.level] || data.level}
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

      <div className="prose prose-lg max-w-none">
        <ReactMarkdown>{data.explanation}</ReactMarkdown>
      </div>

      {data.sections && data.sections.length > 0 && (
        <div className="mt-8 space-y-4">
          {data.sections.map((section, i) => (
            <div key={i} className="bg-ivory border border-royal-deep/10 rounded-lg p-4">
              <h4 className="font-semibold text-royal-deep mb-2">{section.title}</h4>
              <div className="prose max-w-none prose-p:text-royal-deep/80">
                <ReactMarkdown>{section.content}</ReactMarkdown>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}