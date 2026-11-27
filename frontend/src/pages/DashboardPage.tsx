import React, { useMemo } from "react";
import { Card, Col, Row, Skeleton, Statistic, Table, Tag, Typography } from "antd";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { apiClient } from "../lib/api";
import {
  AlertItem,
  LatestQuote,
  MarketStatus,
  ReadinessResponse,
  StrategySignal,
  WatchlistResponse,
} from "../types/api";
import { SignalBadge } from "../components/common/SignalBadge";
import { useAppDispatch } from "../store";
import { setSelectedSymbol } from "../store/uiSlice";

const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const dispatch = useAppDispatch();

  const { data: nifty, isLoading: niftyLoading } = useQuery({
    queryKey: ["latest", "NIFTY 50"],
    queryFn: () => apiClient.get<LatestQuote>("/market/NIFTY%2050/latest?timeframe=1d"),
  });

  const { data: sensex, isLoading: sensexLoading } = useQuery({
    queryKey: ["latest", "SENSEX"],
    queryFn: () => apiClient.get<LatestQuote>("/market/SENSEX/latest?timeframe=1d"),
  });

  const { data: watchlists, isLoading: wlLoading } = useQuery({
    queryKey: ["watchlists"],
    queryFn: () => apiClient.get<WatchlistResponse[]>("/watchlists"),
  });

  const { data: signals } = useQuery({
    queryKey: ["signals-latest"],
    queryFn: () => apiClient.get<StrategySignal[]>("/signals?limit=8"),
  });

  const { data: alerts } = useQuery({
    queryKey: ["alerts-recent"],
    queryFn: () => apiClient.get<AlertItem[]>("/alerts?limit=5"),
  });

  const { data: readiness } = useQuery({
    queryKey: ["readiness"],
    queryFn: () => apiClient.get<ReadinessResponse>("/health/ready"),
  });

  const { data: marketStatus } = useQuery({
    queryKey: ["market-status"],
    queryFn: () => apiClient.get<MarketStatus>("/market/status"),
  });

  const watchlistItems = useMemo(() => watchlists?.[0]?.items ?? [], [watchlists]);
  const equities = useMemo(
    () => watchlistItems.filter((i) => i.instrument_type === "EQ" && i.change_pct !== null),
    [watchlistItems]
  );

  const gainers = useMemo(
    () => [...equities].sort((a, b) => (b.change_pct ?? 0) - (a.change_pct ?? 0)).slice(0, 4),
    [equities]
  );
  const losers = useMemo(
    () => [...equities].sort((a, b) => (a.change_pct ?? 0) - (b.change_pct ?? 0)).slice(0, 4),
    [equities]
  );

  const advancing = equities.filter((e) => (e.change_pct ?? 0) > 0).length;
  const declining = equities.filter((e) => (e.change_pct ?? 0) < 0).length;

  const openAnalysis = (symbol: string) => {
    dispatch(setSelectedSymbol(symbol));
    navigate(`/analysis?symbol=${encodeURIComponent(symbol)}`);
  };

  return (
    <div className="space-y-4">
      <Row gutter={[16, 16]}>
        <Col xs={24} md={8}>
          <Card
            className="cursor-pointer border-border bg-surface"
            onClick={() => openAnalysis("NIFTY 50")}
          >
            {niftyLoading ? (
              <Skeleton active paragraph={{ rows: 1 }} />
            ) : (
              <Statistic
                title={
                  <span className="text-textSecondary">
                    NIFTY 50 · NSE{" "}
                    {nifty?.is_mock_data && <Tag color="purple">Mock Dev Data</Tag>}
                  </span>
                }
                value={nifty?.close ?? 0}
                precision={2}
                valueStyle={{
                  color: (nifty?.change_pct ?? 0) >= 0 ? "var(--accent-bull)" : "var(--accent-bear)",
                }}
                suffix={
                  <span className="ml-2 text-sm tabular-nums">
                    ({(nifty?.change_pct ?? 0) >= 0 ? "+" : ""}
                    {nifty?.change_pct?.toFixed(2) ?? "0.00"}%)
                  </span>
                }
              />
            )}
          </Card>
        </Col>

        <Col xs={24} md={8}>
          <Card
            className="cursor-pointer border-border bg-surface"
            onClick={() => openAnalysis("SENSEX")}
          >
            {sensexLoading ? (
              <Skeleton active paragraph={{ rows: 1 }} />
            ) : (
              <Statistic
                title={
                  <span className="text-textSecondary">
                    SENSEX · BSE{" "}
                    {sensex?.is_mock_data && <Tag color="purple">Mock Dev Data</Tag>}
                  </span>
                }
                value={sensex?.close ?? 0}
                precision={2}
                valueStyle={{
                  color:
                    (sensex?.change_pct ?? 0) >= 0 ? "var(--accent-bull)" : "var(--accent-bear)",
                }}
                suffix={
                  <span className="ml-2 text-sm tabular-nums">
                    ({(sensex?.change_pct ?? 0) >= 0 ? "+" : ""}
                    {sensex?.change_pct?.toFixed(2) ?? "0.00"}%)
                  </span>
                }
              />
            )}
          </Card>
        </Col>

        <Col xs={24} md={8}>
          <Card className="border-border bg-surface">
            <Typography.Text className="block text-xs text-textSecondary">
              Watchlist Breadth & Provider Health
            </Typography.Text>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <Tag color="green">Advancing: {advancing}</Tag>
              <Tag color="red">Declining: {declining}</Tag>
              <Tag color={readiness?.status === "ready" ? "blue" : "orange"}>
                API: {readiness?.status ?? "checking"}
              </Tag>
              <Tag color={marketStatus?.provider_healthy ? "cyan" : "red"}>
                Feed: {marketStatus?.provider ?? "mock"} ({marketStatus?.delay_minutes ?? 15}m delay)
              </Tag>
            </div>
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}>
          <Card title="Top Gainers (Watchlist)" className="border-border bg-surface" size="small">
            {wlLoading ? (
              <Skeleton active />
            ) : (
              <Table
                size="small"
                pagination={false}
                rowKey="item_id"
                dataSource={gainers}
                onRow={(rec) => ({ onClick: () => openAnalysis(rec.symbol), className: "cursor-pointer" })}
                columns={[
                  { title: "Symbol", dataIndex: "symbol", key: "symbol" },
                  {
                    title: "Close",
                    dataIndex: "latest_close",
                    key: "latest_close",
                    render: (v: number | null) => (v != null ? v.toFixed(2) : "—"),
                  },
                  {
                    title: "Change",
                    dataIndex: "change_pct",
                    key: "change_pct",
                    render: (v: number | null) => (
                      <span className="tabular-nums text-bull">
                        {v != null ? `+${v.toFixed(2)}%` : "—"}
                      </span>
                    ),
                  },
                ]}
              />
            )}
          </Card>
        </Col>

        <Col xs={24} lg={12}>
          <Card title="Top Losers (Watchlist)" className="border-border bg-surface" size="small">
            {wlLoading ? (
              <Skeleton active />
            ) : (
              <Table
                size="small"
                pagination={false}
                rowKey="item_id"
                dataSource={losers}
                onRow={(rec) => ({ onClick: () => openAnalysis(rec.symbol), className: "cursor-pointer" })}
                columns={[
                  { title: "Symbol", dataIndex: "symbol", key: "symbol" },
                  {
                    title: "Close",
                    dataIndex: "latest_close",
                    key: "latest_close",
                    render: (v: number | null) => (v != null ? v.toFixed(2) : "—"),
                  },
                  {
                    title: "Change",
                    dataIndex: "change_pct",
                    key: "change_pct",
                    render: (v: number | null) => (
                      <span className="tabular-nums text-bear">
                        {v != null ? `${v.toFixed(2)}%` : "—"}
                      </span>
                    ),
                  },
                ]}
              />
            )}
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={14}>
          <Card title="Latest Strategy Signals" className="border-border bg-surface" size="small">
            <Table
              size="small"
              pagination={false}
              rowKey="id"
              dataSource={signals ?? []}
              locale={{ emptyText: "No signals evaluated yet. Visit Strategy Analysis to run." }}
              columns={[
                {
                  title: "Symbol",
                  dataIndex: "symbol",
                  render: (s: string) => (
                    <a onClick={() => openAnalysis(s)} className="font-mono font-medium">
                      {s}
                    </a>
                  ),
                },
                { title: "Strategy", dataIndex: "strategy_name" },
                { title: "TF", dataIndex: "timeframe" },
                {
                  title: "Signal",
                  dataIndex: "signal",
                  render: (s: string) => <SignalBadge signal={s} />,
                },
                { title: "Risk", dataIndex: "risk_level" },
              ]}
            />
          </Card>
        </Col>

        <Col xs={24} lg={10}>
          <Card title="Recent SMS Alert Status" className="border-border bg-surface" size="small">
            <Table
              size="small"
              pagination={false}
              rowKey="id"
              dataSource={alerts ?? []}
              locale={{ emptyText: "No alerts triggered yet." }}
              columns={[
                { title: "Symbol", dataIndex: "symbol" },
                { title: "Type", dataIndex: "alert_type" },
                {
                  title: "Status",
                  dataIndex: "status",
                  render: (s: string) => <Tag>{s}</Tag>,
                },
              ]}
            />
          </Card>
        </Col>
      </Row>
    </div>
  );
};

export default DashboardPage;
