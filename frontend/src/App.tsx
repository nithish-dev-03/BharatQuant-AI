import React, { Suspense, lazy, useEffect } from "react";
import { ConfigProvider, Spin, theme as antdTheme } from "antd";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Provider } from "react-redux";
import { store, useAppSelector } from "./store";
import { AppShell } from "./components/layout/AppShell";
import { ErrorBoundary } from "./components/common/ErrorBoundary";

const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const MarketOverviewPage = lazy(() => import("./pages/MarketOverviewPage"));
const WatchlistPage = lazy(() => import("./pages/WatchlistPage"));
const StockAnalysisPage = lazy(() => import("./pages/StockAnalysisPage"));
const ForecastingPage = lazy(() => import("./pages/ForecastingPage"));
const StrategyAnalysisPage = lazy(() => import("./pages/StrategyAnalysisPage"));
const BacktestingPage = lazy(() => import("./pages/BacktestingPage"));
const AlertsPage = lazy(() => import("./pages/AlertsPage"));
const SettingsPage = lazy(() => import("./pages/SettingsPage"));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
});

const ThemedApp: React.FC = () => {
  const mode = useAppSelector((s) => s.ui.theme);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", mode);
  }, [mode]);

  return (
    <ConfigProvider
      theme={{
        algorithm: mode === "dark" ? antdTheme.darkAlgorithm : antdTheme.defaultAlgorithm,
        token: {
          colorPrimary: "#6366f1",
          borderRadius: 6,
          fontFamily: "Inter, system-ui, -apple-system, sans-serif",
        },
      }}
    >
      <BrowserRouter>
        <AppShell>
          <ErrorBoundary>
            <Suspense
              fallback={
                <div className="flex h-64 items-center justify-center">
                  <Spin size="large" />
                </div>
              }
            >
              <Routes>
                <Route path="/" element={<DashboardPage />} />
                <Route path="/market" element={<MarketOverviewPage />} />
                <Route path="/watchlist" element={<WatchlistPage />} />
                <Route path="/analysis" element={<StockAnalysisPage />} />
                <Route path="/forecasting" element={<ForecastingPage />} />
                <Route path="/strategies" element={<StrategyAnalysisPage />} />
                <Route path="/backtesting" element={<BacktestingPage />} />
                <Route path="/alerts" element={<AlertsPage />} />
                <Route path="/settings" element={<SettingsPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </Suspense>
          </ErrorBoundary>
        </AppShell>
      </BrowserRouter>
    </ConfigProvider>
  );
};

export const App: React.FC = () => (
  <Provider store={store}>
    <QueryClientProvider client={queryClient}>
      <ThemedApp />
    </QueryClientProvider>
  </Provider>
);

export default App;
