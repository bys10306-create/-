export type HandwrittenStatus = 'queued' | 'processing' | 'graded' | 'failed' | 'approved';

export type WordSource = 'read' | 'inferred' | 'needs_review';

export interface TranscriptWord {
  text: string;
  confidence: number;
  source: WordSource;
  original_read?: string | null;
  alternatives?: string[];
  inference_reason?: string | null;
}

export interface TranscriptLine {
  page: number;
  line_no: number;
  question_id?: string | null;
  words: TranscriptWord[];
}

export interface CriterionResult {
  id: string;
  score: number;
  max_points: number;
  justification: string;
  evidence: string;
  depends_on_uncertain: boolean;
}

export interface QuestionResult {
  question_id: string;
  answer_text: string;
  criteria: CriterionResult[];
  total_score: number;
  max_score: number;
  feedback: string;
  requires_review: boolean;
  review_reasons: string[];
}

export interface HandwrittenSubmission {
  id: number;
  paper_id: number;
  student_id: number | null;
  student_name: string;
  page_count: number;
  status: HandwrittenStatus;
  error: string | null;
  transcript: TranscriptLine[] | null;
  questions: QuestionResult[] | null;
  ai_total_score: number | null;
  total_score: number | null;
  max_score: number | null;
  feedback: string | null;
  requires_review: boolean;
  review_reasons: string[] | null;
  segmentation: string | null;
  score_overrides: Record<string, number> | null;
  teacher_note: string | null;
  is_published: boolean;
  approved_at: string | null;
  created_at: string | null;
}

export interface HandwrittenStudentResult {
  id: number;
  paper_id: number;
  paper_title: string;
  total_score: number | null;
  max_score: number | null;
  feedback: string | null;
  teacher_note: string | null;
  questions: { question_id: string; score: number; max_score: number; feedback: string }[];
  created_at: string | null;
}

export interface GradingStatus {
  enabled: boolean;
  webhook: boolean;
  max_pages: number;
}
