export type QuestionType = 'mcq' | 'true_false' | 'short_answer';
export type Difficulty = 'easy' | 'medium' | 'hard';
export type QuestionSource = 'ministry' | 'custom';
export type QuestionStatus = 'pending' | 'approved' | 'rejected';

export interface Question {
  id: number;
  subject: string;
  grade_level: string;
  branch?: string | null;
  chapter?: string | null;
  topic?: string | null;
  source: QuestionSource;
  year?: number | null;
  difficulty: Difficulty;
  question_type: QuestionType;
  question_text: string;
  options?: string[] | null;
  correct_answer: unknown;
  explanation?: string | null;
  status: QuestionStatus;
  created_by?: number | null;
  reviewed_by?: number | null;
  reviewed_at?: string | null;
  review_note?: string | null;
  created_at: string;
  updated_at?: string | null;
}

export interface QuestionCreate {
  subject: string;
  grade_level?: string;
  branch?: string | null;
  chapter?: string | null;
  topic?: string | null;
  source?: QuestionSource;
  year?: number | null;
  difficulty?: Difficulty;
  question_type?: QuestionType;
  question_text: string;
  options?: string[] | null;
  correct_answer: unknown;
  explanation?: string | null;
}

/** What a student sees: no answer and no explanation. */
export interface TrainingQuestion {
  id: number;
  subject: string;
  grade_level: string;
  branch?: string | null;
  chapter?: string | null;
  topic?: string | null;
  difficulty: Difficulty;
  question_type: QuestionType;
  question_text: string;
  options?: string[] | null;
}

export interface AnswerResult {
  question_id: number;
  is_correct: boolean;
  score: number;
  graded_by: 'auto' | 'lexical' | 'ai';
  feedback?: string | null;
  correct_answer?: unknown;
  explanation?: string | null;
}

export interface SubjectSummary {
  subject: string;
  approved: number;
  pending: number;
}

export interface WeakTopic {
  subject: string;
  topic?: string | null;
  attempts: number;
  correct: number;
  accuracy: number;
}

export interface StudentStats {
  attempts: number;
  correct: number;
  accuracy: number;
  weak_topics: WeakTopic[];
}

export interface ImportRowError {
  row: number;
  message: string;
}

export interface ImportResult {
  created: number;
  skipped: number;
  errors: ImportRowError[];
}
