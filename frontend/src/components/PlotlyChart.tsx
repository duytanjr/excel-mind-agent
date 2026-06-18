import React, { useEffect, useRef } from 'react';

interface PlotlyChartProps {
  spec: any; // The Plotly figure dict returned by API (contains 'data' and 'layout')
}

export const PlotlyChart: React.FC<PlotlyChartProps> = ({ spec }) => {
  const chartRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!chartRef.current || !spec) return;

    try {
      // Safe deep copy to avoid mutating original spec
      const plotSpec = JSON.parse(JSON.stringify(spec));

      // Enforce premium Obsidian dark theme colors
      if (!plotSpec.layout) {
        plotSpec.layout = {};
      }

      plotSpec.layout.paper_bgcolor = 'var(--surface-card)';
      plotSpec.layout.plot_bgcolor = 'var(--surface-card)';
      plotSpec.layout.font = {
        color: 'var(--muted)',
        family: 'JetBrains Mono, monospace',
        size: 11
      };
      
      // Zero out margins for a clean fit
      plotSpec.layout.margin = { t: 40, r: 20, l: 40, b: 40 };

      // Styling axes gridlines and colors to match var(--hairline)
      const gridColor = '#dadad3';
      
      if (plotSpec.layout.xaxis) {
        plotSpec.layout.xaxis.gridcolor = gridColor;
        plotSpec.layout.xaxis.linecolor = gridColor;
        plotSpec.layout.xaxis.zerolinecolor = gridColor;
      }
      
      if (plotSpec.layout.yaxis) {
        plotSpec.layout.yaxis.gridcolor = gridColor;
        plotSpec.layout.yaxis.linecolor = gridColor;
        plotSpec.layout.yaxis.zerolinecolor = gridColor;
      }

      // Check if Plotly is loaded on the window object
      const Plotly = (window as any).Plotly;
      if (Plotly) {
        Plotly.newPlot(
          chartRef.current, 
          plotSpec.data || [], 
          plotSpec.layout, 
          { 
            responsive: true, 
            displayModeBar: false 
          }
        );
      }
    } catch (err) {
      console.error('Failed to render Plotly chart:', err);
    }
  }, [spec]);

  return (
    <div 
      ref={chartRef} 
      style={{ 
        width: '100%', 
        height: '350px',
        backgroundColor: 'var(--surface-card)',
        border: '1px solid var(--hairline)',
        borderRadius: '16px'
      }} 
    />
  );
};
export default PlotlyChart;
