import { Routes, Route, Navigate } from 'react-router-dom';
import { PaperDetail } from './pages/PaperDetail';
import { ExamPapersList } from './pages/ExamPapersList';
import { Courses } from './pages/Courses';
import { CourseDetail } from './pages/CourseDetail';
import { Login } from './pages/Login';
import { Register } from './pages/Register';
import { Dashboard } from './pages/Dashboard';
import { ParentDashboard } from './pages/ParentDashboard';
import { ChildReportPage } from './pages/ChildReport';
import { TeacherDashboard } from './pages/TeacherDashboard';
import { Billing } from './pages/Billing';
import { Features } from './pages/Features';
import { Exams } from './pages/Exams';
import { Chat } from './pages/Chat';
import { Reviews } from './pages/Reviews';
import { Training } from './pages/Training';
import { MockExam } from './pages/MockExam';
import { QuestionBankManage } from './pages/QuestionBankManage';
import { useAuth } from './context/AuthContext';

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="min-h-screen flex items-center justify-center">جاري التحميل...</div>;
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function TeacherRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="min-h-screen flex items-center justify-center">جاري التحميل...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== 'teacher' && user.role !== 'admin') return <Navigate to="/" replace />;
  return <>{children}</>;
}

function ParentRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="min-h-screen flex items-center justify-center">جاري التحميل...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== 'parent' && user.role !== 'admin') return <Navigate to="/" replace />;
  return <>{children}</>;
}

function PublicRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="min-h-screen flex items-center justify-center">جاري التحميل...</div>;
  if (user) return <Navigate to="/" replace />;
  return <>{children}</>;
}

function App() {
  return (
    <Routes>
      <Route path="/login" element={<PublicRoute><Login /></PublicRoute>} />
      <Route path="/register" element={<PublicRoute><Register /></PublicRoute>} />
      <Route
        path="/"
        element={<ProtectedRoute><Dashboard /></ProtectedRoute>}
      />
      <Route
        path="/papers"
        element={<ProtectedRoute><ExamPapersList /></ProtectedRoute>}
      />
      <Route
        path="/papers/:id"
        element={<ProtectedRoute><PaperDetail /></ProtectedRoute>}
      />
      <Route
        path="/exams"
        element={<ProtectedRoute><Exams /></ProtectedRoute>}
      />
      <Route
        path="/train"
        element={<ProtectedRoute><Training /></ProtectedRoute>}
      />
      <Route
        path="/mock-exam"
        element={<ProtectedRoute><MockExam /></ProtectedRoute>}
      />
      <Route
        path="/question-bank"
        element={<TeacherRoute><QuestionBankManage /></TeacherRoute>}
      />
      <Route
        path="/features"
        element={<ProtectedRoute><Features /></ProtectedRoute>}
      />
      <Route
        path="/courses"
        element={<ProtectedRoute><Courses /></ProtectedRoute>}
      />
      <Route
        path="/courses/:id"
        element={<ProtectedRoute><CourseDetail /></ProtectedRoute>}
      />
      <Route
        path="/parent"
        element={<ParentRoute><ParentDashboard /></ParentRoute>}
      />
      <Route
        path="/parent/children/:studentId/report"
        element={<ParentRoute><ChildReportPage /></ParentRoute>}
      />
      <Route
        path="/teacher"
        element={<TeacherRoute><TeacherDashboard /></TeacherRoute>}
      />
      <Route
        path="/chat"
        element={<ProtectedRoute><Chat /></ProtectedRoute>}
      />
      <Route
        path="/reviews"
        element={<TeacherRoute><Reviews /></TeacherRoute>}
      />
      <Route
        path="/billing"
        element={<ProtectedRoute><Billing /></ProtectedRoute>}
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;