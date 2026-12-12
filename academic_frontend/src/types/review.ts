export interface Review {
  id: number;
  course_id: number | null;
  teacher_id: number | null;
  user_id: number;
  username: string | null;
  full_name: string | null;
  rating: number;
  comment: string | null;
  status: 'visible' | 'hidden';
  hide_reason: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface ReviewList {
  items: Review[];
  average_rating: number;
  ratings_count: number;
  total?: number;
}

export interface TeacherProfile {
  teacher_id: number;
  teacher_name: string;
  average_rating: number;
  ratings_count: number;
  published_courses: number;
}
