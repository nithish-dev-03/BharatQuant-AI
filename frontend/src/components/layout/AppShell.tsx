import React, { useMemo, useState } from "react";
import { Layout, Menu, Input, Tag, Switch, Button, Tooltip, Space, Badge } from "antd";
import {
  Activity,
  BarChart3,
  Bell,
  Bot,
  Compass,
  FlaskConical,
  LayoutDashboard,
  ListChecks,
  Moon,
  Search,
  Settings,
  Sun,
} from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../../lib/api";
import { Instrument, MarketStatus } from "../../types/api";
import { useAppDispatch, useAppSelector } from "../../store";
import { setSelectedSymbol, toggleSidebar, toggleTheme } from "../../store/uiSlice";

const { Header, Sider, Content } = Layout;

interface AppShellProps {
  children: React.ReactNode;
}

const NAV_ITEMS = [
  { key: "/", icon: <LayoutDashboard size={16} />, label: "Dashboard" },
  { key: "/market", icon: <Compass size={16} />, label: "Market Overview" },
  { key: "/watchlist", icon: <ListChecks size={16} />, label: "Watchlist" },
  { key: "/analysis", icon: <BarChart3 size={16} />, label: "Stock / Index Analysis" },
  { key: "/forecasting", icon: <Bot size={16} />, label: "AI Forecasting" },
  { key: "/strategies", icon: <Activity size={16} />, label: "Strategy Analysis" },
  { key: "/backtesting", icon: <FlaskConical size={16} />, label: "Backtesting" },
  { key: "/alerts", icon: <Bell size={16} />, label: "Alerts" },
  { key: "/settings", icon: <Settings size={16} />, label: "Settings" },
];

export const AppShell: React.FC<AppShellProps> = ({ children }) => {
  const navigate = useNavigate();
  const location = useLocation();
  const dispatch = useAppDispatch();
  const { theme, sidebarCollapsed, selectedSymbol } = useAppSelector((s) => s.ui);
  const [searchTerm, setSearchTerm] = useState("");

  const { data: marketStatus } = useQuery({
    queryKey: ["market-status"],
    queryFn: () => apiClient.get<MarketStatus>("/market/status"),
    refetchInterval: 60_000,
    retry: 1,
  });

  const { data: instruments } = useQuery({
    queryKey: ["instruments-nav"],
    queryFn: () => apiClient.get<{ items: Instrument[] }>("/instruments?limit=50"),
    staleTime: 300_000,
    retry: 1,
  });

  const matchedInstrument = useMemo(() => {
    const q = searchTerm.trim().toUpperCase();
    if (!q || !instruments?.items) return null;
    return instruments.items.find(
      (i) => i.symbol.toUpperCase().includes(q) || i.company_name.toUpperCase().includes(q)
    );
  }, [instruments, searchTerm]);

  const handleSearchEnter = () => {
    if (matchedInstrument) {
      dispatch(setSelectedSymbol(matchedInstrument.symbol));
      navigate(`/analysis?symbol=${encodeURIComponent(matchedInstrument.symbol)}`);
      setSearchTerm("");
    }
  };

  return (
    <Layout className="min-h-screen bg-canvas text-textPrimary">
      <Sider
        collapsible
        collapsed={sidebarCollapsed}
        trigger={null}
        width={232}
        className="border-r border-border bg-surface"
        style={{ background: "var(--bg-surface)" }}
      >
        <div className="flex h-14 items-center justify-between border-b border-border px-4">
          {!sidebarCollapsed && (
            <div className="flex flex-col">
              <span className="text-sm font-semibold tracking-tight text-textPrimary">
                BharatQuant AI
              </span>
              <span className="text-[11px] text-textSecondary">Research Terminal · V1</span>
            </div>
          )}
          <Button
            type="text"
            aria-label="Toggle sidebar"
            icon={
              sidebarCollapsed ? (
                <span className="text-textSecondary">+</span>
              ) : (
                <span className="text-textSecondary">-</span>
              )
            }
            onClick={() => dispatch(toggleSidebar())}
          />
        </div>
        <Menu
          mode="inline"
          selectedKeys={[location.pathname]}
          items={NAV_ITEMS}
          onClick={({ key }) => navigate(key)}
          style={{ background: "transparent", borderInlineEnd: "none" }}
        />
      </Sider>

      <Layout className="bg-canvas">
        <Header
          className="flex h-14 items-center justify-between border-b border-border px-4"
          style={{ background: "var(--bg-surface)", paddingInline: 16 }}
        >
          <Space size="middle" className="items-center">
            <Input
              allowClear
              prefix={<Search size={14} className="text-textSecondary" />}
              placeholder="Search symbol (e.g. RELIANCE, NIFTY 50)..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              onPressEnter={handleSearchEnter}
              className="w-72"
              size="small"
            />
            {matchedInstrument && searchTerm.trim() && (
              <Button
                size="small"
                type="link"
                onClick={handleSearchEnter}
              >
                Open {matchedInstrument.symbol}
              </Button>
            )}
            <Tag color="blue" className="m-0 font-mono text-xs">
              Active: {selectedSymbol}
            </Tag>
          </Space>

          <Space size="middle" className="items-center">
            <Tooltip
              title={
                marketStatus
                  ? `${marketStatus.session_label} · Provider: ${marketStatus.provider}`
                  : "Checking exchange session"
              }
            >
              <Tag
                color={marketStatus?.is_open ? "green" : "default"}
                className="m-0 flex items-center gap-1.5 text-xs"
              >
                <Badge status={marketStatus?.is_open ? "success" : "default"} />
                {marketStatus
                  ? `NSE/BSE ${marketStatus.is_open ? "OPEN" : "CLOSED"}`
                  : "NSE/BSE"}
              </Tag>
            </Tooltip>

            <Tag color="gold" className="m-0 text-xs">
              Delayed ({marketStatus?.delay_minutes ?? 15}m) ·{" "}
              {marketStatus?.current_ist ?? "IST"}
            </Tag>

            <Tooltip title="Alert history">
              <Button
                type="text"
                size="small"
                aria-label="Open alerts"
                icon={<Bell size={16} />}
                onClick={() => navigate("/alerts")}
              />
            </Tooltip>

            <Switch
              checked={theme === "dark"}
              onChange={() => dispatch(toggleTheme())}
              checkedChildren={<Moon size={12} />}
              unCheckedChildren={<Sun size={12} />}
              aria-label="Toggle theme"
            />
          </Space>
        </Header>

        <Content className="min-h-[calc(100vh-3.5rem)] bg-canvas p-5">
          <div className="mb-4 rounded border border-border bg-elevated px-3 py-1.5 text-xs text-textSecondary">
            Read-only research platform · Delayed market data · Experimental TimesFM 2.5 forecasts
            (not financial advice or order execution).
          </div>
          {children}
        </Content>
      </Layout>
    </Layout>
  );
};
