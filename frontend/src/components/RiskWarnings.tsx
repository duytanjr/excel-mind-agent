import React from 'react';
import { AlertTriangle, AlertCircle } from 'lucide-react';
import type { BusinessRisk } from '../services/api';

interface RiskWarningsProps {
  risks: BusinessRisk[];
}

export const RiskWarnings: React.FC<RiskWarningsProps> = ({ risks }) => {
  if (!risks || risks.length === 0) return null;

  return (
    <div className="obsidian-card animate-fade-in-up" style={{ padding: '24px' }}>
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '12px',
        borderBottom: '1px solid var(--hairline)',
        paddingBottom: '16px',
        marginBottom: '24px'
      }}>
        <AlertTriangle size={24} style={{ color: 'var(--warning)' }} />
        <h2 style={{ margin: 0, border: 'none', padding: 0, fontSize: '18px' }}>
          🚨 Báo Cáo Cảnh Báo Rủi Ro Nghiệp Vụ & Khuyến Nghị (BA Engine)
        </h2>
      </div>

      <p style={{ fontSize: '14px', color: 'var(--muted)', marginBottom: '24px' }}>
        Hệ thống AI Business Analyst đã phân tích số liệu trên các bảng tính và tự động dò ra các rủi ro vận hành thực tiễn kèm hành động khắc phục đề xuất:
      </p>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
        {risks.map((risk, index) => {
          const isHigh = risk.impact === 'High';
          const indicatorColor = isHigh ? 'var(--danger)' : 'var(--warning)';
          const bgSoft = isHigh ? 'rgba(239, 68, 68, 0.03)' : 'rgba(234, 179, 8, 0.03)';
          
          return (
            <div 
              key={index} 
              className={`animate-scale-in delay-${Math.min(5, index + 1)}`}
              style={{
                backgroundColor: bgSoft,
                border: '1px solid var(--hairline)',
                borderLeft: `4px solid ${indicatorColor}`,
                padding: '20px',
                borderRadius: '12px'
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '12px', marginBottom: '12px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <AlertCircle size={16} style={{ color: indicatorColor }} />
                  <span style={{ 
                    fontFamily: 'var(--font-mono)', 
                    fontSize: '12px', 
                    fontWeight: 500, 
                    color: indicatorColor,
                    textTransform: 'uppercase',
                    letterSpacing: '0.05em'
                  }}>
                    {risk.category} : {risk.target}
                  </span>
                </div>
                
                <span style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '11px',
                  padding: '3px 10px',
                  border: `1px solid ${indicatorColor}`,
                  color: indicatorColor,
                  textTransform: 'uppercase',
                  letterSpacing: '0.05em',
                  borderRadius: '9999px' // Pill badge
                }}>
                  {isHigh ? 'Nguy cấp' : 'Trung bình'}
                </span>
              </div>

              {/* Serif Font for high-end reading feel */}
              <div style={{ 
                fontFamily: 'var(--font-body)', 
                fontSize: '15px', 
                color: 'var(--body)', 
                lineHeight: '1.7',
                display: 'flex',
                flexDirection: 'column',
                gap: '12px'
              }}>
                <div>
                  <strong>Mô tả hiện tượng:</strong> {risk.detail}
                </div>
                
                {risk.explanation && (
                  <div style={{ opacity: 0.9 }}>
                    <strong>Nguyên nhân nghiệp vụ giả định:</strong> {risk.explanation}
                  </div>
                )}
                
                {risk.recommendation && (
                  <div style={{ 
                    backgroundColor: 'var(--canvas)', 
                    border: '1px dashed var(--hairline)', 
                    borderRadius: '8px',
                    padding: '12px 16px', 
                    marginTop: '8px',
                    color: 'var(--link)'
                  }}>
                    <strong>💡 Khuyến nghị hành động từ BA:</strong> {risk.recommendation}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
export default RiskWarnings;
