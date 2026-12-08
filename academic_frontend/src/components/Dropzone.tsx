import { useCallback, useState, DragEvent, ChangeEvent } from 'react';
import { Upload, X } from 'lucide-react';

interface DropzoneProps {
  onFilesSelect: (files: File[]) => void;
  accept?: string[];
  maxFiles?: number;
  maxSize?: number; // in bytes
  disabled?: boolean;
  className?: string;
}

export function Dropzone({
  onFilesSelect,
  accept = ['.pdf', '.doc', '.docx', '.txt', '.md'],
  maxFiles = 1,
  maxSize = 50 * 1024 * 1024, // 50MB
  disabled = false,
  className = '',
}: DropzoneProps) {
  const [isDragActive, setIsDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const validateFiles = useCallback((files: FileList) => {
    const validFiles: File[] = [];
    const errors: string[] = [];

    Array.from(files).forEach((file) => {
      // Check file type
      const ext = '.' + file.name.split('.').pop()?.toLowerCase();
      if (!accept.includes(ext)) {
        errors.push(`${file.name}: نوع الملف غير مدعوم`);
        return;
      }

      // Check file size
      if (file.size > maxSize) {
        errors.push(`${file.name}: حجم الملف يتجاوز الحد المسموح (${Math.round(maxSize / 1024 / 1024)}MB)`);
        return;
      }

      validFiles.push(file);
    });

    if (errors.length > 0) {
      setError(errors.join('، '));
    } else {
      setError(null);
    }

    // Limit number of files
    return validFiles.slice(0, maxFiles);
  }, [accept, maxFiles, maxSize]);

  const handleDrag = useCallback((e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (!disabled) {
      setIsDragActive(e.type === 'dragenter' || e.type === 'dragover');
    }
  }, [disabled]);

  const handleDrop = useCallback((e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragActive(false);

    if (!disabled && e.dataTransfer.files.length > 0) {
      const validFiles = validateFiles(e.dataTransfer.files);
      if (validFiles.length > 0) {
        onFilesSelect(validFiles);
      }
    }
  }, [disabled, onFilesSelect, validateFiles]);

  const handleFileSelect = useCallback((e: ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      const validFiles = validateFiles(e.target.files);
      if (validFiles.length > 0) {
        onFilesSelect(validFiles);
      }
      e.target.value = ''; // Reset input
    }
  }, [validateFiles, onFilesSelect]);

  const acceptString = accept.join(',');

  return (
    <div className="relative">
      <div
        className={`relative border-2 border-dashed rounded-xl transition-all ${
          isDragActive
            ? 'border-royal bg-royal-tint'
            : error
            ? 'border-red-500 bg-red-50'
            : 'border-royal-deep/20 hover:border-royal/40'
        } ${disabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'} ${className}`}
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
        role="button"
        tabIndex={disabled ? -1 : 0}
        onKeyDown={(e) => {
          if ((e.key === 'Enter' || e.key === ' ') && !disabled) {
            e.preventDefault();
            document.getElementById('file-input')?.click();
          }
        }}
      >
        <input
          id="file-input"
          type="file"
          multiple={maxFiles > 1}
          accept={acceptString}
          onChange={handleFileSelect}
          disabled={disabled}
          className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
          aria-label="اختر الملفات"
        />
        <div className="p-8 text-center">
          <div className="mx-auto w-16 h-16 rounded-full bg-royal-tint flex items-center justify-center mb-4">
            <Upload className="w-8 h-8 text-royal" />
          </div>
          <p className="text-lg font-medium text-royal-deep">
            {isDragActive ? 'أفلِت الملفات هنا' : 'اسحب وأفلِت الملفات أو اضغط للاختيار'}
          </p>
          <p className="mt-1 text-sm text-muted">
            التنسيقات المدعومة: {accept.map(a => a.toUpperCase()).join('، ')}
            {maxSize && ` · الحد الأقصى: ${Math.round(maxSize / 1024 / 1024)}MB`}
          </p>
        </div>
      </div>

      {error && (
        <p className="mt-2 text-sm text-red-600 flex items-center gap-1" role="alert">
          <X className="w-4 h-4" />
          {error}
        </p>
      )}
    </div>
  );
}