export type PaperStatus = 'uploaded' | 'processing' | 'completed' | 'failed';

export type ContentType = 'summary' | 'mind_map' | 'explanation' | 'illustration' | 'video_script' | 'quiz' | 'flashcards' | 'narration';

export type ReviewStatus = 'pending' | 'approved' | 'rejected' | 'edited';

export interface ExamPaper {
  id: number;
  title: string;
  description: string | null;
  tags: string | null;
  file_name: string;
  file_size: number;
  file_type: string;
  status: PaperStatus;
  page_count: number | null;
  owner_id: number | null;
  created_at: string;
  updated_at: string | null;
}

export interface PaperContent {
  id: number;
  paper_id: number;
  content_type: ContentType;
  content_data: Record<string, any>;
  original_text: string | null;
  created_at: string;
  review_status: ReviewStatus | null;
  reviewed_by: number | null;
  reviewed_at: string | null;
  review_note: string | null;
  ai_content_data: Record<string, any> | null;
}

export interface ProcessingLog {
  id: number;
  paper_id: number;
  step: string;
  status: string;
  message: string | null;
  created_at: string;
}

export interface UploadResponse {
  paper: ExamPaper;
  message: string;
}

export interface ProcessingRequest {
  paper_id: number;
  content_types: ContentType[];
}

export interface ProcessingResponse {
  paper_id: number;
  status: PaperStatus;
  message: string;
  contents: PaperContent[];
  /** Background queue that took the job: "celery" (durable) or "asyncio". */
  queue?: string | null;
  job_id?: string | null;
}

export interface AnswerSubmission {
  index: number;
  answer: string | boolean | null;
}

export interface GradedQuestion {
  index: number;
  question: string;
  type: string;
  model_answer: string | boolean | null;
  student_answer: string | boolean | null;
  score: number;
  correct: boolean;
  feedback: string | null;
  /** auto = exact match, ai = semantic grading, lexical = offline fallback. */
  graded_by?: 'auto' | 'ai' | 'lexical' | 'none' | null;
  explanation: string | null;
}

export interface GradeResponse {
  paper_id: number;
  attempt_id: number | null;
  score: number;
  total: number;
  passed: boolean;
  results: GradedQuestion[];
}

export interface ExamAttempt {
  id: number;
  paper_id: number;
  user_id: number | null;
  score: number;
  total: number;
  passed: boolean;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface AuthUser {
  id: number;
  username: string;
  email: string;
  full_name?: string;
  role: string;
  is_active: boolean;
  created_at: string;
}