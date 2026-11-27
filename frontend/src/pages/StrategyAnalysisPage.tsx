import React, { useMemo, useState } from "react";
import { Button, Card, Select, Space, Table, Tag, Typography, message } from "antd";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "../lib/api";
import { StrategyDefinition, StrategySignal } from "../types/api";
import { SignalBadge } from "../components/common/SignalBadge";

const StrategyAnalysisPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [signalFilter, setSignalFilter] = useState<string>("ALL");
  const [timeframe, setTimeframe] = useState<"1d" | "15m">("1d");

  const { data: strategies } = useQuery({
    queryKey: ["strategies"],
    queryFn: () => apiClient.get<StrategyDefinition[]>("/strategies"),
  });

  const { data: signals, isLoading } = useQuery({
    queryKey: ["signals-list", timeframe],
    queryFn: () => apiClient.get<StrategySignal[]>(`/signals?timeframe=${timeframe}&limit=60`),
  });

  const evaluateAllMutation = useMutation({
    mutationFn: () => apiClient.post("/signals/evaluate", { timeframe }),
    onSuccess: () => {
      message.success("Strategies evaluated across monitored instruments");
      queryClient.invalidateQueries({ queryKey: ["signals-list"] });
      queryClient.invalidateQueries({ queryKey: ["signals-latest"] });
    },
    onError: (err: Error) => message.error(err.message),
  });

  const filtered = useMemo(() => {
    if (!signals) return [];
    if (signalFilter === "ALL") return signals;
    return signals.filter((s) => s.signal === signalFilter);
  }, [signals, signalFilter]);

  return (
    <div className="space-y-4">
      <Card
        title="Configured Rule-Based Strategies"
        className="border-border bg-surface"
        size="small"
        extra={
          <Space>
            <Select
              value={timeframe}
              onChange={setTimeframe}
              style={{ width: 130 }}
              options={[
                { value: "1d", label: "Daily (1d)" },
                { value: "15m", label: "15m Intraday" },
              ]}
            />
            <Button
              type="primary"
              size="small"
              loading={evaluateAllMutation.isPending}
              onClick={() => evaluateAllMutation.mutate()}
            >
              Evaluate All Active
            </Button>
          </Space>
        }
      >
        <div className="grid gap-3 md:grid-cols-3">
          {(strategies ?? []).map((s) => (
            <div key={s.id} className="rounded border border-border bg-elevated p-3">
              <div className="flex items-center justify-between">
                <Typography.Text strong>{s.name}</Typography.Text>
                <Tag color="blue">v{s.version}</Tag>
              </div>
              <p className="mt-1 text-xs text-textSecondary">{s.description}</p>
            </div>
          ))}
        </div>
      </Card>

      <Card
        title="Evaluated Strategy Signals"
        className="border-border bg-surface"
        size="small"
        extra={
          <Select
            value={signalFilter}
            onChange={setSignalFilter}
            style={{ width: 190 }}
            options={[
              { value: "ALL", label: "All Setups" },
              { value: "BULLISH_SETUP", label: "Bullish Setups" },
              { value: "BEARISH_SETUP", label: "Bearish Setups" },
              { value: "NEUTRAL", label: "Neutral" },
            ]}
          />
        }
      >
        <Table
          loading={isLoading}
          size="small"
          rowKey="id"
          dataSource={filtered}
          pagination={{ pageSize: 12 }}
          columns={[
            { title: "Symbol", dataIndex: "symbol", render: (s: string) => <strong>{s}</strong> },
            { title: "Strategy", dataIndex: "strategy_name" },
            {
              title: "Signal",
              dataIndex: "signal",
              render: (s: string) => <SignalBadge signal={s} />,
            },
            { title: "Trend", dataIndex: "trend", render: (t: string) => <Tag>{t}</Tag> },
            { title: "Forecast", dataIndex: "forecast_direction", render: (f: string | null) => f ?? "—" },
            { title: "Risk", dataIndex: "risk_level", render: (r: string) => <Tag>{r}</Tag> },
            {
              title: "Reasons",
              dataIndex: "reasons",
              render: (reasons: string[]) => (
                <ul className="m-0 list-disc pl-4 text-xs text-textSecondary">
                  {reasons.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              ),
            },
            {
              title: "Data Cutoff (IST)",
              dataIndex: "data_cutoff",
              render: (dt: string) =>
                new Date(dt).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" }),
            },
          ]}
        />
      </Card>
    </div>
  );
};

export default StrategyAnalysisPage;
