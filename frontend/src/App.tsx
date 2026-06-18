import React, { useState, useEffect } from 'react';
import { 
  FileSpreadsheet, 
  BarChart3, 
  MessageSquare, 
  Download, 
  Loader2, 
  RefreshCw, 
  Database, 
  Activity, 
  ChevronRight,
  Sparkles,
  LogOut,
  History,
  PlusCircle,
  Trash2
} from 'lucide-react';
import { apiService } from './services/api';
import type { UploadResponse, AnalysisResultData, UploadHistoryItem } from './services/api';
import BrandHeader from './components/BrandHeader';
import DragDropUploader from './components/DragDropUploader';
import MetricGrid from './components/MetricGrid';
import RiskWarnings from './components/RiskWarnings';
import ChatWorkspace from './components/ChatWorkspace';
import AuthOverlay from './components/AuthOverlay';

export const App: React.FC = () => {
  // Authentication / Tenant states
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(false);
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [uploadsHistory, setUploadsHistory] = useState<UploadHistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState<boolean>(false);

  // Session / File state
  const [uploadId, setUploadId] = useState<string | null>(null);
  const [filename, setFilename] = useState<string | null>(null);
  
  // Analysis pipeline state
  const [companyName, setCompanyName] = useState('Công ty Cổ phần ExcelMind');
  const [reportingPeriod, setReportingPeriod] = useState('Quý 1/2026');
  const [analysisId, setAnalysisId] = useState<string | null>(null);
  const [analysisStatus, setAnalysisStatus] = useState<'idle' | 'pending' | 'running' | 'completed' | 'failed'>('idle');
  const [analysisProgress, setAnalysisProgress] = useState(0);
  const [stepDescription, setStepDescription] = useState('Đang khởi tạo tiến trình phân tích...');
  const [analysisResults, setAnalysisResults] = useState<AnalysisResultData | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Layout states
  const [activeTab, setActiveTab] = useState<'report' | 'chat'>('report');
  const [selectedSheetName, setSelectedSheetName] = useState<string>('');
  
  // Download spinners
  const [downloading, setDownloading] = useState<{ pdf: boolean; docx: boolean; xlsx: boolean }>({
    pdf: false,
    docx: false,
    xlsx: false
  });

  // Auto-login check on mount
  useEffect(() => {
    const token = localStorage.getItem('access_token');
    const savedEmail = localStorage.getItem('user_email');
    if (token && savedEmail) {
      setIsAuthenticated(true);
      setUserEmail(savedEmail);
      
      // Fetch history immediately
      fetchHistory();

      // Silently verify profile credentials
      apiService.getProfile().catch((err) => {
        console.error('Session validation error:', err);
        if (err.response?.status === 401) {
          handleLogout();
        }
      });
    }
  }, []);

  // Fetch file uploads & analysis history
  const fetchHistory = async () => {
    setHistoryLoading(true);
    try {
      const data = await apiService.listUploads();
      setUploadsHistory(data.uploads || []);
    } catch (err) {
      console.error('Failed to load uploads history:', err);
    } finally {
      setHistoryLoading(false);
    }
  };

  // Periodic polling for history list if any item is running or pending
  useEffect(() => {
    if (!isAuthenticated) return;
    const hasActiveTask = uploadsHistory.some(
      item => item.analysis?.status === 'running' || item.analysis?.status === 'pending'
    );
    if (!hasActiveTask) return;

    const interval = setInterval(() => {
      fetchHistory();
    }, 4000);

    return () => clearInterval(interval);
  }, [uploadsHistory, isAuthenticated]);

  // Polling loop for active/selected analysis progress
  useEffect(() => {
    if (!analysisId || analysisStatus === 'completed' || analysisStatus === 'failed') return;

    const interval = setInterval(async () => {
      try {
        const data = await apiService.checkAnalysisStatus(analysisId);
        const pct = Math.round(data.progress * 100);
        setAnalysisProgress(pct);
        if (data.step_description) {
          setStepDescription(data.step_description);
        }

        if (data.status === 'completed') {
          setAnalysisStatus('completed');
          setStepDescription('Đã tải xong kết quả phân tích!');
          
          const resultsObj = data.results || data.result;
          if (resultsObj) {
            setAnalysisResults(resultsObj);
            
            const sheets = resultsObj.sheets;
            if (sheets) {
              const keys = Array.isArray(sheets) 
                ? sheets.map(s => s.name)
                : Object.keys(sheets);
              if (keys.length > 0) {
                setSelectedSheetName(keys[0]);
              }
            }
          }
          fetchHistory(); // Refresh history
          clearInterval(interval);
        } else if (data.status === 'failed') {
          setAnalysisStatus('failed');
          setStepDescription('Quá trình phân tích dữ liệu thất bại.');
          setErrorMsg(data.error || 'Quá trình phân tích dữ liệu thất bại.');
          fetchHistory(); // Refresh history
          clearInterval(interval);
        }
      } catch (err) {
        console.error('Active analysis polling error:', err);
      }
    }, 1500);

    return () => clearInterval(interval);
  }, [analysisId, analysisStatus]);

  const handleUploadSuccess = (data: UploadResponse) => {
    setUploadId(data.upload_id);
    setFilename(data.filename);
    setAnalysisResults(null);
    setAnalysisId(null);
    setAnalysisStatus('idle');
    setAnalysisProgress(0);
    setStepDescription('Đang khởi tạo tiến trình phân tích...');
    setErrorMsg(null);
    fetchHistory(); // Sync side panel immediately
  };

  const handleStartAnalysis = async () => {
    if (!uploadId) return;

    setAnalysisStatus('pending');
    setStepDescription('Đang gửi yêu cầu phân tích dữ liệu...');
    setErrorMsg(null);

    try {
      const data = await apiService.startAnalysis(uploadId, companyName, reportingPeriod);
      setAnalysisId(data.analysis_id);
      setAnalysisStatus('running');
      setStepDescription('Đang khởi tạo luồng phân tích chạy ngầm trên máy chủ...');
      fetchHistory(); // Sync state to sidebar
    } catch (err: any) {
      console.error(err);
      setAnalysisStatus('failed');
      setStepDescription('Không thể khởi chạy quy trình phân tích.');
      setErrorMsg(err.response?.data?.detail || 'Không thể khởi chạy quy trình phân tích.');
    }
  };

  const handleResetFile = () => {
    setUploadId(null);
    setFilename(null);
    setAnalysisResults(null);
    setAnalysisId(null);
    setAnalysisStatus('idle');
    setAnalysisProgress(0);
    setStepDescription('Đang khởi tạo tiến trình phân tích...');
    setErrorMsg(null);
  };

  const handleDeleteHistoryItem = async (targetUploadId: string, name: string) => {
    if (!window.confirm(`Bạn có chắc chắn muốn xóa tệp "${name}" và toàn bộ lịch sử phân tích liên quan?`)) {
      return;
    }

    try {
      await apiService.deleteUpload(targetUploadId);
      if (targetUploadId === uploadId) {
        handleResetFile();
      }
      fetchHistory();
    } catch (err: any) {
      console.error('Failed to delete file:', err);
      alert(err.response?.data?.detail || 'Xóa tệp tin thất bại. Vui lòng thử lại sau.');
    }
  };

  const handleDownload = async (format: 'pdf' | 'docx' | 'xlsx') => {
    if (!analysisId) return;

    setDownloading(prev => ({ ...prev, [format]: true }));
    try {
      const blob = await apiService.downloadReport(analysisId, format);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `Bao_cao_ExcelMind_${companyName.replace(/\s+/g, '_')}_${reportingPeriod.replace(/\s+/g, '_')}.${format}`);
      document.body.appendChild(link);
      link.click();
      link.parentNode?.removeChild(link);
    } catch (err) {
      console.error(`Failed to download ${format}:`, err);
      alert(`Lỗi khi tải báo cáo định dạng ${format.toUpperCase()}. Vui lòng thử lại sau.`);
    } finally {
      setDownloading(prev => ({ ...prev, [format]: false }));
    }
  };

  // Select item from left history sidebar
  const handleSelectHistoryItem = async (item: UploadHistoryItem) => {
    setErrorMsg(null);
    setUploadId(item.upload_id);
    setFilename(item.filename);
    
    if (item.analysis) {
      const { analysis_id, status, progress, step_description } = item.analysis;
      setAnalysisId(analysis_id);
      
      const pct = Math.round(progress * 100);
      setAnalysisProgress(pct);
      setAnalysisStatus(status);
      setStepDescription(step_description || 'Đang xử lý...');

      if (status === 'completed') {
        setStepDescription('Đang tải kết quả phân tích cũ...');
        try {
          const data = await apiService.checkAnalysisStatus(analysis_id);
          const resultsObj = data.results || data.result;
          if (resultsObj) {
            setAnalysisResults(resultsObj);
            
            const sheets = resultsObj.sheets;
            if (sheets) {
              const keys = Array.isArray(sheets) 
                ? sheets.map(s => s.name)
                : Object.keys(sheets);
              if (keys.length > 0) {
                setSelectedSheetName(keys[0]);
              }
            }
            setStepDescription('Đã tải xong kết quả phân tích!');
          }
        } catch (err: any) {
          console.error('Failed to restore analysis:', err);
          setErrorMsg('Lỗi khi khôi phục kết quả phân tích cũ. Vui lòng chạy lại phân tích.');
          setAnalysisResults(null);
          setAnalysisStatus('idle');
        }
      } else if (status === 'failed') {
        try {
          const data = await apiService.checkAnalysisStatus(analysis_id);
          setErrorMsg(data.error || 'Quá trình phân tích dữ liệu thất bại.');
        } catch (err) {
          setErrorMsg('Quá trình phân tích dữ liệu thất bại.');
        }
        setAnalysisResults(null);
      } else {
        // running / pending: useEffect polling hook will automatically resume polling
        setAnalysisResults(null);
      }
    } else {
      setAnalysisId(null);
      setAnalysisStatus('idle');
      setAnalysisProgress(0);
      setAnalysisResults(null);
    }
  };

  const handleAuthSuccess = (_token: string, email: string) => {
    setIsAuthenticated(true);
    setUserEmail(email);
    fetchHistory();
  };

  const handleBypass = () => {
    localStorage.setItem('access_token', 'bypass');
    localStorage.setItem('user_email', 'developer@excelmind.local');
    setIsAuthenticated(true);
    setUserEmail('developer@excelmind.local');
    fetchHistory();
  };

  const handleLogout = () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('user_email');
    setIsAuthenticated(false);
    setUserEmail(null);
    setUploadsHistory([]);
    handleResetFile();
  };

  const getSheetsList = (): any[] => {
    if (!analysisResults?.sheets) return [];
    return Array.isArray(analysisResults.sheets) 
      ? analysisResults.sheets 
      : Object.entries(analysisResults.sheets).map(([name, s]) => ({ ...s, name }));
  };

  const activeSheet = getSheetsList().find(s => s.name === selectedSheetName);

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: 'var(--canvas)' }}>
      
      {/* AUTHENTICATION OVERLAY */}
      {!isAuthenticated && (
        <AuthOverlay onAuthSuccess={handleAuthSuccess} onBypass={handleBypass} />
      )}

      {/* SIDEBAR */}
      <div style={{ 
        width: '320px', 
        backgroundColor: 'var(--surface-soft)', 
        borderRight: '1px solid var(--hairline)',
        padding: '30px 24px',
        display: 'flex',
        flexDirection: 'column',
        gap: '24px',
        flexShrink: 0,
        height: '100vh',
        position: 'sticky',
        top: 0
      }}>
        {/* Brand/System Header */}
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
            <FileSpreadsheet size={20} style={{ color: 'var(--link)' }} />
            <span style={{ 
              fontFamily: 'var(--font-mono)', 
              fontSize: '13px', 
              fontWeight: 600, 
              color: 'var(--ink)',
              letterSpacing: '0.1em'
            }}>
              EXCELMIND CONSOLE
            </span>
          </div>
          <div style={{ borderBottom: '1px solid var(--hairline)', paddingBottom: '12px' }} />
        </div>

        {/* Action Button: Start Fresh Upload */}
        <button
          onClick={handleResetFile}
          className="pill-button pill-button-secondary"
          style={{ width: '100%', fontSize: '12px', padding: '10px 16px', display: 'flex', alignItems: 'center', gap: '8px' }}
        >
          <PlusCircle size={14} style={{ color: 'var(--link)' }} />
          Phân tích tệp mới
        </button>

        {/* ANALYSIS HISTORY PANEL */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', flex: 1, overflow: 'hidden' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '10px', fontWeight: 600, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
              📜 Lịch sử phân tích
            </span>
            <button 
              onClick={fetchHistory}
              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', display: 'flex', alignItems: 'center' }}
              title="Làm mới danh sách"
            >
              <RefreshCw size={11} className={historyLoading ? 'animate-spin' : ''} />
            </button>
          </div>

          <div style={{ 
            flex: 1, 
            overflowY: 'auto', 
            display: 'flex', 
            flexDirection: 'column', 
            gap: '8px',
            paddingRight: '4px' 
          }}>
            {historyLoading && uploadsHistory.length === 0 ? (
              <div style={{ textAlign: 'center', padding: '20px 0', color: 'var(--muted-soft)', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px' }}>
                <Loader2 size={16} className="animate-spin" />
                <span style={{ fontSize: '12px' }}>Đang tải lịch sử...</span>
              </div>
            ) : uploadsHistory.length === 0 ? (
              <div style={{ 
                border: '1px dashed var(--hairline)', 
                borderRadius: '12px', 
                padding: '24px 16px', 
                textAlign: 'center',
                color: 'var(--muted-soft)'
              }}>
                <History size={24} style={{ margin: '0 auto 8px auto', display: 'block', opacity: 0.6 }} />
                <p style={{ fontSize: '12px', margin: 0 }}>Chưa có tệp nào được phân tích. Hãy tải lên tệp đầu tiên!</p>
              </div>
            ) : (
              uploadsHistory.map((item, index) => {
                const isActive = item.upload_id === uploadId;
                const status = item.analysis?.status || 'idle';
                
                // Color badges based on status
                let badgeBg = '#f2f4f4';
                let badgeColor = '#7f8c8d';
                let statusLabel = 'Đã tải lên';

                if (status === 'completed') {
                  badgeBg = '#eafaf1';
                  badgeColor = '#27ae60';
                  statusLabel = 'Hoàn thành';
                } else if (status === 'running') {
                  badgeBg = '#fef9e7';
                  badgeColor = '#f39c12';
                  statusLabel = 'Đang phân tích';
                } else if (status === 'pending') {
                  badgeBg = '#ebf5fb';
                  badgeColor = '#2980b9';
                  statusLabel = 'Đang chờ';
                } else if (status === 'failed') {
                  badgeBg = '#fdedec';
                  badgeColor = '#c0392b';
                  statusLabel = 'Thất bại';
                }

                return (
                  <div
                    key={item.upload_id}
                    onClick={() => handleSelectHistoryItem(item)}
                    className={`animate-fade-in-up delay-${Math.min(5, (index % 5) + 1)}`}
                    style={{
                      padding: '12px',
                      backgroundColor: isActive ? 'var(--surface-card)' : 'var(--canvas)',
                      border: isActive ? '1.5px solid var(--link)' : '1px solid var(--hairline)',
                      borderRadius: '12px',
                      cursor: 'pointer',
                      transition: 'all 0.2s ease',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '6px'
                    }}
                    onMouseEnter={(e) => {
                      if (!isActive) e.currentTarget.style.borderColor = 'var(--hairline-strong)';
                    }}
                    onMouseLeave={(e) => {
                      if (!isActive) e.currentTarget.style.borderColor = 'var(--hairline)';
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px' }}>
                      <div style={{ 
                        fontSize: '12px', 
                        fontWeight: 600, 
                        color: 'var(--ink)', 
                        whiteSpace: 'nowrap', 
                        overflow: 'hidden', 
                        textOverflow: 'ellipsis',
                        fontFamily: 'var(--font-mono)',
                        flex: 1
                      }}>
                        📁 {item.filename}
                      </div>
                      
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDeleteHistoryItem(item.upload_id, item.filename);
                        }}
                        style={{
                          background: 'none',
                          border: 'none',
                          cursor: 'pointer',
                          color: 'var(--muted)',
                          padding: '4px',
                          borderRadius: '6px',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          transition: 'all 0.2s ease',
                        }}
                        title="Xóa tệp"
                        onMouseEnter={(e) => e.currentTarget.style.color = 'var(--danger)'}
                        onMouseLeave={(e) => e.currentTarget.style.color = 'var(--muted)'}
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <span style={{ fontSize: '10px', color: 'var(--muted)', fontFamily: 'var(--font-mono)' }}>
                        {item.file_size_mb.toFixed(2)} MB
                      </span>
                      <span style={{ 
                        fontSize: '9px', 
                        fontFamily: 'var(--font-mono)',
                        padding: '2px 8px', 
                        borderRadius: '9999px',
                        backgroundColor: badgeBg,
                        color: badgeColor,
                        fontWeight: 600,
                        display: 'flex',
                        alignItems: 'center',
                        gap: '4px'
                      }}>
                        {status === 'running' && <span style={{ width: '4px', height: '4px', borderRadius: '50%', backgroundColor: badgeColor }} className="animate-pulse" />}
                        {statusLabel}
                      </span>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* WORK MODE SELECTOR */}
        {uploadId && analysisResults && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '10px', color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
              🎯 Chế độ làm việc
            </div>
            
            <button
              onClick={() => setActiveTab('report')}
              className="pill-button"
              style={{
                width: '100%',
                justifyContent: 'flex-start',
                fontSize: '12px',
                padding: '10px 18px',
                backgroundColor: activeTab === 'report' ? 'var(--link)' : 'transparent',
                color: activeTab === 'report' ? '#ffffff' : 'var(--ink)',
                border: activeTab === 'report' ? 'none' : '1px solid var(--hairline-strong)'
              }}
            >
              <BarChart3 size={13} /> Báo cáo & Phân Tích
            </button>

            <button
              onClick={() => setActiveTab('chat')}
              className="pill-button"
              style={{
                width: '100%',
                justifyContent: 'flex-start',
                fontSize: '12px',
                padding: '10px 18px',
                backgroundColor: activeTab === 'chat' ? 'var(--link)' : 'transparent',
                color: activeTab === 'chat' ? '#ffffff' : 'var(--ink)',
                border: activeTab === 'chat' ? 'none' : '1px solid var(--hairline-strong)'
              }}
            >
              <MessageSquare size={13} /> Trò chuyện cùng AI BA
            </button>
          </div>
        )}

        {/* PROFILE & LOGOUT FOOTER */}
        <div style={{ marginTop: 'auto', display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <div style={{ borderBottom: '1px solid var(--hairline)', paddingBottom: '4px' }} />
          
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', padding: '2px' }}>
            <div style={{
              width: '32px',
              height: '32px',
              borderRadius: '50%',
              backgroundColor: 'var(--link)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#ffffff',
              fontWeight: 600,
              fontSize: '12px',
              flexShrink: 0
            }}>
              {userEmail ? userEmail.substring(0, 2).toUpperCase() : 'US'}
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', minWidth: 0, flex: 1 }}>
              <span style={{ fontSize: '12px', fontWeight: 500, color: 'var(--ink)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                {userEmail}
              </span>
              <span style={{ fontSize: '9px', color: 'var(--muted)', fontFamily: 'var(--font-mono)' }}>
                TENANT CONTEXT
              </span>
            </div>
            <button 
              onClick={handleLogout}
              style={{
                background: 'none',
                border: 'none',
                cursor: 'pointer',
                color: 'var(--muted)',
                padding: '6px',
                borderRadius: '8px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                transition: 'all 0.2s ease'
              }}
              title="Đăng xuất"
              onMouseEnter={(e) => e.currentTarget.style.color = 'var(--danger)'}
              onMouseLeave={(e) => e.currentTarget.style.color = 'var(--muted)'}
            >
              <LogOut size={15} />
            </button>
          </div>

          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '9px', color: 'var(--muted-soft)', textAlign: 'center', lineHeight: '1.4' }}>
            EXCELMIND SAAS V1.3.0<br />
            DEEPMIND ADVANCED ENGINEERING
          </div>
        </div>
      </div>
 
      {/* MAIN CONTAINER */}
      <div style={{ flex: 1, padding: '40px 48px', overflowY: 'auto', display: 'flex', flexDirection: 'column' }}>
        
        {/* BRAND HEADER */}
        <BrandHeader />

        {/* NO FILE UPLOADED STATE: SHOW WIDE PREMIUM UPLOADER */}
        {!uploadId && (
          <div className="animate-fade-in-up" style={{ maxWidth: '850px', margin: '0 auto', width: '100%', display: 'flex', flexDirection: 'column', gap: '30px' }}>
            {/* Hero Welcome */}
            <div style={{ textAlign: 'center', padding: '10px 0' }}>
              <h1 style={{ fontSize: '32px', marginBottom: '12px', letterSpacing: '-0.8px' }}>
                AI Business Analyst dành riêng cho Bảng tính Excel
              </h1>
              <p style={{ fontSize: '15px', color: 'var(--muted)', maxWidth: '600px', margin: '0 auto 10px auto' }}>
                Phân tích dữ liệu doanh số, gộp merged cells, phát hiện outlier dị biệt và trò chuyện tự nhiên bằng tiếng Việt với Sandbox Code Sandbox thông minh.
              </p>
            </div>

            {/* Premium DragDrop Uploader */}
            <div className="animate-fade-in-up delay-1">
              <DragDropUploader onUploadSuccess={handleUploadSuccess} />
            </div>

            {/* Instruction Sparkles Card */}
            <div className="obsidian-card animate-fade-in-up delay-2" style={{ padding: '32px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '20px' }}>
                <Sparkles size={20} style={{ color: 'var(--link)' }} />
                <h3 style={{ margin: 0, fontSize: '17px' }}>💡 Bạn có thể làm gì với ExcelMind Agent?</h3>
              </div>
              <ul style={{ 
                fontFamily: 'var(--font-body)', 
                fontSize: '14px', 
                color: 'var(--body)',
                lineHeight: '1.8',
                paddingLeft: '20px',
                display: 'flex',
                flexDirection: 'column',
                gap: '8px'
              }}>
                <li><strong>Xử lý merged cells thông minh:</strong> Tự động gộp ô và điền forward-fill dữ liệu chính xác trước khi tính toán.</li>
                <li><strong>Phân tích liên kết đa sheet:</strong> Khám phá mối quan hệ Khóa chính - Khóa ngoại (PK/FK) giữa các bảng số liệu.</li>
                <li><strong>Phát hiện dị biệt bằng ML:</strong> Nhận diện outliers bằng thuật toán IsolationForest tiên tiến kèm <strong>lời giải thích nghiệp vụ kinh doanh dễ hiểu bằng tiếng Việt</strong>.</li>
                <li><strong>Hội thoại phân tích BA:</strong> Đặt câu hỏi trực tiếp bằng ngôn ngữ tự nhiên để AI lập trình Sandbox tính toán số liệu và vẽ biểu đồ Plotly tương tác.</li>
                <li><strong>Xuất báo cáo chất lượng cao:</strong> Sinh báo cáo PDF, Word và Excel thông minh (có slicers/filters) chỉ với một click.</li>
              </ul>
            </div>
          </div>
        )}

        {/* FILE UPLOADED BUT NOT ANALYZED STATE */}
        {uploadId && !analysisResults && (
          <div className="animate-fade-in-up" style={{ maxWidth: '800px', margin: '0 auto', width: '100%' }}>
            <div className="obsidian-card" style={{ padding: '32px' }}>
              
              {analysisStatus === 'idle' ? (
                <div>
                  <h2 style={{ fontSize: '18px', border: 'none', marginBottom: '16px' }}>⚙️ Cấu Hình Thông Tin Báo Cáo</h2>
                  {filename && (
                    <div style={{ fontSize: '13px', color: 'var(--link)', marginBottom: '16px', fontFamily: 'var(--font-mono)' }}>
                      📁 Tệp tin: {filename}
                    </div>
                  )}
                  <p style={{ fontSize: '14px', color: 'var(--muted)', marginBottom: '24px' }}>
                    Nhập thông tin động để cá nhân hóa trang bìa, header và footer cho các tài liệu PDF, Word, Excel:
                  </p>
                  
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px', marginBottom: '32px' }}>
                    <div>
                      <label style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--muted)', display: 'block', marginBottom: '6px' }}>
                        🏢 TÊN DOANH NGHIỆP / CÔNG TY
                      </label>
                      <input 
                        type="text" 
                        className="flat-input" 
                        value={companyName}
                        onChange={(e) => setCompanyName(e.target.value)}
                      />
                    </div>
                    <div>
                      <label style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--muted)', display: 'block', marginBottom: '6px' }}>
                        📅 KỲ BÁO CÁO (VÍ DỤ: QUÝ 1/2026)
                      </label>
                      <input 
                        type="text" 
                        className="flat-input" 
                        value={reportingPeriod}
                        onChange={(e) => setReportingPeriod(e.target.value)}
                      />
                    </div>
                  </div>

                  <button 
                    onClick={handleStartAnalysis}
                    className="pill-button"
                    style={{ width: '100%', padding: '14px' }}
                  >
                    🚀 Bắt đầu Phân Tích Dữ Liệu Toàn Diện
                  </button>
                </div>
              ) : (
                <div className="animate-fade-in-up" style={{ textAlign: 'center', padding: '40px 0' }}>
                  <Loader2 size={48} className="animate-spin" style={{ color: 'var(--link)', margin: '0 auto 24px auto' }} />
                  <h3 style={{ fontSize: '17px', marginBottom: '12px', fontFamily: 'var(--font-body)', fontWeight: 500, color: 'var(--ink)' }}>
                    Hệ thống đang phân tích bảng số liệu...
                  </h3>
                  {filename && (
                    <p style={{ fontSize: '13px', color: 'var(--muted)', marginTop: '8px' }}>
                      Đang xử lý: <strong>{filename}</strong>
                    </p>
                  )}
                  <div style={{
                    width: '100%',
                    height: '8px',
                    backgroundColor: 'var(--hairline-strong)',
                    margin: '24px 0 16px 0',
                    position: 'relative',
                    borderRadius: '9999px',
                    overflow: 'hidden'
                  }}>
                    <div style={{
                      position: 'absolute',
                      height: '100%',
                      backgroundColor: 'var(--link)',
                      width: `${analysisProgress}%`,
                      borderRadius: '9999px',
                      transition: 'width 0.5s cubic-bezier(0.4, 0, 0.2, 1)'
                    }} />
                  </div>
                  <div style={{ 
                    fontFamily: 'var(--font-body)', 
                    fontSize: '13px', 
                    color: 'var(--muted)', 
                    display: 'flex', 
                    alignItems: 'center', 
                    justifyContent: 'center',
                    gap: '6px' 
                  }}>
                    <span style={{ display: 'inline-block', width: '6px', height: '6px', backgroundColor: 'var(--link)', borderRadius: '50%' }} className="animate-pulse" />
                    <span>{stepDescription}</span>
                    <strong style={{ color: 'var(--link)', marginLeft: '4px' }}>{analysisProgress}%</strong>
                  </div>
                </div>
              )}

              {errorMsg && (
                <div style={{
                  backgroundColor: 'rgba(239, 68, 68, 0.05)',
                  borderLeft: '4px solid var(--danger)',
                  padding: '16px',
                  marginTop: '24px',
                  color: 'var(--danger)',
                  fontSize: '14px',
                  textAlign: 'left'
                }}>
                  {errorMsg}
                </div>
              )}

            </div>
          </div>
        )}

        {/* ANALYSIS RESULTS VIEW */}
        {uploadId && analysisResults && (
          <div style={{ width: '100%' }}>
            {/* Elegant Header with Filename */}
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '20px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span style={{ fontSize: '13px', color: 'var(--muted)', fontFamily: 'var(--font-mono)' }}>TỆP ĐANG XEM:</span>
                <span style={{ fontSize: '13px', fontWeight: 600, color: 'var(--ink)', fontFamily: 'var(--font-mono)', backgroundColor: 'var(--surface-soft)', padding: '4px 12px', borderRadius: '8px', border: '1px solid var(--hairline)' }}>
                  📁 {filename}
                </span>
              </div>
            </div>
            
            {activeTab === 'report' ? (
              // TAB 1: EXECUTIVE ANALYSIS REPORT
              <div className="animate-fade-in-up" style={{ display: 'flex', flexDirection: 'column', gap: '30px' }}>
                
                {/* METRICS SUMMARY */}
                <MetricGrid data={analysisResults} />

                {/* DOWNLOAD ROW */}
                <div className="obsidian-card" style={{ padding: '20px 24px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '20px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <Download size={16} style={{ color: 'var(--link)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '12px', color: 'var(--muted)' }}>
                      TẢI BÁO CÁO NGHIỆP VỤ CAO CẤP:
                    </span>
                  </div>
                  
                  <div style={{ display: 'flex', gap: '16px' }}>
                    <button 
                      onClick={() => handleDownload('pdf')} 
                      className="pill-button pill-button-secondary"
                      disabled={downloading.pdf}
                      style={{ fontSize: '11px', padding: '8px 20px' }}
                    >
                      {downloading.pdf ? <Loader2 size={12} className="animate-spin" /> : 'Biên dịch PDF'}
                    </button>
                    
                    <button 
                      onClick={() => handleDownload('docx')} 
                      className="pill-button pill-button-secondary"
                      disabled={downloading.docx}
                      style={{ fontSize: '11px', padding: '8px 20px' }}
                    >
                      {downloading.docx ? <Loader2 size={12} className="animate-spin" /> : 'Biên dịch Word (DOCX)'}
                    </button>

                    <button 
                      onClick={() => handleDownload('xlsx')} 
                      className="pill-button pill-button-secondary"
                      disabled={downloading.xlsx}
                      style={{ fontSize: '11px', padding: '8px 20px' }}
                    >
                      {downloading.xlsx ? <Loader2 size={12} className="animate-spin" /> : 'Tải Excel Thông Minh (XLSX)'}
                    </button>
                  </div>
                </div>

                {/* PK/FK RELATIONSHIPS */}
                {analysisResults.relationships && analysisResults.relationships.length > 0 && (
                  <div className="obsidian-card animate-fade-in-up delay-1" style={{ padding: '24px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '16px', borderBottom: '1px solid var(--hairline)', paddingBottom: '12px' }}>
                      <Database size={16} style={{ color: 'var(--link)' }} />
                      <h3 style={{ margin: 0 }}>🔗 Quan Hệ Liên Kết Đa Sheet (PK/FK)</h3>
                    </div>
                    <p style={{ fontSize: '14px', color: 'var(--muted)', marginBottom: '16px' }}>
                      Hệ thống tự động phát hiện các liên kết thực thể dựa trên độ trùng khớp giá trị:
                    </p>
                    <ul style={{ listStyleType: 'none', padding: 0, fontFamily: 'var(--font-mono)', fontSize: '13px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
                      {analysisResults.relationships.map((rel, idx) => (
                        <li key={idx} style={{ 
                          padding: '10px 16px', 
                          backgroundColor: 'var(--surface-soft)', 
                          border: '1px solid var(--hairline)',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '12px'
                        }}>
                          <span>Sheet <strong>{rel.from_sheet}</strong> (Cột {rel.from_column})</span>
                          <ChevronRight size={14} style={{ color: 'var(--muted)' }} />
                          <span>Sheet <strong>{rel.to_sheet}</strong> (Cột {rel.to_column})</span>
                          <span style={{ marginLeft: 'auto', color: 'var(--link)', fontSize: '12px' }}>
                            Trùng khớp: {rel.overlap_percentage}% | Kiểu: {rel.relationship_type}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* BUSINESS ANALYST RISK WARNINGS */}
                {analysisResults.business_risks && (
                  <RiskWarnings risks={analysisResults.business_risks} />
                )}

                {/* WORKBOOK PROFILE EXPLORER */}
                <div className="obsidian-card animate-fade-in-up delay-2" style={{ padding: '24px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '20px', borderBottom: '1px solid var(--hairline)', paddingBottom: '12px' }}>
                    <Activity size={16} style={{ color: 'var(--link)' }} />
                    <h3 style={{ margin: 0 }}>📊 CHI TIẾT SỐ LIỆU TỪNG BẢNG TÍNH (SHEETS)</h3>
                  </div>

                  {/* Sheet Tabs selectors */}
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px', marginBottom: '24px' }}>
                    {getSheetsList().map((sheet) => (
                      <button
                        key={sheet.name}
                        onClick={() => setSelectedSheetName(sheet.name)}
                        className="pill-button"
                        style={{
                          fontSize: '11px',
                          padding: '6px 16px',
                          backgroundColor: selectedSheetName === sheet.name ? 'var(--ink)' : 'transparent',
                          color: selectedSheetName === sheet.name ? 'var(--canvas)' : 'var(--ink)',
                          borderColor: selectedSheetName === sheet.name ? 'var(--ink)' : 'var(--hairline-strong)'
                        }}
                      >
                        {sheet.name} ({sheet.quality_score} pts)
                      </button>
                    ))}
                  </div>

                  {activeSheet && (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
                      
                      {/* Sheet Overview Stats */}
                      <div className="metric-grid" style={{ marginBottom: '16px' }}>
                        <div className="metric-item">
                          <div className="label">Tổng số dòng</div>
                          <div className="value">{activeSheet.overview?.shape?.rows || activeSheet.shape?.rows}</div>
                        </div>
                        <div className="metric-item">
                          <div className="label">Tổng số cột</div>
                          <div className="value">{activeSheet.overview?.shape?.cols || activeSheet.shape?.columns || activeSheet.shape?.cols}</div>
                        </div>
                        <div className="metric-item">
                          <div className="label">Bản ghi trùng lặp</div>
                          <div className="value">{activeSheet.overview?.duplicate_rows ?? activeSheet.duplicate_rows ?? 0}</div>
                        </div>
                        <div className="metric-item">
                          <div className="label">Bộ nhớ sử dụng</div>
                          <div className="value">{activeSheet.overview?.memory_usage_kb ? `${activeSheet.overview.memory_usage_kb} KB` : 'N/A'}</div>
                        </div>
                      </div>

                      {/* Sheet Anomalies */}
                      {activeSheet.anomalies && (
                        <div style={{ 
                          border: '1px solid var(--hairline)', 
                          backgroundColor: 'var(--surface-soft)',
                          borderRadius: '12px',
                          padding: '20px' 
                        }}>
                          <div style={{ fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: '13px', color: 'var(--muted)', marginBottom: '12px', textTransform: 'uppercase' }}>
                            🔍 PHÁT HIỆN DỊ BIỆT BẰNG MACHINE LEARNING (OUTLIERS)
                          </div>
                          
                          {Object.keys(activeSheet.anomalies.outliers || {}).length > 0 ? (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                              {Object.entries(activeSheet.anomalies.outliers).map(([col, data]: any) => (
                                <div key={col} style={{ borderBottom: '1px solid var(--hairline)', paddingBottom: '12px' }}>
                                  <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '13px', color: 'var(--ink)', marginBottom: '6px' }}>
                                    <span>Cột: <strong>{col}</strong></span>
                                    <span style={{ color: 'var(--danger)' }}>Số dị biệt: {data.count}</span>
                                  </div>
                                  <p style={{ fontSize: '14px', fontFamily: 'var(--font-body)', color: 'var(--body)', margin: '4px 0 0 0' }}>
                                    <strong>Giải thích nghiệp vụ:</strong> {activeSheet.anomalies.explanations?.[col] || 'Phát hiện phân phối bất thường.'}
                                  </p>
                                </div>
                              ))}
                            </div>
                          ) : (
                            <p style={{ fontSize: '14px', fontStyle: 'italic', color: 'var(--muted)' }}>
                              Không phát hiện dị biệt (outliers) nào trên sheet này.
                            </p>
                          )}
                        </div>
                      )}

                      {/* Sheet Data Preview */}
                      {activeSheet.sample_rows && activeSheet.sample_rows.length > 0 && (
                        <div>
                          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '12px', color: 'var(--muted)', marginBottom: '12px', textTransform: 'uppercase' }}>
                            📋 BẢN XEM TRƯỚC DỮ LIỆU (PREVIEW 10 DÒNG ĐẦU)
                          </div>
                          <div className="precise-table-container">
                            <table className="precise-table">
                              <thead>
                                <tr>
                                  {Object.keys(activeSheet.sample_rows[0]).map((col) => (
                                    <th key={col}>{col}</th>
                                  ))}
                                </tr>
                              </thead>
                              <tbody>
                                {activeSheet.sample_rows.slice(0, 10).map((row: any, rIdx: number) => (
                                  <tr key={rIdx}>
                                    {Object.values(row).map((val: any, vIdx: number) => (
                                      <td key={vIdx}>{val !== null && val !== undefined ? String(val) : ''}</td>
                                    ))}
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      )}

                    </div>
                  )}
                </div>

              </div>
            ) : (
              // TAB 2: AI CHAT BOT WORKSPACE
              <ChatWorkspace uploadId={uploadId} />
            )}

          </div>
        )}

      </div>
    </div>
  );
};

export default App;
