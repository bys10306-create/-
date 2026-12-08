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
  source: 'teacher' | 'chat';
  paper_title: string;
  objection_status: 'open' | 'resolved' | null;
  objection_text: string | null;
  objection_at: string | null;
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

export interface ChatResult {
  id: number;
  paper_id: number;
  paper_title: string;
  status: HandwrittenStatus;
  total_score: number | null;
  max_score: number | null;
  feedback: string | null;
  questions: { question_id: string; question: string; score: number; max_score: number; feedback: string }[];
  transcript: TranscriptLine[];
  review_reasons: string[];
  reviewed_by_human: boolean;
  reviewer_note: string | null;
  objection_status: 'open' | 'resolved' | null;
}

export interface ChatMessage {
  id: number;
  role: 'student' | 'assistant' | 'reviewer';
  kind: 'text' | 'sheet' | 'result' | 'objection' | 'resolved';
  content: string;
  submission_id: number | null;
  result: ChatResult | null;
  created_at: string | null;
}

export interface ChatPaperOption {
  id: number;
  title: string;
  question_count: number;
}
