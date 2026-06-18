import React from 'react';
import type { AnalysisResultData } from '../services/api';

interface MetricGridProps {
  data: AnalysisResultData;
}

export const MetricGrid: React.FC<MetricGridProps> = ({ data }) => {
  const filename = data.file_name || 'excel_data.xlsx';
  const sizeKb = data.file_size_kb || 0;
  const sheetsCount = data.total_sheets || 0;
  
  // Safely compute average quality score
  let avgQuality = 100;
  const sheets = data.sheets;
  if (sheets) {
    const list = Array.isArray(sheets) 
      ? sheets 
      : Object.values(sheets);
    if (list.length > 0) {
      avgQuality = Math.round(list.reduce((acc, s) => acc + (s.quality_score || 100), 0) / list.length);
    }
  }

  const items = [
    { label: '📁 Tên File', value: filename, isText: true },
    { label: '💾 Dung lượng', value: `${sizeKb} KB` },
    { label: '🗂️ Số lượng Sheets', value: sheetsCount },
    { label: '⭐ Điểm Chất Lượng TB', value: `${avgQuality} / 100`, isScore: true, scoreVal: avgQuality }
  ];

  return (
    <div className="metric-grid">
      {items.map((item, idx) => (
        <div key={idx} className={`metric-item animate-fade-in-up delay-${Math.min(5, idx + 1)}`}>
          <div className="label">{item.label}</div>
          <div 
            className="value" 
            style={{ 
              fontSize: item.isText ? '16px' : '24px',
              fontWeight: 500,
              textOverflow: 'ellipsis',
              overflow: 'hidden',
              whiteSpace: 'nowrap',
              color: item.isScore 
                ? (item.scoreVal >= 90 ? 'var(--success)' : item.scoreVal >= 70 ? 'var(--warning)' : 'var(--danger)')
                : 'var(--ink)'
            }}
            title={String(item.value)}
          >
            {item.value}
          </div>
        </div>
      ))}
    </div>
  );
};
export default MetricGrid;
