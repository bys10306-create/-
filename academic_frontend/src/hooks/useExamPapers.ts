import { useState, useEffect, useCallback } from 'react';
import { examPapersApi } from '../services/api';
import type { ExamPaper, PaperContent, ProcessingLog } from '../types/exam-paper';

export function useExamPapers() {
  const [papers, setPapers] = useState<ExamPaper[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchPapers = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await examPapersApi.list();
      setPapers(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'فشل في تحميل الملازم');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchPapers();
  }, [fetchPapers]);

  const uploadPaper = async (file: File, title: string, description?: string, tags?: string) => {
    const response = await examPapersApi.upload(file, title, description, tags);
    setPapers(prev => [response.paper, ...prev]);
    return response.paper;
  };

  const deletePaper = async (id: number) => {
    await examPapersApi.delete(id);
    setPapers(prev => prev.filter(p => p.id !== id));
  };

  const updatePaper = async (id: number, data: { title?: string; description?: string }) => {
    const updated = await examPapersApi.update(id, data);
    setPapers(prev => prev.map(p => p.id === id ? updated : p));
    return updated;
  };

  return {
    papers,
    loading,
    error,
    refetch: fetchPapers,
    uploadPaper,
    deletePaper,
    updatePaper,
  };
}

export function useExamPaper(id: number | null) {
  const [paper, setPaper] = useState<ExamPaper | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchPaper = useCallback(async () => {
    if (!id) return;
    try {
      setLoading(true);
      setError(null);
      const data = await examPapersApi.get(id);
      setPaper(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'فشل في تحميل الملزمة');
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchPaper();
  }, [fetchPaper]);

  return { paper, loading, error, refetch: fetchPaper };
}

export function usePaperContents(paperId: number | null) {
  const [contents, setContents] = useState<PaperContent[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchContents = useCallback(async () => {
    if (!paperId) return;
    try {
      setLoading(true);
      setError(null);
      const data = await examPapersApi.getContents(paperId);
      setContents(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'فشل في تحميل المحتوى');
    } finally {
      setLoading(false);
    }
  }, [paperId]);

  useEffect(() => {
    fetchContents();
  }, [fetchContents]);

  return { contents, loading, error, refetch: fetchContents };
}

export function usePaperLogs(paperId: number | null) {
  const [logs, setLogs] = useState<ProcessingLog[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchLogs = useCallback(async () => {
    if (!paperId) return;
    try {
      setLoading(true);
      const data = await examPapersApi.getLogs(paperId);
      setLogs(data);
    } finally {
      setLoading(false);
    }
  }, [paperId]);

  useEffect(() => {
    fetchLogs();
  }, [fetchLogs]);

  return { logs, loading, refetch: fetchLogs };
}

export function useProcessPaper() {
  const [processing, setProcessing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const process = async (paperId: number, contentTypes: string[]) => {
    try {
      setProcessing(true);
      setError(null);
      const result = await examPapersApi.process(paperId, contentTypes);
      return result;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'فشل في المعالجة');
      throw err;
    } finally {
      setProcessing(false);
    }
  };

  return { process, processing, error };
}