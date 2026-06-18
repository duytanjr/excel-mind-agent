import React, { useState, useEffect, useRef } from 'react';
import { Send, Terminal, Play, Loader2, Sparkles, Code, MessageSquare, AlertCircle } from 'lucide-react';
import { apiService } from '../services/api';
import PlotlyChart from './PlotlyChart';

interface ChatMessage {
  sender: 'user' | 'ai';
  text: string;
  code?: string;
  stdout?: string;
  charts?: any[];
  error?: string;
  timestamp: string;
  isExecuting?: boolean;
}

interface ChatWorkspaceProps {
  uploadId: string;
}

export const ChatWorkspace: React.FC<ChatWorkspaceProps> = ({ uploadId }) => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [activeCode, setActiveCode] = useState<string | null>(null);
  const [activeCharts, setActiveCharts] = useState<any[]>([]);
  const [activeStdout, setActiveStdout] = useState<string | null>(null);
  const [activeError, setActiveError] = useState<string | null>(null);
  
  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Initial welcome message from AI BA
    setMessages([
      {
        sender: 'ai',
        text: '👋 Xin chào! Tôi là Trợ lý phân tích BA của bạn. Tôi có thể lập trình trong Sandbox để trích xuất số liệu, tính toán và vẽ các biểu đồ theo yêu cầu tự nhiên bằng tiếng Việt của bạn. Hãy gửi cho tôi yêu cầu của bạn!',
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      }
    ]);
  }, []);

  useEffect(() => {
    // Auto-scroll to bottom of chat
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputValue.trim() || isLoading) return;

    const userText = inputValue;
    setInputValue('');
    setIsLoading(true);

    const timestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    setMessages(prev => [...prev, {
      sender: 'user',
      text: userText,
      timestamp
    }]);

    try {
      const data = await apiService.sendChatMessage(uploadId, sessionId, userText);
      
      // Update session if it's the first response
      if (!sessionId && data.session_id) {
        setSessionId(data.session_id);
      }

      setMessages(prev => [...prev, {
        sender: 'ai',
        text: data.response,
        code: data.code,
        stdout: data.stdout,
        charts: data.charts,
        error: data.error,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      }]);

      // If response has code or charts, put them on the dynamic playground (right side)
      if (data.code) {
        setActiveCode(data.code);
        setActiveStdout(data.stdout || null);
        setActiveError(data.error || null);
      }
      if (data.charts && data.charts.length > 0) {
        setActiveCharts(data.charts);
      } else if (data.code) {
        setActiveCharts([]);
      }

    } catch (err: any) {
      console.error(err);
      const detail = err.response?.data?.detail || 'Không thể liên kết với AI Agent.';
      setMessages(prev => [...prev, {
        sender: 'ai',
        text: `⚠️ Đã xảy ra lỗi khi kết nối với mô hình AI: ${detail}`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleRunCode = async (code: string, messageIndex: number) => {
    // Set loading state in messages
    setMessages(prev => {
      const copy = [...prev];
      copy[messageIndex] = { ...copy[messageIndex], isExecuting: true };
      return copy;
    });

    try {
      const res = await apiService.runSandboxCode(code);
      
      setMessages(prev => {
        const copy = [...prev];
        copy[messageIndex] = { 
          ...copy[messageIndex], 
          isExecuting: false,
          stdout: res.stdout,
          error: res.error
        };
        return copy;
      });

      // Update right side workspace
      setActiveStdout(res.stdout);
      setActiveError(res.error || null);

    } catch (err: any) {
      console.error(err);
      setMessages(prev => {
        const copy = [...prev];
        copy[messageIndex] = { 
          ...copy[messageIndex], 
          isExecuting: false,
          error: err.response?.data?.detail || 'Lỗi thực thi mã trong sandbox.'
        };
        return copy;
      });
    }
  };

  return (
    <div style={{
      display: 'grid',
      gridTemplateColumns: '1fr 1fr',
      gap: '24px',
      height: 'calc(100vh - 220px)',
      minHeight: '550px'
    }}>
      
      {/* LEFT COLUMN: CHAT WINDOW */}
      <div className="obsidian-card animate-fade-in-up" style={{ 
        display: 'flex', 
        flexDirection: 'column', 
        height: '100%',
        margin: 0,
        padding: '24px'
      }}>
        <div style={{ 
          display: 'flex', 
          alignItems: 'center', 
          gap: '8px', 
          borderBottom: '2px solid var(--hairline)',
          paddingBottom: '12px',
          marginBottom: '16px'
        }}>
          <MessageSquare size={18} style={{ color: 'var(--link)' }} />
          <h3 style={{ margin: 0, fontSize: '14px', fontFamily: 'var(--font-mono)' }}>HỘI THOẠI VỚI AI BA</h3>
        </div>

        {/* MESSAGES FLOW */}
        <div style={{ 
          flex: 1, 
          overflowY: 'auto', 
          paddingRight: '8px',
          marginBottom: '16px',
          display: 'flex',
          flexDirection: 'column',
          gap: '16px'
        }}>
          {messages.map((msg, index) => {
            const isUser = msg.sender === 'user';
            
            return (
              <div 
                key={index}
                style={{
                  alignSelf: isUser ? 'flex-end' : 'flex-start',
                  maxWidth: '85%',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: isUser ? 'flex-end' : 'flex-start'
                }}
              >
                {/* Speaker tag in Monospace */}
                <div style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '10px',
                  color: 'var(--muted)',
                  textTransform: 'uppercase',
                  letterSpacing: '0.05em',
                  marginBottom: '4px'
                }}>
                  {isUser ? 'QUÝ KHÁCH' : 'BUSINESS ANALYST AI'} · {msg.timestamp}
                </div>

                {/* Text card - Pinterest style speech bubble */}
                <div 
                  className={isUser ? "message-bubble-user" : "message-bubble-assistant"}
                  style={{
                    backgroundColor: isUser ? 'var(--link)' : 'var(--canvas)',
                    border: isUser ? 'none' : '1px solid var(--hairline)',
                    borderRadius: isUser ? '16px 16px 2px 16px' : '16px 16px 16px 2px',
                    padding: '16px',
                    color: isUser ? '#ffffff' : 'var(--body)',
                    fontFamily: isUser ? 'var(--font-display)' : 'var(--font-body)',
                    fontSize: '14px',
                    lineHeight: '1.6',
                    whiteSpace: 'pre-wrap'
                  }}
                >
                  {msg.text}

                  {/* If AI provided code inside chat message */}
                  {!isUser && msg.code && (
                    <div style={{ marginTop: '16px', borderTop: '1px solid var(--hairline)', paddingTop: '12px' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--muted)', display: 'flex', alignItems: 'center', gap: '6px' }}>
                          <Code size={13} /> ALGORITHM GENERATED
                        </span>
                        
                        <button
                          onClick={() => handleRunCode(msg.code!, index)}
                          disabled={msg.isExecuting}
                          className="pill-button pill-button-secondary"
                          style={{ padding: '4px 12px', fontSize: '10px' }}
                        >
                          {msg.isExecuting ? (
                            <>
                              <Loader2 size={10} className="animate-spin" /> Đang chạy...
                            </>
                          ) : (
                            <>
                              <Play size={10} /> Chạy Sandbox
                            </>
                          )}
                        </button>
                      </div>
                      
                      <pre style={{
                        backgroundColor: '#1e1e1a',
                        border: '1px solid var(--hairline)',
                        borderRadius: '12px',
                        padding: '12px',
                        overflowX: 'auto',
                        fontSize: '12px',
                        color: '#f6f6f3'
                      }}>
                        {msg.code}
                      </pre>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
          
          {isLoading && (
            <div style={{ alignSelf: 'flex-start', display: 'flex', alignItems: 'center', gap: '10px', color: 'var(--muted)' }}>
              <Sparkles size={16} className="animate-pulse" style={{ color: 'var(--link)' }} />
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '12px' }}>AI đang tính toán dữ liệu...</span>
            </div>
          )}
          
          <div ref={chatEndRef} />
        </div>

        {/* INPUT BOX */}
        <form onSubmit={handleSend} style={{ display: 'flex', gap: '12px' }}>
          <input
            type="text"
            className="flat-input"
            placeholder="Yêu cầu trích xuất dữ liệu, vẽ biểu đồ..."
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            disabled={isLoading}
            style={{ flex: 1 }}
          />
          <button 
            type="submit" 
            className="pill-button"
            style={{ padding: '10px 20px', flexShrink: 0 }}
            disabled={isLoading || !inputValue.trim()}
          >
            <Send size={14} />
          </button>
        </form>
      </div>

      {/* RIGHT COLUMN: WORKSPACE (DYNAMIC VISUALIZER & SANDBOX EXECUTION) */}
      <div className="obsidian-card animate-fade-in-up delay-1" style={{ 
        display: 'flex', 
        flexDirection: 'column', 
        height: '100%',
        margin: 0,
        padding: '24px'
      }}>
        <div style={{ 
          display: 'flex', 
          alignItems: 'center', 
          gap: '8px', 
          borderBottom: '2px solid var(--hairline)',
          paddingBottom: '12px',
          marginBottom: '16px'
        }}>
          <Terminal size={18} style={{ color: 'var(--link)' }} />
          <h3 style={{ margin: 0, fontSize: '14px', fontFamily: 'var(--font-mono)' }}>SÂN CHƠI THỰC THI SANDBOX & BIỂU ĐỒ</h3>
        </div>

        <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '20px' }}>
          {activeCharts && activeCharts.length > 0 ? (
            <div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--muted)', marginBottom: '8px', textTransform: 'uppercase' }}>
                📊 BIỂU ĐỒ TRỰC QUAN ĐỘNG
              </div>
              {activeCharts.map((chart, cIdx) => (
                <div key={cIdx} style={{ marginBottom: '16px' }}>
                  <PlotlyChart spec={chart} />
                </div>
              ))}
            </div>
          ) : (
            <div style={{ 
              height: '200px', 
              border: '1px dashed var(--hairline)', 
              borderRadius: '16px',
              display: 'flex', 
              alignItems: 'center', 
              justifyContent: 'center', 
              color: 'var(--muted-soft)',
              fontFamily: 'var(--font-mono)',
              fontSize: '12px'
            }}>
              Không có biểu đồ hiển thị. Nhờ AI vẽ để xem tại đây!
            </div>
          )}

          {activeCode && (
            <div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--muted)', marginBottom: '8px', textTransform: 'uppercase' }}>
                💻 MÃ PYTHON SANDBOX ĐANG HIỆN HÀNH
              </div>
              <pre style={{
                backgroundColor: '#1e1e1a',
                border: '1px solid var(--hairline)',
                borderRadius: '12px',
                padding: '16px',
                overflowX: 'auto',
                fontSize: '12px',
                color: '#f6f6f3',
                fontFamily: 'var(--font-mono)'
              }}>
                {activeCode}
              </pre>
            </div>
          )}

          {activeStdout && (
            <div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--muted)', marginBottom: '8px', textTransform: 'uppercase' }}>
                💻 KẾT QUẢ IN RA CONSOLE (STDOUT)
              </div>
              <pre style={{
                backgroundColor: '#1e1e1a',
                border: '1px solid var(--hairline)',
                borderLeft: '4px solid var(--success)',
                borderRadius: '12px',
                padding: '16px',
                overflowX: 'auto',
                fontSize: '12px',
                color: '#5fa657',
                fontFamily: 'var(--font-mono)',
                whiteSpace: 'pre-wrap'
              }}>
                {activeStdout}
              </pre>
            </div>
          )}

          {activeError && (
            <div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--muted)', marginBottom: '8px', textTransform: 'uppercase' }}>
                🚨 THÔNG BÁO LỖI THỰC THI (ERROR)
              </div>
              <div style={{
                backgroundColor: '#fdf2f2',
                border: '1px solid #fde8e8',
                borderLeft: '4px solid var(--danger)',
                borderRadius: '12px',
                padding: '16px',
                color: 'var(--danger)',
                fontFamily: 'var(--font-mono)',
                fontSize: '12px',
                display: 'flex',
                alignItems: 'flex-start',
                gap: '8px'
              }}>
                <AlertCircle size={14} style={{ flexShrink: 0, marginTop: '2px' }} />
                <span>{activeError}</span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
export default ChatWorkspace;
