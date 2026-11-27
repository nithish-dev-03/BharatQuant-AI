import React, { useState } from "react";
import {
  Alert,
  Button,
  Card,
  Col,
  Descriptions,
  Row,
  Segmented,
  Select,
  Space,
  Statistic,
  Table,
  Tag,
  message,
} from "antd";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "../lib/api";
import { ForecastBundle, Instrument } from "../types/api";
import { useAppSelector } from "../store";

const ForecastingPage: React.FC = () => {
  const queryClient = useQueryClient();
  const defaultSymbol = useAppSelector((s) => s.ui.selectedSymbol);
  const [symbol, setSymbol] = useState(defaultSymbol || "NIFTY 50");
  const [timeframe, setTimeframe] = useState<"1d" | "15m">("1d");
  const [horizon, setHorizon] = useState<number>(5);

  const { data: instruments } = useQuery({
    queryKey: ["instruments-all"],
    queryFn: () => apiClient.get<{ items: Instrument[] }>("/instruments?limit=100"),
  });

  const { data: forecast, isLoading } = useQuery({
    queryKey: ["forecast", symbol, timeframe],
    queryFn: () =>
      apiClient.get<ForecastBundle | null>(
        `/forecasts/${encodeURIComponent(symbol)}?timeframe=${timeframe}`
      ),
  });

  const runMutation = useMutation({
    mutationFn: () =>
      apiClient.post(`/forecasts/${encodeURIComponent(symbol)}/run`, {
        timeframe,
        horizon,
        run_evaluation: true,
      }),
    onSuccess: () => {
      message.success("TimesFM 2.5 forecast task submitted");
      queryClient.invalidateQueries({ queryKey: ["forecast", symbol, timeframe] });
    },
    onError: (err: Error) => message.error(err.message),
  });

  const horizonOptions =
    timeframe === "1d"
      ? [
          { value: 1, label: "1 Trading Session" },
          { value: 3, label: "3 Trading Sessions" },
          { value: 5, label: "5 Trading Sessions" },
        ]
      : [
          { value: 1, label: "1 Bar (15m)" },
          { value: 2, label: "2 Bars (30m)" },
          { value: 4, label: "4 Bars (60m)" },
        ];

  const baselineRows = forecast?.evaluation?.baselines
    ? Object.entries(forecast.evaluation.baselines).map(([name, m]) => ({
        model: name.replace("_", " ").toUpperCase(),
        mae: m.mae,
        rmse: m.rmse,
        directional_accuracy: m.directional_accuracy,
      }))
    : [];

  return (
    <div className="space-y-4">
      <Alert
        type="warning"
        showIcon
        message="Experimental TimesFM 2.5 Research Output"
        description="TimesFM 2.5 forecasts and q10–q90 quantile bands are experimental statistical estimates. They do not represent guaranteed prices or financial advice."
      />

      <Card className="border-border bg-surface" size="small">
        <Space wrap>
          <Select
            showSearch
            style={{ width: 240 }}
            value={symbol}
            onChange={setSymbol}
            options={(instruments?.items ?? []).map((i) => ({
              value: i.symbol,
              label: `${i.symbol} (${i.exchange})`,
            }))}
          />
          <Segmented
            value={timeframe}
            onChange={(val) => {
              const tf = val as "1d" | "15m";
              setTimeframe(tf);
              setHorizon(tf === "1d" ? 5 : 4);
            }}
            options={[
              { label: "Daily (1d)", value: "1d" },
              { label: "Intraday (15m)", value: "15m" },
            ]}
          />
          <Select
            style={{ width: 180 }}
            value={horizon}
            onChange={setHorizon}
            options={horizonOptions}
          />
          <Button
            type="primary"
            loading={runMutation.isPending}
            onClick={() => runMutation.mutate()}
          >
            Run TimesFM 2.5 Forecast
          </Button>
        </Space>
      </Card>

      {forecast && (
        <>
          <Card title="Model Execution Metadata" className="border-border bg-surface" size="small">
            <Descriptions size="small" column={{ xs: 1, sm: 2, md: 3 }}>
              <Descriptions.Item label="Model">
                {forecast.model_name} (v{forecast.model_version})
              </Descriptions.Item>
              <Descriptions.Item label="Checkpoint">{forecast.checkpoint}</Descriptions.Item>
              <Descriptions.Item label="Device">
                <Tag color="blue">{forecast.device}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label="Input Cutoff">
                {new Date(forecast.input_cutoff).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })} IST
              </Descriptions.Item>
              <Descriptions.Item label="Generated At">
                {new Date(forecast.generated_at).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })} IST
              </Descriptions.Item>
              <Descriptions.Item label="Horizon">{forecast.horizon} steps</Descriptions.Item>
            </Descriptions>
          </Card>

          <Card title="Predicted Trajectory & Quantile Intervals" className="border-border bg-surface" size="small">
            <Table
              loading={isLoading}
              size="small"
              rowKey="step_index"
              pagination={false}
              dataSource={forecast.points}
              columns={[
                { title: "Step", dataIndex: "step_index" },
                {
                  title: "Target Session (IST)",
                  dataIndex: "forecast_for",
                  render: (dt: string) =>
                    new Date(dt).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" }),
                },
                {
                  title: "Predicted Median",
                  dataIndex: "predicted_value",
                  render: (v: number) => <span className="font-mono font-semibold">{v.toFixed(2)}</span>,
                },
                {
                  title: "Q10 (Lower 80% PI)",
                  dataIndex: "lower_quantile",
                  render: (v: number | null) => (v != null ? v.toFixed(2) : "—"),
                },
                {
                  title: "Q90 (Upper 80% PI)",
                  dataIndex: "upper_quantile",
                  render: (v: number | null) => (v != null ? v.toFixed(2) : "—"),
                },
              ]}
            />
          </Card>

          {forecast.evaluation && (
            <Row gutter={[16, 16]}>
              <Col xs={24} lg={10}>
                <Card title="Walk-Forward Accuracy Metrics" className="border-border bg-surface" size="small">
                  <Row gutter={[12, 12]}>
                    <Col span={12}>
                      <Statistic title="MAE" value={forecast.evaluation.mae ?? 0} precision={3} />
                    </Col>
                    <Col span={12}>
                      <Statistic title="RMSE" value={forecast.evaluation.rmse ?? 0} precision={3} />
                    </Col>
                    <Col span={12}>
                      <Statistic
                        title="Dir. Accuracy"
                        value={forecast.evaluation.directional_accuracy ?? 0}
                        suffix="%"
                        precision={1}
                      />
                    </Col>
                    <Col span={12}>
                      <Statistic
                        title="80% PI Coverage"
                        value={forecast.evaluation.quantile_coverage_80 ?? 0}
                        suffix="%"
                        precision={1}
                      />
                    </Col>
                  </Row>
                </Card>
              </Col>
              <Col xs={24} lg={14}>
                <Card title="Statistical Baselines Comparison" className="border-border bg-surface" size="small">
                  <Table
                    size="small"
                    pagination={false}
                    rowKey="model"
                    dataSource={baselineRows}
                    columns={[
                      { title: "Baseline", dataIndex: "model" },
                      { title: "MAE", dataIndex: "mae" },
                      { title: "RMSE", dataIndex: "rmse" },
                      {
                        title: "Dir. Accuracy %",
                        dataIndex: "directional_accuracy",
                        render: (v: number) => `${v}%`,
                      },
                    ]}
                  />
                </Card>
              </Col>
            </Row>
          )}
        </>
      )}
    </div>
  );
};

export default ForecastingPage;
