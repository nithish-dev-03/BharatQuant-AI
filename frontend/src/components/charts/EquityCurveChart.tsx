import React, { useEffect, useRef } from "react";
import { ColorType, Time, createChart } from "lightweight-charts";
import { EquityPoint } from "../../types/api";
import { useAppSelector } from "../../store";

interface EquityCurveChartProps {
  points: EquityPoint[];
  height?: number;
}

export const EquityCurveChart: React.FC<EquityCurveChartProps> = ({ points, height = 300 }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const themeMode = useAppSelector((s) => s.ui.theme);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || points.length === 0) return;

    const isDark = themeMode === "dark";
    const chart = createChart(el, {
      width: el.clientWidth,
      height,
      layout: {
        background: { type: ColorType.Solid, color: isDark ? "#111827" : "#ffffff" },
        textColor: isDark ? "#94a3b8" : "#475569",
      },
      grid: {
        vertLines: { color: isDark ? "#1e293b" : "#f1f5f9" },
        horzLines: { color: isDark ? "#1e293b" : "#f1f5f9" },
      },
      timeScale: { borderColor: isDark ? "#232f46" : "#e2e8f0", timeVisible: true },
    });

    const eqSeries = chart.addAreaSeries({
      lineColor: "#10b981",
      topColor: "rgba(16, 185, 129, 0.28)",
      bottomColor: "rgba(16, 185, 129, 0.02)",
      lineWidth: 2,
      title: "Equity (INR)",
    });

    eqSeries.setData(
      points.map((pt) => ({
        time: Math.floor(new Date(pt.time).getTime() / 1000) as Time,
        value: pt.equity,
      }))
    );

    chart.timeScale().fitContent();

    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        chart.applyOptions({ width: entry.contentRect.width });
      }
    });
    observer.observe(el);

    return () => {
      observer.disconnect();
      chart.remove();
    };
  }, [points, height, themeMode]);

  return <div ref={containerRef} className="w-full" />;
};
