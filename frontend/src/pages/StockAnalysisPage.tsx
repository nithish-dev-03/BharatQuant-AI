import React, { Suspense, lazy, useEffect, useState } from "react";
import {
  Button,
  Card,
  Col,
  Descriptions,
  Row,
  Segmented,
  Select,
  Skeleton,
  Space,
  Statistic,
  Tag,
  Typography,
  message,
} from "antd";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { apiClient } from "../lib/api";
import {
  CandleSeriesOut,
  ForecastBundle,
  Instrument,
  StrategySignal,
} from "../types/api";
import { useAppDispatch, useAppSelector } from "../store";
import { setSelectedSymbol, setSelectedTimeframe, Timeframe } from "../store/uiSlice";
import { SignalBadge } from "../components/common/SignalBadge";

const CandlestickChart = lazy(() =>
  import("../components/charts/CandlestickChart").then((m) => ({ default: m.CandlestickChart }))
);

const StockAnalysisPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const dispatch = useAppDispatch();
  const { selectedSymbol, selectedTimeframe } = useAppSelector((s) => s.ui);
  const [showEma, setShowEma] = useState(true);

  const symbolParam = searchParams.get("symbol");
  const activeSymbol = symbolParam || selectedSymbol || "NIFTY 50";

  useEffect(() => {
    if (symbolParam && symbolParam !== selectedSymbol) {
      dispatch(setSelectedSymbol(symbolParam));
    }
  }, [symbolParam, selectedSymbol, dispatch]);

  const { data: instruments } = useQuery({
    queryKey: ["instruments-all"],
    queryFn: () => apiClient.get<{ items: Instrument[] }>("/instruments?limit=100"),
  });

  const { data: candleSeries, isLoading: candlesLoading } = useQuery({
    queryKey: ["candles", activeSymbol, selectedTimeframe],
    queryFn: () =>
      apiClient.get<CandleSeriesOut>(
        `/market/${encodeURIComponent(activeSymbol)}/candles?timeframe=${selectedTimeframe}&limit=160`
      ),
  });

  const { data: forecast } = useQuery({
    queryKey: ["forecast", activeSymbol, selectedTimeframe],
    queryFn: () =>
      apiClient.get<ForecastBundle | null>(
        `/forecasts/${encodeURIComponent(activeSymbol)}?timeframe=${selectedTimeframe}`
      ),
  });

  const { data: signals } = useQuery({
    queryKey: ["signals", activeSymbol, selectedTimeframe],
    queryFn: () =>
      apiClient.get<StrategySignal[]>(
        `/signals?symbol=${encodeURIComponent(activeSymbol)}&timeframe=${selectedTimeframe}&limit=10`
      ),
  });

  const evaluateMutation = useMutation({
    mutationFn: () =>
      apiClient.post("/signals/evaluate", {
        symbol: activeSymbol,
        timeframe: selectedTimeframe,
      }),
    onSuccess: () => {
      message.success("Indicators and strategy signals refreshed");
      queryClient.invalidateQueries({ queryKey: ["candles", activeSymbol, selectedTimeframe] });
      queryClient.invalidateQueries({ queryKey: ["signals", activeSymbol, selectedTimeframe] });
    },
    onError: (err: Error) => message.error(err.message),
  });

  const candles = candleSeries?.items ?? [];
  const latest = candles[candles.length - 1];
  const currentInstrument = instruments?.items.find((i) => i.symbol === activeSymbol);

  return (
    <div className="space-y-4">
      <Card className="border-border bg-surface" size="small">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Space wrap>
            <Select
              showSearch
              style={{ width: 260 }}
              value={activeSymbol}
              onChange={(sym) => {
                dispatch(setSelectedSymbol(sym));
                setSearchParams({ symbol: sym });
              }}
              options={(instruments?.items ?? []).map((i) => ({
                value: i.symbol,
                label: `${i.symbol} (${i.exchange})`,
              }))}
            />
            <Segmented
              value={selectedTimeframe}
              onChange={(val) => dispatch(setSelectedTimeframe(val as Timeframe))}
              options={[
                { label: "Daily (1d)", value: "1d" },
                { label: "Intraday (15m)", value: "15m" },
              ]}
            />
            <Button size="small" onClick={() => setShowEma((v) => !v)}>
              {showEma ? "Hide EMA 20/50" : "Show EMA 20/50"}
            </Button>
          </Space>

          <Space>
            <Tag color="gold">Delayed ({candleSeries?.delay_minutes ?? 15}m)</Tag>
            <Button
              type="primary"
              size="small"
              loading={evaluateMutation.isPending}
              onClick={() => evaluateMutation.mutate()}
            >
              Compute Indicators & Signals
            </Button>
          </Space>
        </div>

        {currentInstrument && (
          <Descriptions size="small" className="mt-3" column={{ xs: 1, sm: 3, md: 4 }}>
            <Descriptions.Item label="Company">{currentInstrument.company_name}</Descriptions.Item>
            <Descriptions.Item label="Exchange">{currentInstrument.exchange}</Descriptions.Item>
            <Descriptions.Item label="Type">{currentInstrument.instrument_type}</Descriptions.Item>
            <Descriptions.Item label="Sector">{currentInstrument.sector ?? "—"}</Descriptions.Item>
          </Descriptions>
        )}
      </Card>

      <Card
        title={`${activeSymbol} · ${selectedTimeframe.toUpperCase()} Chart + TimesFM Overlay`}
        className="border-border bg-surface"
        size="small"
      >
        {candlesLoading ? (
          <Skeleton active paragraph={{ rows: 8 }} />
        ) : (
          <Suspense fallback={<Skeleton active paragraph={{ rows: 8 }} />}>
            <CandlestickChart
              candles={candles}
              forecastPoints={forecast?.points ?? []}
              showEma={showEma}
              height={430}
            />
          </Suspense>
        )}
      </Card>

      {latest && (
        <Row gutter={[12, 12]}>
          <Col xs={12} sm={8} md={4}>
            <Card size="small" className="border-border bg-surface">
              <Statistic title="Close" value={latest.close} precision={2} />
            </Card>
          </Col>
          <Col xs={12} sm={8} md={4}>
            <Card size="small" className="border-border bg-surface">
              <Statistic title="EMA 20" value={latest.ema_20 ?? 0} precision={2} />
            </Card>
          </Col>
          <Col xs={12} sm={8} md={4}>
            <Card size="small" className="border-border bg-surface">
              <Statistic title="EMA 50" value={latest.ema_50 ?? 0} precision={2} />
            </Card>
          </Col>
          <Col xs={12} sm={8} md={4}>
            <Card size="small" className="border-border bg-surface">
              <Statistic title="RSI 14" value={latest.rsi_14 ?? 0} precision={2} />
            </Card>
          </Col>
          <Col xs={12} sm={8} md={4}>
            <Card size="small" className="border-border bg-surface">
              <Statistic title="MACD" value={latest.macd ?? 0} precision={2} />
            </Card>
          </Col>
          <Col xs={12} sm={8} md={4}>
            <Card size="small" className="border-border bg-surface">
              <Statistic title="ATR 14" value={latest.atr_14 ?? 0} precision={2} />
            </Card>
          </Col>
        </Row>
      )}

      <Card title="Evaluated Strategy Setups" className="border-border bg-surface" size="small">
        {(signals ?? []).length === 0 ? (
          <Typography.Text className="text-textSecondary">
            Click &ldquo;Compute Indicators &amp; Signals&rdquo; above to run rule-based evaluations.
          </Typography.Text>
        ) : (
          <div className="space-y-3">
            {(signals ?? []).slice(0, 3).map((sig) => (
              <div key={sig.id} className="rounded border border-border bg-elevated p-3">
                <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                  <Space>
                    <Typography.Text strong>{sig.strategy_name}</Typography.Text>
                    <SignalBadge signal={sig.signal} />
                    <Tag>{sig.risk_level} RISK</Tag>
                  </Space>
                  <Typography.Text className="text-xs text-textSecondary">
                    Cutoff: {new Date(sig.data_cutoff).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })}
                  </Typography.Text>
                </div>
                <ul className="mb-0 list-disc pl-5 text-xs text-textSecondary">
                  {sig.reasons.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
};

export default StockAnalysisPage;
