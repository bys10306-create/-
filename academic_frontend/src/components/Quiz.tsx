import { useState } from 'react';
import { Check, X, Sparkles, Loader2, RotateCcw, Award } from 'lucide-react';
import { Button } from './Button';
import { examPapersApi } from '../services/api';
import type { GradeResponse, GradedQuestion } from '../types/exam-paper';
import toast from 'react-hot-toast';

interface QuizQuestion {
  type: 'mcq' | 'true_false' | 'short';
  question: string;
  options?: string[];
  answer: string | boolean;
  keywords?: string[];
  explanation?: string;
}

interface QuizProps {
  data: {
    questions: QuizQuestion[];
    num_questions?: number;
    language?: string;
  };
  onRegenerate?: () => void;
  loading?: boolean;
  paperId?: number | null;
}

export function Quiz({ data, onRegenerate, loading, paperId }: QuizProps) {
  const [answers, setAnswers] = useState<Record<number, string | boolean>>({});
  const [showResults, setShowResults] = useState(false);
  const [grade, setGrade] = useState<GradeResponse | null>(null);
  const [grading, setGrading] = useState(false);

  const questions = data.questions || [];
  const answeredCount = Object.keys(answers).length;
  const allAnswered = answeredCount === questions.length && questions.length > 0;

  const isCorrect = (index: number) => {
    if (grade && grade.results.length > 0) {
      const r = grade.results.find((g) => g.index === index);
      return r ? r.correct : false;
    }
    const q = questions[index];
    const a = answers[index];
    if (q.type === 'true_false') return a === q.answer;
    if (q.type === 'mcq') return a === q.answer;
    return typeof a === 'string' && a.trim().length > 0;
  };

  const score = grade
    ? grade.score
    : questions.reduce((acc, _, i) => (isCorrect(i) ? acc + 1 : acc), 0);

  const reset = () => {
    setAnswers({});
    setShowResults(false);
    setGrade(null);
  };

  const handleGrade = async () => {
    if (!paperId) {
      setShowResults(true);
      return;
    }
    setGrading(true);
    try {
      const submissions = Object.entries(answers).map(([index, answer]) => ({
        index: parseInt(index),
        answer,
      }));
      const result = await examPapersApi.grade(paperId, submissions);
      setGrade(result);
      setShowResults(true);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'فشل التصحيح الآلي');
    } finally {
      setGrading(false);
    }
  };

  const getFeedback = (index: number): GradedQuestion | undefined => {
    return grade?.results.find((g) => g.index === index);
  };

  const showAnswer = (index: number) => showResults || answers[index] !== undefined;

  const percent = grade && grade.total > 0 ? Math.round((grade.score / grade.total) * 100) : 0;

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <h2 className="text-lg font-semibold text-royal-deep">اختبار تدريبي</h2>
          <span className="px-2 py-0.5 bg-royal-tint text-royal rounded-full text-xs font-medium">
            {questions.length} سؤال
          </span>
          {paperId && (
            <span className="px-2 py-0.5 bg-blue-100 text-blue-700 rounded-full text-xs font-medium">
              تصحيح آلي بالذكاء
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          {showResults && (
            <div className={`flex items-center gap-2 px-3 py-1 rounded-lg text-sm font-medium ${
              grade
                ? grade.passed
                  ? 'bg-green-100 text-green-700'
                  : 'bg-red-100 text-red-700'
                : score >= questions.length * 0.7
                ? 'bg-green-100 text-green-700'
                : 'bg-yellow-100 text-yellow-700'
            }`}>
              <Award className="w-4 h-4" />
              النتيجة: {score}/{questions.length}
              {grade && <span className="text-xs">({percent}%)</span>}
            </div>
          )}
          <Button variant="secondary" size="sm" onClick={reset} disabled={questions.length === 0}>
            <RotateCcw className="w-4 h-4 ml-1" />
            إعادة
          </Button>
          {onRegenerate && (
            <Button variant="secondary" size="sm" onClick={onRegenerate} disabled={loading}>
              {loading ? <Loader2 className="w-4 h-4 animate-spin ml-1" /> : <Sparkles className="w-4 h-4 ml-1" />}
              إعادة توليد
            </Button>
          )}
        </div>
      </div>

      {questions.length === 0 ? (
        <div className="text-center py-8 text-muted">لا توجد أسئلة مولّدة</div>
      ) : (
        <div className="space-y-6">
          {questions.map((q, index) => {
            const fb = getFeedback(index);
            return (
              <div key={index} className={`border rounded-xl p-4 ${fb && fb.correct ? 'border-green-200 bg-green-50/30' : fb ? 'border-red-200 bg-red-50/30' : 'border-royal-deep/10'}`}>
                <div className="flex items-start gap-3 mb-3">
                  <span className="w-8 h-8 rounded-lg bg-royal text-white flex items-center justify-center text-sm font-bold flex-shrink-0">
                    {index + 1}
                  </span>
                  <div className="flex-1">
                    <p className="font-medium text-royal-deep">{q.question}</p>
                    <span className="inline-block mt-1 px-2 py-0.5 rounded-full text-xs font-medium bg-ivoryWarm text-royal-deep/70">
                      {q.type === 'mcq' ? 'اختيار من متعدد' : q.type === 'true_false' ? 'صح / خطأ' : 'إجابة قصيرة'}
                    </span>
                  </div>
                  {showResults && (
                    <div className={`flex-shrink-0 ${isCorrect(index) ? 'text-green-600' : 'text-red-600'}`}>
                      {isCorrect(index) ? <Check className="w-6 h-6" /> : <X className="w-6 h-6" />}
                    </div>
                  )}
                </div>

                {q.type === 'mcq' && q.options && (
                  <div className="grid gap-2 sm:grid-cols-2">
                    {q.options.map((opt, oi) => {
                      const isSelected = answers[index] === opt;
                      const isCorrectOpt = showResults && opt === q.answer;
                      return (
                        <button
                          key={oi}
                          onClick={() => setAnswers(prev => ({ ...prev, [index]: opt }))}
                          disabled={showResults}
                          className={`flex items-center gap-2 p-3 rounded-lg border-2 text-right transition-colors ${
                            isCorrectOpt
                              ? 'border-green-500 bg-green-50'
                              : isSelected && showResults
                              ? 'border-red-500 bg-red-50'
                              : isSelected
                              ? 'border-royal bg-royal-tint'
                              : 'border-royal-deep/15 hover:border-royal/30'
                          }`}
                        >
                          <span className="w-6 h-6 rounded-full border border-royal-deep/20 flex items-center justify-center text-xs flex-shrink-0">
                            {oi + 1}
                          </span>
                          <span>{opt}</span>
                        </button>
                      );
                    })}
                  </div>
                )}

                {q.type === 'true_false' && (
                  <div className="flex gap-3">
                    {[true, false].map(val => {
                      const isSelected = answers[index] === val;
                      const isCorrectVal = showResults && val === q.answer;
                      return (
                        <button
                          key={String(val)}
                          onClick={() => setAnswers(prev => ({ ...prev, [index]: val }))}
                          disabled={showResults}
                          className={`flex-1 p-3 rounded-lg border-2 font-medium transition-colors ${
                            isCorrectVal
                              ? 'border-green-500 bg-green-50'
                              : isSelected && showResults
                              ? 'border-red-500 bg-red-50'
                              : isSelected
                              ? 'border-royal bg-royal-tint'
                              : 'border-royal-deep/15 hover:border-royal/30'
                          }`}
                        >
                          {val ? 'صح' : 'خطأ'}
                        </button>
                      );
                    })}
                  </div>
                )}

                {q.type === 'short' && (
                  <textarea
                    value={typeof answers[index] === 'string' ? (answers[index] as string) : ''}
                    onChange={(e) => setAnswers(prev => ({ ...prev, [index]: e.target.value }))}
                    disabled={showResults}
                    placeholder="اكتب إجابتك هنا..."
                    rows={2}
                    className="w-full p-3 border-2 border-royal-deep/15 rounded-lg focus:outline-none focus:border-royal"
                  />
                )}

                {showResults && fb && (
                  <div className={`mt-3 p-3 rounded-lg text-sm ${fb.correct ? 'bg-green-100/70 text-green-900' : 'bg-red-100/70 text-red-900'}`}>
                    {fb.type === 'short' ? (
                      <>
                        <div className="flex items-center gap-2 mb-1">
                          <span className="font-medium">الدرجة:</span>
                          <span>{Math.round((fb.score || 0) * 100)}/100</span>
                        </div>
                        {fb.feedback && <p className="text-royal-deep/80">{fb.feedback}</p>}
                        {fb.graded_by === 'lexical' && (
                          <p className="mt-1 text-xs text-amber-700">
                            تم التصحيح بمقارنة لفظية لأن خدمة الذكاء الاصطناعي غير متاحة؛ راجع هذا السؤال يدوياً.
                          </p>
                        )}
                        {fb.model_answer && (
                          <p className="mt-1 text-royal-deep/70">
                            <span className="font-medium">الإجابة النموذجية:</span> {String(fb.model_answer)}
                          </p>
                        )}
                      </>
                    ) : (
                      <>
                        <p>
                          <span className="font-medium">الإجابة الصحيحة:</span> {String(q.answer)}
                        </p>
                        {q.explanation && <div className="mt-1 text-royal-deep/70"><span className="font-medium">الشرح:</span> {q.explanation}</div>}
                      </>
                    )}
                  </div>
                )}

                {showAnswer(index) && !fb && q.explanation && (
                  <div className="mt-3 p-3 bg-ivory rounded-lg text-sm text-royal-deep/80">
                    <span className="font-medium text-royal-deep">الإجابة:</span> {String(q.answer)}
                    {q.explanation && <div className="mt-1 text-royal-deep/70"><span className="font-medium">الشرح:</span> {q.explanation}</div>}
                  </div>
                )}
              </div>
            );
          })}

          <div className="flex justify-end gap-3">
            {grade && (
              <div className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium ${
                grade.passed ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
              }`}>
                {grade.passed ? 'ناجح' : 'راسب'} - {percent}%
              </div>
            )}
            <Button
              onClick={handleGrade}
              disabled={!allAnswered}
              loading={grading}
              className="gap-2"
            >
              {grading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
              تصحيح الإجابات ({answeredCount}/{questions.length})
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
