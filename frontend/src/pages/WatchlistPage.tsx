import React, { useMemo, useState } from "react";
import { Button, Card, Input, Popconfirm, Select, Space, Table, Tag, message } from "antd";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { Plus, Trash2 } from "lucide-react";
import { apiClient } from "../lib/api";
import { Instrument, WatchlistResponse } from "../types/api";
import { SignalBadge } from "../components/common/SignalBadge";
import { useAppDispatch } from "../store";
import { setSelectedSymbol } from "../store/uiSlice";

const WatchlistPage: React.FC = () => {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const dispatch = useAppDispatch();
  const [search, setSearch] = useState("");
  const [signalFilter, setSignalFilter] = useState<string>("ALL");
  const [symbolToAdd, setSymbolToAdd] = useState<string | undefined>(undefined);

  const { data: watchlists, isLoading } = useQuery({
    queryKey: ["watchlists"],
    queryFn: () => apiClient.get<WatchlistResponse[]>("/watchlists"),
  });

  const { data: instrumentsData } = useQuery({
    queryKey: ["instruments-all"],
    queryFn: () => apiClient.get<{ items: Instrument[] }>("/instruments?limit=100"),
  });

  const addMutation = useMutation({
    mutationFn: (symbol: string) =>
      apiClient.post("/watchlists/items", {
        watchlist_id: watchlists?.[0]?.id,
        symbol,
      }),
    onSuccess: () => {
      message.success("Symbol added to watchlist");
      setSymbolToAdd(undefined);
      queryClient.invalidateQueries({ queryKey: ["watchlists"] });
    },
    onError: (err: Error) => message.error(err.message),
  });

  const removeMutation = useMutation({
    mutationFn: (itemId: number) => apiClient.delete(`/watchlists/items/${itemId}`),
    onSuccess: () => {
      message.success("Symbol removed from watchlist");
      queryClient.invalidateQueries({ queryKey: ["watchlists"] });
    },
    onError: (err: Error) => message.error(err.message),
  });

  const items = useMemo(() => watchlists?.[0]?.items ?? [], [watchlists]);
  const existingSymbols = useMemo(() => new Set(items.map((i) => i.symbol)), [items]);

  const availableToAdd = useMemo(
    () =>
      (instrumentsData?.items ?? [])
        .filter((inst) => !existingSymbols.has(inst.symbol))
        .map((inst) => ({
          value: inst.symbol,
          label: `${inst.symbol} (${inst.exchange}) — ${inst.company_name}`,
        })),
    [instrumentsData, existingSymbols]
  );

  const filteredItems = useMemo(() => {
    const q = search.trim().toLowerCase();
    return items.filter((item) => {
      const matchesText =
        !q ||
        item.symbol.toLowerCase().includes(q) ||
        item.company_name.toLowerCase().includes(q);
      const matchesSig =
        signalFilter === "ALL" || (item.latest_signal ?? "NONE") === signalFilter;
      return matchesText && matchesSig;
    });
  }, [items, search, signalFilter]);

  return (
    <Card
      title="Monitored NSE / BSE Watchlist"
      className="border-border bg-surface"
      extra={
        <Space wrap>
          <Select
            showSearch
            allowClear
            placeholder="Add symbol to watchlist..."
            style={{ width: 280 }}
            value={symbolToAdd}
            onChange={(val) => setSymbolToAdd(val)}
            options={availableToAdd}
          />
          <Button
            type="primary"
            icon={<Plus size={14} />}
            disabled={!symbolToAdd}
            loading={addMutation.isPending}
            onClick={() => symbolToAdd && addMutation.mutate(symbolToAdd)}
          >
            Add
          </Button>
        </Space>
      }
    >
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Input
          allowClear
          placeholder="Filter watchlist by symbol or company..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-72"
        />
        <Select
          value={signalFilter}
          onChange={setSignalFilter}
          style={{ width: 190 }}
          options={[
            { value: "ALL", label: "All Signals" },
            { value: "BULLISH_SETUP", label: "Bullish Setup" },
            { value: "BEARISH_SETUP", label: "Bearish Setup" },
            { value: "NEUTRAL", label: "Neutral" },
          ]}
        />
      </div>

      <Table
        loading={isLoading}
        rowKey="item_id"
        dataSource={filteredItems}
        pagination={{ pageSize: 15 }}
        columns={[
          {
            title: "Symbol",
            dataIndex: "symbol",
            render: (sym: string) => (
              <a
                className="font-mono font-semibold"
                onClick={() => {
                  dispatch(setSelectedSymbol(sym));
                  navigate(`/analysis?symbol=${encodeURIComponent(sym)}`);
                }}
              >
                {sym}
              </a>
            ),
          },
          { title: "Exchange", dataIndex: "exchange", render: (e: string) => <Tag>{e}</Tag> },
          { title: "Company", dataIndex: "company_name" },
          {
            title: "Latest Price",
            dataIndex: "latest_close",
            render: (v: number | null) => (
              <span className="font-mono tabular-nums">{v != null ? v.toFixed(2) : "—"}</span>
            ),
          },
          {
            title: "Move %",
            dataIndex: "change_pct",
            sorter: (a, b) => (a.change_pct ?? 0) - (b.change_pct ?? 0),
            render: (v: number | null) =>
              v == null ? (
                "—"
              ) : (
                <span className={`tabular-nums ${v >= 0 ? "text-bull" : "text-bear"}`}>
                  {v >= 0 ? "+" : ""}
                  {v.toFixed(2)}%
                </span>
              ),
          },
          {
            title: "Delayed Candle",
            dataIndex: "candle_time",
            render: (dt: string | null) =>
              dt ? new Date(dt).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" }) : "—",
          },
          {
            title: "Trend",
            dataIndex: "latest_trend",
            render: (t: string | null) => <Tag>{t ?? "—"}</Tag>,
          },
          {
            title: "Signal",
            dataIndex: "latest_signal",
            render: (s: string | null) => <SignalBadge signal={s} />,
          },
          {
            title: "Actions",
            key: "actions",
            render: (_val, rec) => (
              <Popconfirm
                title={`Remove ${rec.symbol} from watchlist?`}
                onConfirm={() => removeMutation.mutate(rec.item_id)}
              >
                <Button size="small" danger type="text" icon={<Trash2 size={14} />} />
              </Popconfirm>
            ),
          },
        ]}
      />
    </Card>
  );
};

export default WatchlistPage;
