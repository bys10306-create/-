import { useState } from 'react';
import { RotateCw, ChevronLeft, ChevronRight, Sparkles, Loader2 } from 'lucide-react';
import { Button } from './Button';

interface CardData {
  front: string;
  back: string;
}

interface FlashcardsProps {
  data: {
    cards: CardData[];
    num_cards?: number;
    language?: string;
  };
  onRegenerate?: () => void;
  loading?: boolean;
}

export function Flashcards({ data, onRegenerate, loading }: FlashcardsProps) {
  const cards = data.cards || [];
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);

  const goPrev = () => {
    setIndex(prev => (prev > 0 ? prev - 1 : cards.length - 1));
    setFlipped(false);
  };

  const goNext = () => {
    setIndex(prev => (prev < cards.length - 1 ? prev + 1 : 0));
    setFlipped(false);
  };

  const card = cards[index];

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <h2 className="text-lg font-semibold text-royal-deep">بطاقات تعليمية</h2>
          <span className="px-2 py-0.5 bg-royal-tint text-royal rounded-full text-xs font-medium">
            {cards.length} بطاقة
          </span>
        </div>
        {onRegenerate && (
          <Button variant="secondary" size="sm" onClick={onRegenerate} disabled={loading}>
            {loading ? <Loader2 className="w-4 h-4 animate-spin ml-1" /> : <Sparkles className="w-4 h-4 ml-1" />}
            إعادة توليد
          </Button>
        )}
      </div>

      {cards.length === 0 ? (
        <div className="text-center py-8 text-muted">لا توجد بطاقات مولّدة</div>
      ) : (
        <div>
          {/* Progress dots */}
          <div className="flex items-center justify-center gap-1.5 mb-4">
            {cards.map((_, i) => (
              <button
                key={i}
                onClick={() => { setIndex(i); setFlipped(false); }}
                className={`w-2.5 h-2.5 rounded-full transition-colors ${i === index ? 'bg-royal' : 'bg-royal-deep/10 hover:bg-royal-deep/20'}`}
                aria-label={`بطاقة ${i + 1}`}
              />
            ))}
          </div>

          {/* Flashcard */}
          <div className="relative max-w-xl mx-auto" style={{ perspective: '1000px' }}>
            <button
              onClick={() => setFlipped(f => !f)}
              className="w-full min-h-[220px] rounded-xl border-2 border-royal-deep/15 shadow-sm cursor-pointer transition-transform duration-500"
              style={{
                transform: flipped ? 'rotateY(180deg)' : 'rotateY(0deg)',
                transformStyle: 'preserve-3d',
              }}
            >
              <div
                className="absolute inset-0 p-8 flex items-center justify-center text-center"
                style={{ backfaceVisibility: 'hidden' }}
              >
                <div>
                  <span className="inline-block px-2 py-0.5 mb-3 rounded-full text-xs font-medium bg-royal-tint text-royal">
                    سؤال / مصلطح
                  </span>
                  <p className="text-lg font-medium text-royal-deep">{card.front}</p>
                </div>
              </div>
              <div
                className="absolute inset-0 p-8 flex items-center justify-center text-center bg-royal-tint rounded-xl"
                style={{ backfaceVisibility: 'hidden', transform: 'rotateY(180deg)' }}
              >
                <div>
                  <span className="inline-block px-2 py-0.5 mb-3 rounded-full text-xs font-medium bg-green-100 text-green-700">
                    الإجابة
                  </span>
                  <p className="text-lg text-royal-deep">{card.back}</p>
                </div>
              </div>
            </button>
          </div>

          {/* Controls */}
          <div className="flex items-center justify-center gap-4 mt-6">
            <Button variant="secondary" onClick={goPrev} disabled={cards.length <= 1}>
              <ChevronRight className="w-5 h-5" />
            </Button>
            <Button variant="ghost" onClick={() => setFlipped(f => !f)} className="gap-2">
              <RotateCw className="w-4 h-4" />
              اقلب البطاقة
            </Button>
            <Button variant="secondary" onClick={goNext} disabled={cards.length <= 1}>
              <ChevronLeft className="w-5 h-5" />
            </Button>
          </div>

          <p className="text-center text-sm text-muted mt-2">
            بطاقة {index + 1} من {cards.length}
          </p>
        </div>
      )}
    </div>
  );
}