import React, { Suspense, lazy } from "react";
import { Card, Col, Descriptions, Row, Skeleton, Table, Tag } from "antd";
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../lib/api";
import { CandleSeriesOut, MarketStatus, WatchlistResponse } from "../types/api";

const CandlestickChart = lazy(() =>
  import("../components/charts/CandlestickChart").then((m) => ({ default: m.CandlestickChart }))
);

const MarketOverviewPage: React.FC = () => {
  const { data: status } = useQuery({
    queryKey: ["market-status"],
    queryFn: () => apiClient.get<MarketStatus>("/market/status"),
  });

  const { data: niftyCandles, isLoading: niftyLoading } = useQuery({
    queryKey: ["candles", "NIFTY 50", "1d"],
    queryFn: () => apiClient.get<CandleSeriesOut>("/market/NIFTY%2050/candles?timeframe=1d&limit=90"),
  });

  const { data: sensexCandles, isLoading: sensexLoading } = useQuery({
    queryKey: ["candles", "SENSEX", "1d"],
    queryFn: () => apiClient.get<CandleSeriesOut>("/market/SENSEX/candles?timeframe=1d&limit=90"),
  });

  const { data: watchlists } = useQuery({
    queryKey: ["watchlists"],
    queryFn: () => apiClient.get<WatchlistResponse[]>("/watchlists"),
  });

  const items = watchlists?.[0]?.items ?? [];

  return (
    <div className="space-y-4">
      <Card title="Indian Market Session & Data Freshness" className="border-border bg-surface" size="small">
        <Descriptions size="small" column={{ xs: 1, sm: 2, md: 4 }}>
          <Descriptions.Item label="Exchange">{status?.exchange ?? "NSE/BSE"}</Descriptions.Item>
          <Descriptions.Item label="Session">
            <Tag color={status?.is_open ? "green" : "default"}>
              {status?.session_label ?? "Checking..."}
            </Tag>
          </Descriptions.Item>
          <Descriptions.Item label="IST Time">{status?.current_ist ?? "—"}</Descriptions.Item>
          <Descriptions.Item label="Next Open">{status?.next_open_ist ?? "—"}</Descriptions.Item>
          <Descriptions.Item label="Data Mode">
            {status?.data_mode ?? "delayed"} ({status?.delay_minutes ?? 15}m)
          </Descriptions.Item>
          <Descriptions.Item label="Provider">{status?.provider ?? "mock"}</Descriptions.Item>
        </Descriptions>
      </Card>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}>
          <Card title="NIFTY 50 (Daily Delayed)" className="border-border bg-surface" size="small">
            {niftyLoading || !niftyCandles ? (
              <Skeleton active />
            ) : (
              <Suspense fallback={<Skeleton active />}>
                <CandlestickChart candles={niftyCandles.items} height={320} />
              </Suspense>
            )}
          </Card>
        </Col>

        <Col xs={24} lg={12}>
          <Card title="SENSEX (Daily Delayed)" className="border-border bg-surface" size="small">
            {sensexLoading || !sensexCandles ? (
              <Skeleton active />
            ) : (
              <Suspense fallback={<Skeleton active />}>
                <CandlestickChart candles={sensexCandles.items} height={320} />
              </Suspense>
            )}
          </Card>
        </Col>
      </Row>

      <Card title="Selected Instrument Daily Performance" className="border-border bg-surface" size="small">
        <Table
          size="small"
          rowKey="item_id"
          pagination={{ pageSize: 10 }}
          dataSource={items}
          columns={[
            { title: "Symbol", dataIndex: "symbol" },
            { title: "Exchange", dataIndex: "exchange" },
            { title: "Sector", dataIndex: "sector" },
            {
              title: "Last Close",
              dataIndex: "latest_close",
              render: (v: number | null) => (v != null ? v.toFixed(2) : "—"),
            },
            {
              title: "Daily Move",
              dataIndex: "change_pct",
              render: (v: number | null) =>
                v == null ? (
                  "—"
                ) : (
                  <span className={v >= 0 ? "text-bull" : "text-bear"}>
                    {v >= 0 ? "+" : ""}
                    {v.toFixed(2)}%
                  </span>
                ),
            },
          ]}
        />
      </Card>
    </div>
  );
};

export default MarketOverviewPage;
