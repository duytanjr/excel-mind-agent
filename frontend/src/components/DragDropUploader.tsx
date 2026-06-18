import React, { useState, useRef } from 'react';
import { FileSpreadsheet, Loader2, AlertCircle } from 'lucide-react';
import { apiService } from '../services/api';
import type { UploadResponse } from '../services/api';

interface DragDropUploaderProps {
  onUploadSuccess: (data: UploadResponse) => void;
}

export const DragDropUploader: React.FC<DragDropUploaderProps> = ({ onUploadSuccess }) => {
  const [isDragActive, setIsDragActive] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setIsDragActive(true);
    } else if (e.type === 'dragleave') {
      setIsDragActive(false);
    }
  };

  const processFile = async (file: File) => {
    // Validate format
    const extension = file.name.split('.').pop()?.toLowerCase();
    if (extension !== 'xlsx' && extension !== 'xls') {
      setError('Định dạng tệp không hợp lệ. Vui lòng tải lên tệp Excel (.xlsx, .xls).');
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const data = await apiService.uploadFile(file);
      onUploadSuccess(data);
    } catch (err: any) {
      console.error(err);
      const detail = err.response?.data?.detail || 'Không thể kết nối đến máy chủ Backend.';
      setError(`Lỗi tải lên: ${detail}`);
    } finally {
      setIsLoading(false);
    }
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragActive(false);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      await processFile(e.dataTransfer.files[0]);
    }
  };

  const handleChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    e.preventDefault();
    if (e.target.files && e.target.files[0]) {
      await processFile(e.target.files[0]);
    }
  };

  const onButtonClick = () => {
    fileInputRef.current?.click();
  };

  return (
    <div className="obsidian-card" style={{ padding: '40px', textAlign: 'center', minHeight: '300px', display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
      <form 
        onDragEnter={handleDrag} 
        onDragOver={handleDrag} 
        onDragLeave={handleDrag} 
        onDrop={handleDrop}
        onSubmit={(e) => e.preventDefault()}
        style={{
          border: isDragActive ? '2px dashed var(--link)' : '1px dashed var(--hairline-strong)',
          borderRadius: '12px',
          padding: '40px 20px',
          backgroundColor: isDragActive ? 'var(--surface-soft)' : 'transparent',
          transition: 'all 0.2s ease',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          cursor: isLoading ? 'not-allowed' : 'pointer'
        }}
        onClick={isLoading ? undefined : onButtonClick}
      >
        <input 
          ref={fileInputRef}
          type="file" 
          id="excel-file-upload" 
          multiple={false} 
          onChange={handleChange}
          accept=".xlsx, .xls"
          style={{ display: 'none' }}
          disabled={isLoading}
        />

        {isLoading ? (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '16px' }}>
            <Loader2 size={40} className="animate-spin" style={{ color: 'var(--link)' }} />
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '12px', letterSpacing: '0.1em', textTransform: 'uppercase', color: 'var(--muted)' }}>
              Đang tải tệp Excel lên máy chủ an toàn...
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '16px' }}>
            <div style={{ 
              width: '64px', 
              height: '64px', 
              display: 'flex', 
              alignItems: 'center', 
              justifyContent: 'center',
              border: '1px solid var(--hairline)',
              borderRadius: '12px',
              color: 'var(--muted)'
            }}>
              <FileSpreadsheet size={32} />
            </div>
            
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              <h3 style={{ fontSize: '15px' }}>Kéo & Thả tệp Excel của bạn tại đây</h3>
              <p style={{ fontSize: '14px', color: 'var(--muted)', margin: 0 }}>
                Hỗ trợ định dạng .xlsx và .xls (Tối đa 100MB)
              </p>
            </div>

            <button 
              type="button" 
              className="pill-button"
              style={{ marginTop: '12px', pointerEvents: 'none' }} // Form handles click
            >
              Chọn tệp tin
            </button>
          </div>
        )}
      </form>

      {error && (
        <div style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: '12px',
          backgroundColor: 'rgba(239, 68, 68, 0.05)',
          borderLeft: '4px solid var(--danger)',
          borderRadius: '12px',
          padding: '16px',
          marginTop: '24px',
          textAlign: 'left'
        }}>
          <AlertCircle size={20} style={{ color: 'var(--danger)', flexShrink: 0, marginTop: '2px' }} />
          <div style={{ fontSize: '14px', color: 'var(--body)' }}>{error}</div>
        </div>
      )}
    </div>
  );
};
export default DragDropUploader;
