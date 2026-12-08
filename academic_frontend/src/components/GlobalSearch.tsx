import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileText, GraduationCap, Loader2, Search, X } from 'lucide-react';
import { searchApi } from '../services/api';
import type { SearchHit } from '../types/search';
import { SEARCH_KIND_LABELS, SEARCH_SCOPES } from '../types/search';

const MIN_LENGTH = 2;
const DEBOUNCE_MS = 350;

const KIND_ICONS = {
  course: GraduationCap,
  paper: FileText,
} as const;

/**
 * Header search box with debounced suggestions.
 * Results mix published courses and the user's own exam papers, ranked by the
 * API (title matches first).
 */
export function GlobalSearch() {
  const navigate = useNavigate();
  const [term, setTerm] = useState('');
  const [scope, setScope] = useState<string>('all');
  const [results, setResults] = useState<SearchHit[]>([]);
  const [open, setOpen] = useState(false);
  const [searching, setSearching] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  // Only show hits for the term the user actually typed (avoids stale results).
  const [resolvedTerm, setResolvedTerm] = useState('');

  useEffect(() => {
    const trimmed = term.trim();
    if (trimmed.length < MIN_LENGTH) {
      setResults([]);
      setResolvedTerm('');
      setSearching(false);
      return;
    }

    setSearching(true);
    const timer = setTimeout(async () => {
      try {
        const data = await searchApi.query(trimmed, scope, 8);
        setResults(data.results);
        setResolvedTerm(trimmed);
      } catch {
        setResults([]);
        setResolvedTerm('');
      } finally {
        setSearching(false);
      }
    }, DEBOUNCE_MS);

    return () => clearTimeout(timer);
  }, [term, scope]);

  useEffect(() => {
    const handlePointer = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handlePointer);
    return () => document.removeEventListener('mousedown', handlePointer);
  }, []);

  const clear = useCallback(() => {
    setTerm('');
    setResults([]);
    setOpen(false);
  }, []);

  const goTo = (hit: SearchHit) => {
    setOpen(false);
    setTerm('');
    navigate(hit.link);
  };

  return (
    <div className="relative hidden md:block" ref={containerRef}>
      <div className="flex items-center bg-ivory border border-royal-deep/10 rounded-xl px-3 py-1.5 w-64 xl:w-72 focus-within:bg-pure focus-within:border-gold focus-within:ring-1 focus-within:ring-gold/40">
        <Search className="w-4 h-4 text-gold-dark shrink-0" />
        <input
          type="search"
          value={term}
          onChange={event => {
            setTerm(event.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          placeholder="ابحث في الدورات والملازم…"
          className="bg-transparent border-none outline-none text-xs text-royal-deep px-2 w-full placeholder:text-muted/70"
        />
        {searching && <Loader2 className="w-3.5 h-3.5 animate-spin text-royal shrink-0" />}
        {!searching && term && (
          <button onClick={clear} className="text-muted hover:text-royal-deep shrink-0">
            <X className="w-3.5 h-3.5" />
          </button>
        )}
      </div>

      {open && term.trim().length >= MIN_LENGTH && (
        <div className="absolute right-0 mt-2 w-96 bg-pure rounded-2xl shadow-royal-hero border border-royal-deep/10 overflow-hidden z-50">
          <div className="flex items-center gap-1 px-3 py-2 border-b border-royal-deep/10 bg-ivory">
            {SEARCH_SCOPES.map(item => (
              <button
                key={item.value}
                onClick={() => setScope(item.value)}
                className={`px-2 py-1 rounded-lg text-xs font-bold ${
                  scope === item.value
                    ? 'bg-royal-deep text-pure'
                    : 'text-royal-deep/70 hover:bg-pure'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          <div className="max-h-96 overflow-y-auto">
            {results.length === 0 && !searching && (
              <p className="text-sm text-muted text-center py-6 px-4">
                {resolvedTerm === term.trim()
                  ? `لا نتائج لـ «${term.trim()}». جرّب كلمة أخرى.`
                  : 'اكتب حرفين على الأقل للبحث.'}
              </p>
            )}
            {results.map(hit => {
              const Icon = KIND_ICONS[hit.kind];
              return (
                <button
                  key={`${hit.kind}-${hit.id}`}
                  onClick={() => goTo(hit)}
                  className="w-full text-right flex items-start gap-3 px-4 py-3 border-b border-royal-deep/5 hover:bg-ivory/70"
                >
                  <Icon className="w-4 h-4 text-royal mt-0.5 shrink-0" />
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-royal-deep truncate">{hit.title}</p>
                    {hit.snippet && (
                      <p className="text-xs text-muted truncate mt-0.5">{hit.snippet}</p>
                    )}
                  </div>
                  <span className="text-[10px] text-muted shrink-0 mt-0.5">
                    {SEARCH_KIND_LABELS[hit.kind]}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
