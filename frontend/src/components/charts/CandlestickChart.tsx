import React, { useEffect, useRef } from "react";
import {
  ColorType,
  IChartApi,
  LineStyle,
  Time,
  createChart,
} from "lightweight-charts";
import { CandlePoint, ForecastPoint } from "../../types/api";
import { useAppSelector } from "../../store";

interface CandlestickChartProps {
  candles: CandlePoint[];
  forecastPoints?: ForecastPoint[];
  showEma?: boolean;
  height?: number;
}

function toChartTime(isoStr: string): Time {
  return Math.floor(new Date(isoStr).getTime() / 1000) as Time;
}

export const CandlestickChart: React.FC<CandlestickChartProps> = ({
  candles,
  forecastPoints = [],
  showEma = true,
  height = 420,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const themeMode = useAppSelector((s) => s.ui.theme);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || candles.length === 0) return;

    const isDark = themeMode === "dark";
    const chart: IChartApi = createChart(el, {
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
      crosshair: { mode: 1 },
      timeScale: {
        borderColor: isDark ? "#232f46" : "#e2e8f0",
        timeVisible: true,
        secondsVisible: false,
      },
      rightPriceScale: {
        borderColor: isDark ? "#232f46" : "#e2e8f0",
      },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#10b981",
      downColor: "#ef4444",
      borderVisible: false,
      wickUpColor: "#10b981",
      wickDownColor: "#ef4444",
    });

    candleSeries.setData(
      candles.map((c) => ({
        time: toChartTime(c.candle_time),
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      }))
    );

    const volumeSeries = chart.addHistogramSeries({
      priceFormat: { type: "volume" },
      priceScaleId: "",
    });
    volumeSeries.priceScale().applyOptions({
      scaleMargins: { top: 0.82, bottom: 0 },
    });
    volumeSeries.setData(
      candles.map((c) => ({
        time: toChartTime(c.candle_time),
        value: c.volume,
        color: c.close >= c.open ? "rgba(16, 185, 129, 0.25)" : "rgba(239, 68, 68, 0.25)",
      }))
    );

    if (showEma) {
      const ema20Data = candles
        .filter((c) => c.ema_20 != null)
        .map((c) => ({ time: toChartTime(c.candle_time), value: c.ema_20 as number }));
      if (ema20Data.length > 0) {
        const ema20Series = chart.addLineSeries({
          color: "#38bdf8",
          lineWidth: 1,
          title: "EMA 20",
        });
        ema20Series.setData(ema20Data);
      }

      const ema50Data = candles
        .filter((c) => c.ema_50 != null)
        .map((c) => ({ time: toChartTime(c.candle_time), value: c.ema_50 as number }));
      if (ema50Data.length > 0) {
        const ema50Series = chart.addLineSeries({
          color: "#f59e0b",
          lineWidth: 1,
          title: "EMA 50",
        });
        ema50Series.setData(ema50Data);
      }
    }

    if (forecastPoints.length > 0) {
      const lastCandle = candles[candles.length - 1];
      const anchor = { time: toChartTime(lastCandle.candle_time), value: lastCandle.close };

      const predSeries = chart.addLineSeries({
        color: "#818cf8",
        lineWidth: 2,
        lineStyle: LineStyle.Dashed,
        title: "TimesFM Est.",
      });
      predSeries.setData([
        anchor,
        ...forecastPoints.map((p) => ({
          time: toChartTime(p.forecast_for),
          value: p.predicted_value,
        })),
      ]);

      const upperPts = forecastPoints.filter((p) => p.upper_quantile != null);
      if (upperPts.length > 0) {
        const upperSeries = chart.addLineSeries({
          color: "rgba(129, 140, 248, 0.45)",
          lineWidth: 1,
          lineStyle: LineStyle.Dotted,
          title: "Q90",
        });
        upperSeries.setData([
          anchor,
          ...upperPts.map((p) => ({
            time: toChartTime(p.forecast_for),
            value: p.upper_quantile as number,
          })),
        ]);
      }

      const lowerPts = forecastPoints.filter((p) => p.lower_quantile != null);
      if (lowerPts.length > 0) {
        const lowerSeries = chart.addLineSeries({
          color: "rgba(129, 140, 248, 0.45)",
          lineWidth: 1,
          lineStyle: LineStyle.Dotted,
          title: "Q10",
        });
        lowerSeries.setData([
          anchor,
          ...lowerPts.map((p) => ({
            time: toChartTime(p.forecast_for),
            value: p.lower_quantile as number,
          })),
        ]);
      }
    }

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
  }, [candles, forecastPoints, showEma, height, themeMode]);

  return <div ref={containerRef} className="w-full" />;
};
