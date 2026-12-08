export type SearchKind = 'course' | 'paper';

export interface SearchHit {
  kind: SearchKind;
  id: number;
  title: string;
  snippet: string;
  link: string;
  is_published: boolean;
  created_at: string | null;
  status: string | null;
}

export interface SearchResults {
  query: string;
  scope: string;
  total: number;
  results: SearchHit[];
}

export const SEARCH_SCOPES = [
  { value: 'all', label: 'الكل' },
  { value: 'courses', label: 'الدورات' },
  { value: 'papers', label: 'الملازم' },
] as const;

export const SEARCH_KIND_LABELS: Record<SearchKind, string> = {
  course: 'دورة',
  paper: 'ملزمة',
};
