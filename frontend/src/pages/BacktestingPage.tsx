import React, { Suspense, lazy, useState } from "react";
import {
  Alert,
  Button,
  Card,
  Col,
  Form,
  InputNumber,
  Row,
  Select,
  Skeleton,
  Statistic,
  Table,
  Tag,
  message,
} from "antd";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { apiClient } from "../lib/api";
import { BacktestRun, Instrument, StrategyDefinition } from "../types/api";

const EquityCurveChart = lazy(() =>
  import("../components/charts/EquityCurveChart").then((m) => ({ default: m.EquityCurveChart }))
);

const backtestSchema = z.object({
  symbol: z.string().min(1),
  strategy_code: z.string().min(1),
  timeframe: z.enum(["1d", "15m"]),
  initial_capital: z.number().min(10000).max(100000000),
  transaction_cost_bps: z.number().min(0).max(200),
  slippage_bps: z.number().min(0).max(200),
});

type BacktestFormValues = z.infer<typeof backtestSchema>;

const BacktestingPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [selectedRunId, setSelectedRunId] = useState<number | null>(null);

  const { control, handleSubmit } = useForm<BacktestFormValues>({
    resolver: zodResolver(backtestSchema),
    defaultValues: {
      symbol: "RELIANCE",
      strategy_code: "trend_following",
      timeframe: "1d",
      initial_capital: 100000,
      transaction_cost_bps: 10,
      slippage_bps: 5,
    },
  });

  const { data: instruments } = useQuery({
    queryKey: ["instruments-all"],
    queryFn: () => apiClient.get<{ items: Instrument[] }>("/instruments?limit=100"),
  });

  const { data: strategies } = useQuery({
    queryKey: ["strategies"],
    queryFn: () => apiClient.get<StrategyDefinition[]>("/strategies"),
  });

  const { data: runs } = useQuery({
    queryKey: ["backtest-runs"],
    queryFn: () => apiClient.get<BacktestRun[]>("/backtesting/runs"),
  });

  const runMutation = useMutation({
    mutationFn: (values: BacktestFormValues) =>
      apiClient.post<BacktestRun>("/backtesting/run", values),
    onSuccess: (created) => {
      message.success(`Backtest #${created.id} (${created.status})`);
      setSelectedRunId(created.id);
      queryClient.invalidateQueries({ queryKey: ["backtest-runs"] });
    },
    onError: (err: Error) => message.error(err.message),
  });

  const activeRun =
    runs?.find((r) => r.id === selectedRunId) ?? (runs && runs.length > 0 ? runs[0] : null);

  return (
    <div className="space-y-4">
      <Alert
        type="info"
        showIcon
        message="Delayed-Data Walk-Forward Simulation"
        description="Simulations execute on next-bar open with configured transaction cost and slippage bps. Backtest results are historical research only and do not imply future profitability."
      />

      <Card title="Configure Strategy Backtest" className="border-border bg-surface" size="small">
        <form onSubmit={handleSubmit((vals) => runMutation.mutate(vals))}>
          <Row gutter={[12, 12]} align="bottom">
            <Col xs={24} sm={12} md={5}>
              <Form.Item label="Instrument" className="mb-0">
                <Controller
                  name="symbol"
                  control={control}
                  render={({ field }) => (
                    <Select
                      {...field}
                      showSearch
                      className="w-full"
                      options={(instruments?.items ?? []).map((i) => ({
                        value: i.symbol,
                        label: i.symbol,
                      }))}
                    />
                  )}
                />
              </Form.Item>
            </Col>
            <Col xs={24} sm={12} md={5}>
              <Form.Item label="Strategy" className="mb-0">
                <Controller
                  name="strategy_code"
                  control={control}
                  render={({ field }) => (
                    <Select
                      {...field}
                      className="w-full"
                      options={(strategies ?? []).map((s) => ({
                        value: s.code,
                        label: s.name,
                      }))}
                    />
                  )}
                />
              </Form.Item>
            </Col>
            <Col xs={12} sm={8} md={3}>
              <Form.Item label="Timeframe" className="mb-0">
                <Controller
                  name="timeframe"
                  control={control}
                  render={({ field }) => (
                    <Select
                      {...field}
                      className="w-full"
                      options={[
                        { value: "1d", label: "Daily (1d)" },
                        { value: "15m", label: "15m" },
                      ]}
                    />
                  )}
                />
              </Form.Item>
            </Col>
            <Col xs={12} sm={8} md={4}>
              <Form.Item label="Capital (INR)" className="mb-0">
                <Controller
                  name="initial_capital"
                  control={control}
                  render={({ field }) => (
                    <InputNumber
                      {...field}
                      className="w-full"
                      min={10000}
                      step={25000}
                      onChange={(v) => field.onChange(Number(v ?? 100000))}
                    />
                  )}
                />
              </Form.Item>
            </Col>
            <Col xs={12} sm={8} md={2}>
              <Form.Item label="Cost (bps)" className="mb-0">
                <Controller
                  name="transaction_cost_bps"
                  control={control}
                  render={({ field }) => (
                    <InputNumber
                      {...field}
                      className="w-full"
                      min={0}
                      max={200}
                      onChange={(v) => field.onChange(Number(v ?? 10))}
                    />
                  )}
                />
              </Form.Item>
            </Col>
            <Col xs={12} sm={8} md={2}>
              <Form.Item label="Slip (bps)" className="mb-0">
                <Controller
                  name="slippage_bps"
                  control={control}
                  render={({ field }) => (
                    <InputNumber
                      {...field}
                      className="w-full"
                      min={0}
                      max={200}
                      onChange={(v) => field.onChange(Number(v ?? 5))}
                    />
                  )}
                />
              </Form.Item>
            </Col>
            <Col xs={24} md={3}>
              <Button
                type="primary"
                htmlType="submit"
                block
                loading={runMutation.isPending}
              >
                Run Backtest
              </Button>
            </Col>
          </Row>
        </form>
      </Card>

      {activeRun?.metrics && (
        <>
          <Row gutter={[12, 12]}>
            <Col xs={12} sm={8} md={4}>
              <Card size="small" className="border-border bg-surface">
                <Statistic
                  title="Net Return"
                  value={activeRun.metrics.total_return_pct}
                  suffix="%"
                  precision={2}
                />
              </Card>
            </Col>
            <Col xs={12} sm={8} md={4}>
              <Card size="small" className="border-border bg-surface">
                <Statistic
                  title="Win Rate"
                  value={activeRun.metrics.win_rate_pct}
                  suffix="%"
                  precision={1}
                />
              </Card>
            </Col>
            <Col xs={12} sm={8} md={4}>
              <Card size="small" className="border-border bg-surface">
                <Statistic
                  title="Profit Factor"
                  value={activeRun.metrics.profit_factor ?? 0}
                  precision={2}
                />
              </Card>
            </Col>
            <Col xs={12} sm={8} md={4}>
              <Card size="small" className="border-border bg-surface">
                <Statistic
                  title="Max Drawdown"
                  value={activeRun.metrics.max_drawdown_pct}
                  suffix="%"
                  precision={2}
                />
              </Card>
            </Col>
            <Col xs={12} sm={8} md={4}>
              <Card size="small" className="border-border bg-surface">
                <Statistic
                  title="Sharpe Ratio"
                  value={activeRun.metrics.sharpe_ratio ?? 0}
                  precision={2}
                />
              </Card>
            </Col>
            <Col xs={12} sm={8} md={4}>
              <Card size="small" className="border-border bg-surface">
                <Statistic title="Trades" value={activeRun.metrics.num_trades} />
              </Card>
            </Col>
          </Row>

          {activeRun.equity_curve && activeRun.equity_curve.length > 0 && (
            <Card
              title={`Equity Curve — ${activeRun.symbol} (${activeRun.strategy_name})`}
              className="border-border bg-surface"
              size="small"
            >
              <Suspense fallback={<Skeleton active />}>
                <EquityCurveChart points={activeRun.equity_curve} height={280} />
              </Suspense>
            </Card>
          )}

          <Card title="Simulated Historical Trades" className="border-border bg-surface" size="small">
            <Table
              size="small"
              rowKey={(r) => `${r.entry_time}-${r.exit_time}`}
              pagination={{ pageSize: 8 }}
              dataSource={activeRun.trades ?? []}
              columns={[
                { title: "Entry", dataIndex: "entry_time", render: (v: string) => v.slice(0, 10) },
                { title: "Exit", dataIndex: "exit_time", render: (v: string) => v.slice(0, 10) },
                { title: "Qty", dataIndex: "quantity" },
                { title: "Entry Px", dataIndex: "entry_price" },
                { title: "Exit Px", dataIndex: "exit_price" },
                { title: "Costs", dataIndex: "costs" },
                {
                  title: "Net PnL",
                  dataIndex: "net_pnl",
                  render: (v: number) => (
                    <span className={v >= 0 ? "text-bull" : "text-bear"}>{v.toFixed(2)}</span>
                  ),
                },
                {
                  title: "Return %",
                  dataIndex: "return_pct",
                  render: (v: number) => `${v.toFixed(2)}%`,
                },
              ]}
            />
          </Card>
        </>
      )}

      <Card title="Recent Backtest Runs Comparison" className="border-border bg-surface" size="small">
        <Table
          size="small"
          rowKey="id"
          pagination={{ pageSize: 8 }}
          dataSource={runs ?? []}
          onRow={(rec) => ({
            onClick: () => setSelectedRunId(rec.id),
            className: "cursor-pointer",
          })}
          columns={[
            { title: "Run #", dataIndex: "id" },
            { title: "Symbol", dataIndex: "symbol" },
            { title: "Strategy", dataIndex: "strategy_name" },
            { title: "TF", dataIndex: "timeframe" },
            { title: "Status", dataIndex: "status", render: (s: string) => <Tag>{s}</Tag> },
            {
              title: "Return %",
              render: (_v, r) => (r.metrics ? `${r.metrics.total_return_pct}%` : "—"),
            },
            {
              title: "Win Rate",
              render: (_v, r) => (r.metrics ? `${r.metrics.win_rate_pct}%` : "—"),
            },
            {
              title: "Max DD",
              render: (_v, r) => (r.metrics ? `${r.metrics.max_drawdown_pct}%` : "—"),
            },
          ]}
        />
      </Card>
    </div>
  );
};

export default BacktestingPage;
