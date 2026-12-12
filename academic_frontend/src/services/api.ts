import axios from 'axios';
import type { ExamPaper, PaperContent, ProcessingResponse, UploadResponse, ProcessingLog, AnswerSubmission, GradeResponse, ExamAttempt } from '../types/exam-paper';
import type { Course, CourseCreate, Lesson, LessonCreate, Enrollment, LessonProgress, ProgressUpdate, CourseProgressReport, CourseAnalytics, TeacherOverview } from '../types/course';
import type { ChildReport, ParentOverview, ParentStudentLink } from '../types/parent';
import type { AppNotification, NotificationList } from '../types/notification';
import type { SearchResults } from '../types/search';
import type { ChatMessage, ChatPaperOption, GradingStatus, HandwrittenStudentResult, HandwrittenSubmission } from '../types/handwritten';
import type {
  AdminSubscription,
  BillingSummary,
  Checkout,
  CurrentPlan,
  Invoice,
  Plan,
  UsageSummary,
} from '../types/billing';
import type {
  Earning,
  EarningsSummary,
  Payout,
  PurchaseCheckout,
} from '../types/marketplace';
import type {
  ActivationCode,
  CodeBatch,
  CodeBatchPayload,
  RedeemResult,
} from '../types/activation';
import type { Review, ReviewList, TeacherProfile } from '../types/review';

const API_BASE = '/api/v1';

const api = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const message = error.response?.data?.detail || error.message || 'حدث خطأ غير متوقع';
    console.error('API Error:', message);
    return Promise.reject(new Error(message));
  }
);

function getToken(): string | null {
  return localStorage.getItem('access_token');
}

function authHeaders() {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export const authApi = {
  login: async (username: string, password: string) => {
    const form = new URLSearchParams();
    form.append('username', username);
    form.append('password', password);
    const response = await api.post<{ access_token: string; user_id: number; role: string }>(
      '/auth/login',
      form.toString(),
      { headers: { 'Content-Type': 'application/x-www-form-urlencoded' } },
    );
    return response.data;
  },
  register: async (data: { username: string; email: string; password: string; full_name?: string; role?: 'student' | 'teacher' | 'parent' }) => {
    const response = await api.post<{ access_token: string; user_id: number; role: string }>('/auth/register', data);
    return response.data;
  },
  me: async () => {
    const response = await api.get<{ id: number; username: string; email: string; full_name?: string; role: string; is_active: boolean; created_at: string }>('/auth/me', { headers: authHeaders() });
    return response.data;
  },
};

export const examPapersApi = {
  upload: async (file: File, title: string, description?: string, tags?: string): Promise<UploadResponse> => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('title', title);
    if (description) formData.append('description', description);
    if (tags) formData.append('tags', tags);
    const response = await api.post<UploadResponse>('/exam-papers/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data', ...authHeaders() },
    });
    return response.data;
  },
  list: async (params?: { skip?: number; limit?: number; status?: string }): Promise<ExamPaper[]> => {
    const response = await api.get<ExamPaper[]>('/exam-papers', { params, headers: authHeaders() });
    return response.data;
  },
  get: async (id: number): Promise<ExamPaper> => {
    const response = await api.get<ExamPaper>(`/exam-papers/${id}`, { headers: authHeaders() });
    return response.data;
  },
  update: async (id: number, data: { title?: string; description?: string }): Promise<ExamPaper> => {
    const response = await api.patch<ExamPaper>(`/exam-papers/${id}`, data, { headers: authHeaders() });
    return response.data;
  },
  delete: async (id: number): Promise<void> => {
    await api.delete(`/exam-papers/${id}`, { headers: authHeaders() });
  },
  process: async (id: number, contentTypes: string[]): Promise<ProcessingResponse> => {
    const response = await api.post<ProcessingResponse>(`/exam-papers/${id}/process`, { paper_id: id, content_types: contentTypes }, { headers: authHeaders() });
    return response.data;
  },
  getContents: async (id: number): Promise<PaperContent[]> => {
    const response = await api.get<PaperContent[]>(`/exam-papers/${id}/contents`, { headers: authHeaders() });
    return response.data;
  },
  getContentByType: async (id: number, contentType: string): Promise<PaperContent> => {
    const response = await api.get<PaperContent>(`/exam-papers/${id}/contents/${contentType}`, { headers: authHeaders() });
    return response.data;
  },
  getLogs: async (id: number): Promise<ProcessingLog[]> => {
    const response = await api.get<ProcessingLog[]>(`/exam-papers/${id}/logs`, { headers: authHeaders() });
    return response.data;
  },
  getOriginalText: async (id: number): Promise<string> => {
    const response = await api.get<{ text: string }>(`/exam-papers/${id}/text`, { headers: authHeaders() });
    return response.data.text;
  },
  exportContent: async (id: number, contentType: string): Promise<Blob> => {
    const response = await api.get(`/exam-papers/${id}/export/${contentType}`, {
      responseType: 'blob',
      headers: authHeaders(),
    });
    return response.data;
  },
  getTags: async (): Promise<string[]> => {
    const response = await api.get<string[]>('/exam-papers/tags', { headers: authHeaders() });
    return response.data;
  },
  grade: async (id: number, answers: AnswerSubmission[]): Promise<GradeResponse> => {
    const response = await api.post<GradeResponse>(`/exam-papers/${id}/grade`, { answers }, { headers: authHeaders() });
    return response.data;
  },
  getAttempts: async (id: number): Promise<ExamAttempt[]> => {
    const response = await api.get<ExamAttempt[]>(`/exam-papers/${id}/attempts`, { headers: authHeaders() });
    return response.data;
  },
  getPendingReviews: async (id: number): Promise<PaperContent[]> => {
    const response = await api.get<PaperContent[]>(`/exam-papers/${id}/reviews/pending`, { headers: authHeaders() });
    return response.data;
  },
  approveContent: async (contentId: number, note?: string): Promise<PaperContent> => {
    const response = await api.post<PaperContent>(
      `/exam-papers/contents/${contentId}/approve`,
      { note: note || null },
      { headers: authHeaders() },
    );
    return response.data;
  },
  rejectContent: async (contentId: number, note: string): Promise<PaperContent> => {
    const response = await api.post<PaperContent>(
      `/exam-papers/contents/${contentId}/reject`,
      { note },
      { headers: authHeaders() },
    );
    return response.data;
  },
  editContent: async (
    contentId: number,
    contentData: Record<string, any>,
    note?: string,
  ): Promise<PaperContent> => {
    const response = await api.put<PaperContent>(
      `/exam-papers/contents/${contentId}`,
      { content_data: contentData, note: note || null },
      { headers: authHeaders() },
    );
    return response.data;
  },
};

export const parentsApi = {
  requestLink: async (studentId: number, relationship = 'guardian'): Promise<ParentStudentLink> => {
    const response = await api.post<ParentStudentLink>(
      '/parents/links',
      { student_id: studentId, relationship },
      { headers: authHeaders() },
    );
    return response.data;
  },
  listChildren: async (): Promise<ParentStudentLink[]> => {
    const response = await api.get<ParentStudentLink[]>('/parents/children', { headers: authHeaders() });
    return response.data;
  },
  listRequests: async (): Promise<ParentStudentLink[]> => {
    const response = await api.get<ParentStudentLink[]>('/parents/requests', { headers: authHeaders() });
    return response.data;
  },
  acceptLink: async (linkId: number): Promise<ParentStudentLink> => {
    const response = await api.post<ParentStudentLink>(`/parents/links/${linkId}/accept`, {}, { headers: authHeaders() });
    return response.data;
  },
  rejectLink: async (linkId: number): Promise<ParentStudentLink> => {
    const response = await api.post<ParentStudentLink>(`/parents/links/${linkId}/reject`, {}, { headers: authHeaders() });
    return response.data;
  },
  getOverview: async (): Promise<ParentOverview> => {
    const response = await api.get<ParentOverview>('/parents/overview', { headers: authHeaders() });
    return response.data;
  },
  getChildReport: async (studentId: number): Promise<ChildReport> => {
    const response = await api.get<ChildReport>(`/parents/children/${studentId}/report`, { headers: authHeaders() });
    return response.data;
  },
  printChildReport: async (studentId: number): Promise<string> => {
    const response = await api.get<string>(`/parents/children/${studentId}/report/print`, {
      responseType: 'text',
      headers: authHeaders(),
    });
    return response.data;
  },
  downloadChildReportCsv: async (studentId: number): Promise<Blob> => {
    const response = await api.get(`/parents/children/${studentId}/report.csv`, {
      responseType: 'blob',
      headers: authHeaders(),
    });
    return response.data;
  },
};

export const billingApi = {
  listPlans: async (audience?: string): Promise<Plan[]> => {
    const response = await api.get<Plan[]>('/billing/plans', { params: { audience } });
    return response.data;
  },
  getSubscription: async (): Promise<CurrentPlan> => {
    const response = await api.get<CurrentPlan>('/billing/subscription', { headers: authHeaders() });
    return response.data;
  },
  getUsage: async (): Promise<UsageSummary> => {
    const response = await api.get<UsageSummary>('/billing/usage', { headers: authHeaders() });
    return response.data;
  },
  subscribe: async (planCode: string, seats = 1): Promise<Checkout> => {
    const response = await api.post<Checkout>(
      '/billing/subscribe',
      { plan_code: planCode, seats },
      { headers: authHeaders() },
    );
    return response.data;
  },
  listInvoices: async (): Promise<Invoice[]> => {
    const response = await api.get<Invoice[]>('/billing/invoices', { headers: authHeaders() });
    return response.data;
  },
  cancelSubscription: async (): Promise<CurrentPlan> => {
    const response = await api.post<CurrentPlan>('/billing/subscription/cancel', {}, { headers: authHeaders() });
    return response.data;
  },
  adminSummary: async (): Promise<BillingSummary> => {
    const response = await api.get<BillingSummary>('/billing/admin/summary', { headers: authHeaders() });
    return response.data;
  },
  adminListSubscriptions: async (): Promise<AdminSubscription[]> => {
    const response = await api.get<AdminSubscription[]>('/billing/admin/subscriptions', { headers: authHeaders() });
    return response.data;
  },
  adminListInvoices: async (status?: string): Promise<Invoice[]> => {
    const response = await api.get<Invoice[]>('/billing/admin/invoices', {
      params: { status },
      headers: authHeaders(),
    });
    return response.data;
  },
  adminConfirmInvoice: async (invoiceId: number, providerRef?: string): Promise<Invoice> => {
    const response = await api.post<Invoice>(
      `/billing/admin/invoices/${invoiceId}/confirm`,
      { provider_ref: providerRef || null, payment_method: 'manual_transfer' },
      { headers: authHeaders() },
    );
    return response.data;
  },
  adminExtendSubscription: async (subscriptionId: number, days: number, notes?: string): Promise<AdminSubscription> => {
    const response = await api.post<AdminSubscription>(
      `/billing/admin/subscriptions/${subscriptionId}/extend`,
      { days, notes: notes || null },
      { headers: authHeaders() },
    );
    return response.data;
  },
  adminRefundInvoice: async (invoiceId: number): Promise<Invoice> => {
    const response = await api.post<Invoice>(
      `/billing/admin/invoices/${invoiceId}/refund`,
      {},
      { headers: authHeaders() },
    );
    return response.data;
  },
  adminListPayouts: async (status?: string): Promise<Payout[]> => {
    const response = await api.get<Payout[]>('/billing/admin/payouts', {
      params: { status },
      headers: authHeaders(),
    });
    return response.data;
  },
  adminPayoutAction: async (
    payoutId: number,
    action: 'approve' | 'reject' | 'mark-paid',
    payload: { reference?: string; note?: string } = {},
  ): Promise<Payout> => {
    const response = await api.post<Payout>(
      `/billing/admin/payouts/${payoutId}/${action}`,
      { reference: payload.reference || null, note: payload.note || null },
      { headers: authHeaders() },
    );
    return response.data;
  },
  redeemCode: async (code: string): Promise<RedeemResult> => {
    const response = await api.post<RedeemResult>('/billing/redeem', { code }, { headers: authHeaders() });
    return response.data;
  },
  adminCreateCodes: async (payload: CodeBatchPayload): Promise<CodeBatch> => {
    const response = await api.post<CodeBatch>('/billing/admin/codes/batch', payload, { headers: authHeaders() });
    return response.data;
  },
  adminListCodes: async (params?: { status?: string; batch_label?: string; kind?: string }): Promise<ActivationCode[]> => {
    const response = await api.get<ActivationCode[]>('/billing/admin/codes', {
      params,
      headers: authHeaders(),
    });
    return response.data;
  },
  adminDisableCode: async (codeId: number): Promise<ActivationCode> => {
    const response = await api.post<ActivationCode>(
      `/billing/admin/codes/${codeId}/disable`,
      {},
      { headers: authHeaders() },
    );
    return response.data;
  },
};

export const marketplaceApi = {
  earnings: async (status?: string): Promise<Earning[]> => {
    const response = await api.get<Earning[]>('/teacher/earnings', {
      params: { status },
      headers: authHeaders(),
    });
    return response.data;
  },
  earningsSummary: async (): Promise<EarningsSummary> => {
    const response = await api.get<EarningsSummary>('/teacher/earnings/summary', { headers: authHeaders() });
    return response.data;
  },
  payouts: async (): Promise<Payout[]> => {
    const response = await api.get<Payout[]>('/teacher/payouts', { headers: authHeaders() });
    return response.data;
  },
  requestPayout: async (amount: number, note?: string): Promise<Payout> => {
    const response = await api.post<Payout>(
      '/teacher/payouts',
      { amount, note: note || null },
      { headers: authHeaders() },
    );
    return response.data;
  },
};

export const reviewsApi = {
  listCourse: async (courseId: number, skip = 0, limit = 20): Promise<ReviewList> => {
    const response = await api.get<ReviewList>(`/courses/${courseId}/reviews`, {
      params: { skip, limit },
    });
    return response.data;
  },
  createCourse: async (courseId: number, rating: number, comment?: string): Promise<Review> => {
    const response = await api.post<Review>(
      `/courses/${courseId}/reviews`,
      { rating, comment: comment || null },
      { headers: authHeaders() },
    );
    return response.data;
  },
  update: async (reviewId: number, rating?: number, comment?: string): Promise<Review> => {
    const response = await api.patch<Review>(
      `/reviews/${reviewId}`,
      { rating: rating ?? null, comment: comment ?? null },
      { headers: authHeaders() },
    );
    return response.data;
  },
  remove: async (reviewId: number): Promise<void> => {
    await api.delete(`/reviews/${reviewId}`, { headers: authHeaders() });
  },
  listInstructor: async (teacherId: number, skip = 0, limit = 20): Promise<ReviewList> => {
    const response = await api.get<ReviewList>(`/teachers/${teacherId}/reviews`, {
      params: { skip, limit },
    });
    return response.data;
  },
  createInstructor: async (teacherId: number, rating: number, comment?: string): Promise<Review> => {
    const response = await api.post<Review>(
      `/teachers/${teacherId}/reviews`,
      { rating, comment: comment || null },
      { headers: authHeaders() },
    );
    return response.data;
  },
  teacherProfile: async (teacherId: number): Promise<TeacherProfile> => {
    const response = await api.get<TeacherProfile>(`/teachers/${teacherId}`);
    return response.data;
  },
};

export const notificationsApi = {
  list: async (limit = 50, unreadOnly = false): Promise<NotificationList> => {
    const response = await api.get<NotificationList>('/notifications', {
      params: { limit, unread_only: unreadOnly },
      headers: authHeaders(),
    });
    return response.data;
  },
  getUnreadCount: async (): Promise<number> => {
    const response = await api.get<{ unread: number }>('/notifications/unread-count', {
      headers: authHeaders(),
    });
    return response.data.unread;
  },
  markRead: async (notificationId: number): Promise<AppNotification> => {
    const response = await api.post<AppNotification>(
      `/notifications/${notificationId}/read`,
      {},
      { headers: authHeaders() },
    );
    return response.data;
  },
  markAllRead: async (): Promise<number> => {
    const response = await api.post<{ unread: number }>('/notifications/read-all', {}, {
      headers: authHeaders(),
    });
    return response.data.unread;
  },
  remove: async (notificationId: number): Promise<void> => {
    await api.delete(`/notifications/${notificationId}`, { headers: authHeaders() });
  },
};

export const searchApi = {
  query: async (q: string, scope = 'all', limit = 20): Promise<SearchResults> => {
    const response = await api.get<SearchResults>('/search', {
      params: { q, scope, limit },
      headers: authHeaders(),
    });
    return response.data;
  },
};

export const coursesApi = {
  list: async (params?: { mine_only?: boolean }): Promise<Course[]> => {
    const response = await api.get<Course[]>('/courses', { params, headers: authHeaders() });
    return response.data;
  },
  get: async (id: number): Promise<Course> => {
    const response = await api.get<Course>(`/courses/${id}`, { headers: authHeaders() });
    return response.data;
  },
  create: async (data: CourseCreate): Promise<Course> => {
    const response = await api.post<Course>('/courses', data, { headers: authHeaders() });
    return response.data;
  },
  update: async (id: number, data: Partial<CourseCreate>): Promise<Course> => {
    const response = await api.patch<Course>(`/courses/${id}`, data, { headers: authHeaders() });
    return response.data;
  },
  delete: async (id: number): Promise<void> => {
    await api.delete(`/courses/${id}`, { headers: authHeaders() });
  },
  addLesson: async (courseId: number, data: LessonCreate): Promise<Lesson> => {
    const response = await api.post<Lesson>(`/courses/${courseId}/lessons`, data, { headers: authHeaders() });
    return response.data;
  },
  enroll: async (courseId: number): Promise<Enrollment> => {
    const response = await api.post<Enrollment>(`/courses/${courseId}/enroll`, {}, { headers: authHeaders() });
    return response.data;
  },
  purchase: async (courseId: number): Promise<PurchaseCheckout> => {
    const response = await api.post<PurchaseCheckout>(`/courses/${courseId}/purchase`, {}, { headers: authHeaders() });
    return response.data;
  },
  getPurchase: async (courseId: number): Promise<PurchaseCheckout> => {
    const response = await api.get<PurchaseCheckout>(`/courses/${courseId}/purchase`, { headers: authHeaders() });
    return response.data;
  },
  getMyProgress: async (courseId: number): Promise<Enrollment> => {
    const response = await api.get<Enrollment>(`/courses/${courseId}/progress`, { headers: authHeaders() });
    return response.data;
  },
  getProgressReport: async (courseId: number): Promise<CourseProgressReport> => {
    const response = await api.get<CourseProgressReport>(`/courses/${courseId}/report`, { headers: authHeaders() });
    return response.data;
  },
  getEnrollments: async (courseId: number): Promise<Enrollment[]> => {
    const response = await api.get<Enrollment[]>(`/courses/${courseId}/enrollments`, { headers: authHeaders() });
    return response.data;
  },
  updateLessonProgress: async (courseId: number, lessonId: number, data: ProgressUpdate): Promise<LessonProgress> => {
    const response = await api.post<LessonProgress>(
      `/courses/${courseId}/lessons/${lessonId}/progress`,
      data,
      { headers: authHeaders() },
    );
    return response.data;
  },
  getLessonProgress: async (courseId: number, lessonId: number): Promise<LessonProgress> => {
    const response = await api.get<LessonProgress>(
      `/courses/${courseId}/lessons/${lessonId}/progress`,
      { headers: authHeaders() },
    );
    return response.data;
  },
  uploadLessonVideo: async (courseId: number, lessonId: number, file: File): Promise<Lesson> => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await api.post<Lesson>(
      `/courses/${courseId}/lessons/${lessonId}/video`,
      formData,
      { headers: { 'Content-Type': 'multipart/form-data', ...authHeaders() } },
    );
    return response.data;
  },
  getLessons: async (courseId: number): Promise<Lesson[]> => {
    const response = await api.get<Lesson[]>(`/courses/${courseId}/lessons`, { headers: authHeaders() });
    return response.data;
  },
  updateLesson: async (courseId: number, lessonId: number, data: Partial<LessonCreate>): Promise<Lesson> => {
    const response = await api.patch<Lesson>(`/courses/${courseId}/lessons/${lessonId}`, data, { headers: authHeaders() });
    return response.data;
  },
  deleteLesson: async (courseId: number, lessonId: number): Promise<void> => {
    await api.delete(`/courses/${courseId}/lessons/${lessonId}`, { headers: authHeaders() });
  },
  summarizeLesson: async (courseId: number, lessonId: number): Promise<Lesson> => {
    const response = await api.post<Lesson>(`/courses/${courseId}/lessons/${lessonId}/summarize`, {}, { headers: authHeaders() });
    return response.data;
  },
  getCourseAnalytics: async (courseId: number): Promise<CourseAnalytics> => {
    const response = await api.get<CourseAnalytics>(`/courses/${courseId}/analytics`, { headers: authHeaders() });
    return response.data;
  },
  getTeacherOverview: async (): Promise<TeacherOverview> => {
    const response = await api.get<TeacherOverview>('/courses/analytics/overview', { headers: authHeaders() });
    return response.data;
  },
};

export const gradingApi = {
  status: async (): Promise<GradingStatus> => {
    const response = await api.get<GradingStatus>('/grading/status', { headers: authHeaders() });
    return response.data;
  },
  submit: async (paperId: number, files: File[], studentName: string, studentUsername: string): Promise<HandwrittenSubmission> => {
    const formData = new FormData();
    files.forEach(file => formData.append('files', file));
    formData.append('student_name', studentName);
    formData.append('student_username', studentUsername);
    const response = await api.post<HandwrittenSubmission>(`/grading/papers/${paperId}/submissions`, formData, {
      headers: { ...authHeaders(), 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  },
  list: async (paperId: number): Promise<HandwrittenSubmission[]> => {
    const response = await api.get<HandwrittenSubmission[]>(`/grading/papers/${paperId}/submissions`, { headers: authHeaders() });
    return response.data;
  },
  review: async (id: number, body: { scores: Record<string, number>; note?: string; approve: boolean }): Promise<HandwrittenSubmission> => {
    const response = await api.post<HandwrittenSubmission>(`/grading/submissions/${id}/review`, body, { headers: authHeaders() });
    return response.data;
  },
  remove: async (id: number): Promise<void> => {
    await api.delete(`/grading/submissions/${id}`, { headers: authHeaders() });
  },
  mine: async (): Promise<HandwrittenStudentResult[]> => {
    const response = await api.get<HandwrittenStudentResult[]>('/grading/mine', { headers: authHeaders() });
    return response.data;
  },
};

export const chatApi = {
  papers: async (): Promise<ChatPaperOption[]> => {
    const response = await api.get<ChatPaperOption[]>('/chat/papers', { headers: authHeaders() });
    return response.data;
  },
  messages: async (): Promise<ChatMessage[]> => {
    const response = await api.get<ChatMessage[]>('/chat/messages', { headers: authHeaders() });
    return response.data;
  },
  send: async (text: string, paperId: number | null, files: File[]): Promise<ChatMessage[]> => {
    const formData = new FormData();
    formData.append('text', text);
    if (paperId !== null) formData.append('paper_id', String(paperId));
    files.forEach(file => formData.append('files', file));
    const response = await api.post<ChatMessage[]>('/chat/messages', formData, {
      headers: { ...authHeaders(), 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  },
  object: async (submissionId: number, text: string): Promise<ChatMessage[]> => {
    const response = await api.post<ChatMessage[]>(`/chat/submissions/${submissionId}/objection`, { text }, { headers: authHeaders() });
    return response.data;
  },
  objections: async (): Promise<HandwrittenSubmission[]> => {
    const response = await api.get<HandwrittenSubmission[]>('/chat/objections', { headers: authHeaders() });
    return response.data;
  },
  resolve: async (submissionId: number, scores: Record<string, number>, note?: string): Promise<HandwrittenSubmission> => {
    const response = await api.post<HandwrittenSubmission>(`/chat/objections/${submissionId}/resolve`, { scores, note }, { headers: authHeaders() });
    return response.data;
  },
};

export default api;
