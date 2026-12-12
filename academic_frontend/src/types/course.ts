export interface Course {
  id: number;
  title: string;
  description: string | null;
  category: string | null;
  level: string | null;
  price: number;
  image_url: string | null;
  is_published: boolean;
  instructor_id: number | null;
  average_rating: number;
  ratings_count: number;
  created_at: string;
  updated_at: string | null;
  lessons: Lesson[];
}

export interface Lesson {
  id: number;
  title: string;
  description: string | null;
  content: string | null;
  summary: string | null;
  video_url: string | null;
  video_type: string;
  order: number;
  duration: number | null;
  is_free: boolean;
  course_id: number;
  created_at: string;
}

export interface CourseCreate {
  title: string;
  description?: string;
  category?: string;
  level?: string;
  price?: number;
  image_url?: string;
  is_published?: boolean;
}

export interface Enrollment {
  id: number;
  course_id: number;
  student_id: number;
  status: string;
  progress_percent: number;
  enrolled_at: string;
  completed_at: string | null;
  last_activity_at: string;
  completed_lessons: number;
  total_lessons: number;
  lesson_progress: LessonProgress[];
}

export interface LessonProgress {
  id: number;
  enrollment_id: number;
  lesson_id: number;
  progress_percent: number;
  last_position_seconds: number;
  watch_time_seconds: number;
  completed: boolean;
  last_accessed_at: string;
  completed_at: string | null;
}

export interface LessonProgressReport {
  lesson_id: number;
  title: string;
  order: number;
  duration: number | null;
  progress_percent: number;
  last_position_seconds: number;
  watch_time_seconds: number;
  completed: boolean;
  last_accessed_at: string | null;
}

export interface CourseProgressReport {
  course_id: number;
  course_title: string;
  status: string;
  progress_percent: number;
  completed_lessons: number;
  total_lessons: number;
  total_watch_time_seconds: number;
  last_activity_at: string;
  lessons: LessonProgressReport[];
}

export interface TeacherStudentProgress {
  enrollment_id: number;
  student_id: number;
  username: string;
  full_name: string | null;
  email: string | null;
  status: string;
  progress_percent: number;
  completed_lessons: number;
  total_lessons: number;
  total_watch_time_seconds: number;
  enrolled_at: string;
  last_activity_at: string;
  completed_at: string | null;
}

export interface CourseAnalytics {
  course_id: number;
  course_title: string;
  total_lessons: number;
  total_enrollments: number;
  active_enrollments: number;
  completed_enrollments: number;
  average_progress: number;
  total_watch_time_seconds: number;
  total_completed_lessons: number;
  last_activity_at: string | null;
  students: TeacherStudentProgress[];
}

export interface TeacherCourseSummary {
  course_id: number;
  course_title: string;
  is_published: boolean;
  total_lessons: number;
  total_enrollments: number;
  completed_enrollments: number;
  average_progress: number;
  total_watch_time_seconds: number;
  last_activity_at: string | null;
}

export interface TeacherOverview {
  teacher_id: number;
  teacher_name: string;
  total_courses: number;
  published_courses: number;
  total_lessons: number;
  total_students: number;
  total_enrollments: number;
  completed_enrollments: number;
  average_progress: number;
  total_watch_time_seconds: number;
  last_activity_at: string | null;
  courses: TeacherCourseSummary[];
}

export interface ProgressUpdate {
  progress_percent?: number;
  last_position_seconds?: number;
  watch_time_seconds?: number;
  completed?: boolean;
}

export interface LessonCreate {
  title: string;
  description?: string;
  content?: string;
  video_url?: string;
  video_type?: string;
  order?: number;
  duration?: number;
  is_free?: boolean;
}
