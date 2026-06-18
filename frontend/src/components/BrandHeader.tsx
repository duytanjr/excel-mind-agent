import React from 'react';

interface BrandHeaderProps {
  subtitle?: string;
}

export const BrandHeader: React.FC<BrandHeaderProps> = ({ 
  subtitle = "Hệ thống phân tích tài chính - kinh doanh, phát hiện dị biệt tự động và Q&A chuyên sâu bằng tiếng Việt" 
}) => {
  return (
    <div style={{
      textAlign: 'center',
      padding: '40px 20px 28px 20px',
      marginBottom: '40px',
      borderBottom: '2px solid var(--hairline)',
      position: 'relative'
    }}>
      <h1 style={{
        margin: '0 0 8px 0',
        fontWeight: 700,
        color: 'var(--link)', /* Saturated Pinterest Red logo style */
        letterSpacing: '-1.5px',
        fontSize: '44px'
      }}>
        ExcelMind Agent
      </h1>
      <div style={{
        fontFamily: 'var(--font-mono)',
        fontSize: '12px',
        fontWeight: 500,
        color: 'var(--muted)',
        letterSpacing: '0.05em',
        textTransform: 'uppercase',
        marginTop: '6px'
      }}>
        ADVANCED ENTERPRISE ANALYTICS ENGINE
      </div>
      <p style={{
        fontSize: '15px',
        color: 'var(--body)',
        maxWidth: '700px',
        margin: '20px auto 0 auto',
        lineHeight: '1.6'
      }}>
        {subtitle}
      </p>
    </div>
  );
};
export default BrandHeader;
