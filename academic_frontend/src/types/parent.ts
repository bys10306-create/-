export interface ParentUserSummary {
  id: number;
  username: string;
  full_name: string | null;
  role: string;
}

export interface ParentStudentLink {
  id: number;
  parent_id: number;
  student_id: number;
  relationship: string;
  status: 'pending' | 'active' | 'rejected';
  created_at: string;
  accepted_at: string | null;
  parent: ParentUserSummary | null;
  student: ParentUserSummary | null;
}

export interface ChildCourseProgress {
  course_id: number;
  course_title: string;
  category: string | null;
  level: string | null;
  instructor_name: string | null;
  status: string;
  progress_percent: number;
  completed_lessons: number;
  total_lessons: number;
  total_watch_time_seconds: number;
  enrolled_at: string | null;
  last_activity_at: string | null;
}

export interface ChildReport {
  student: ParentUserSummary;
  link_id: number;
  relationship: string;
  linked_at: string;
  total_courses: number;
  completed_courses: number;
  average_progress: number;
  total_watch_time_seconds: number;
  total_completed_lessons: number;
  total_lessons: number;
  last_activity_at: string | null;
  generated_at: string;
  courses: ChildCourseProgress[];
}

export interface ChildOverview {
  link_id: number;
  relationship: string;
  student: ParentUserSummary;
  total_courses: number;
  completed_courses: number;
  average_progress: number;
  total_watch_time_seconds: number;
  last_activity_at: string | null;
}

export interface ParentOverview {
  parent: ParentUserSummary;
  children_count: number;
  total_courses: number;
  completed_courses: number;
  average_progress: number;
  total_watch_time_seconds: number;
  last_activity_at: string | null;
  generated_at: string;
  children: ChildOverview[];
}
