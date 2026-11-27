import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { SignalBadge } from "./components/common/SignalBadge";
import { ErrorBoundary } from "./components/common/ErrorBoundary";

function mockFetch(url: string) {
  if (url.includes("/market/status")) {
    return {
      exchange: "NSE/BSE",
      is_open: false,
      session_label: "Post-Market",
      current_ist: "2026-11-27 12:00 IST",
      next_open_ist: "2026-11-30 09:15 IST",
      is_holiday: false,
      holiday_name: null,
      data_mode: "delayed-mock",
      delay_minutes: 15,
      provider: "mock",
      provider_healthy: true,
    };
  }
  if (url.includes("/instruments")) {
    return {
      items: [
        {
          id: 1,
          symbol: "NIFTY 50",
          exchange: "NSE",
          company_name: "NIFTY 50 Index",
          instrument_type: "INDEX",
          sector: "Benchmark",
          is_active: true,
        },
        {
          id: 2,
          symbol: "RELIANCE",
          exchange: "NSE",
          company_name: "Reliance Industries",
          instrument_type: "EQ",
          sector: "Energy",
          is_active: true,
        },
      ],
      total: 2,
      limit: 50,
      offset: 0,
    };
  }
  if (url.includes("/market/") && url.includes("/latest")) {
    return {
      symbol: "NIFTY 50",
      exchange: "NSE",
      company_name: "NIFTY 50 Index",
      instrument_type: "INDEX",
      timeframe: "1d",
      candle_time: "2026-11-26T10:00:00Z",
      received_at: "2026-11-26T10:15:00Z",
      close: 24250.5,
      open: 24100.0,
      high: 24300.0,
      low: 24080.0,
      volume: 0,
      change: 150.5,
      change_pct: 0.62,
      provider: "mock",
      delay_seconds: 900,
      is_delayed: true,
      is_mock_data: true,
    };
  }
  if (url.includes("/watchlists")) {
    return [
      {
        id: 1,
        name: "Core NSE Watchlist",
        description: "Default",
        items: [
          {
            item_id: 10,
            instrument_id: 2,
            symbol: "RELIANCE",
            exchange: "NSE",
            company_name: "Reliance Industries",
            instrument_type: "EQ",
            sector: "Energy",
            latest_close: 1320.5,
            change_pct: 1.25,
            candle_time: "2026-11-26T10:00:00Z",
            delay_seconds: 900,
            latest_signal: "BULLISH_SETUP",
            latest_trend: "BULLISH",
          },
        ],
      },
    ];
  }
  if (url.includes("/signals")) {
    return [
      {
        id: 1,
        symbol: "RELIANCE",
        exchange: "NSE",
        strategy_code: "trend_following",
        strategy_name: "Trend Following",
        strategy_version: "1.0.0",
        timeframe: "1d",
        signal: "BULLISH_SETUP",
        trend: "BULLISH",
        risk_level: "LOW",
        reasons: ["EMA 20 above EMA 50"],
        indicator_snapshot: { rsi_14: 58.5 },
        forecast_direction: "UPWARD",
        generated_at: "2026-11-26T10:15:00Z",
        data_cutoff: "2026-11-26T10:00:00Z",
        is_delayed: true,
      },
    ];
  }
  if (url.includes("/alerts")) {
    return [];
  }
  if (url.includes("/health/ready")) {
    return {
      status: "ready",
      database: "ok",
      redis: "ok",
      market_data_provider: "mock",
      sms_enabled: false,
      timestamp: "2026-11-27T06:30:00Z",
    };
  }
  return {};
}

describe("Frontend Application", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) =>
        Promise.resolve({
          ok: true,
          status: 200,
          json: () => Promise.resolve(mockFetch(String(input))),
        })
      )
    );
  });

  it(
    "renders dashboard shell, delayed indicator, and navigates to Watchlist",
    async () => {
      render(<App />);
      expect(screen.getByText("BharatQuant AI")).toBeInTheDocument();
      expect(screen.getByText(/Read-only research platform/i)).toBeInTheDocument();

      await waitFor(
        () => {
          expect(screen.getByText(/Top Gainers/i)).toBeInTheDocument();
        },
        { timeout: 10000 }
      );

      fireEvent.click(screen.getByText("Watchlist"));
      await waitFor(
        () => {
          expect(screen.getByText("Monitored NSE / BSE Watchlist")).toBeInTheDocument();
        },
        { timeout: 10000 }
      );
    },
    15000
  );

  it("renders SignalBadge variants accurately", () => {
    render(
      <div>
        <SignalBadge signal="BULLISH_SETUP" />
        <SignalBadge signal="BEARISH_SETUP" />
        <SignalBadge signal="STALE_DATA" />
        <SignalBadge signal="INSUFFICIENT_DATA" />
      </div>
    );
    expect(screen.getByText("BULLISH SETUP")).toBeInTheDocument();
    expect(screen.getByText("BEARISH SETUP")).toBeInTheDocument();
    expect(screen.getByText("STALE DATA")).toBeInTheDocument();
    expect(screen.getByText("INSUFFICIENT DATA")).toBeInTheDocument();
  });

  it("catches component render failures in ErrorBoundary", () => {
    const Boom = () => {
      throw new Error("Simulated chart error");
    };
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    render(
      <ErrorBoundary>
        <Boom />
      </ErrorBoundary>
    );
    expect(screen.getByText("View Rendering Error")).toBeInTheDocument();
    expect(screen.getByText("Simulated chart error")).toBeInTheDocument();
    spy.mockRestore();
  });
});
