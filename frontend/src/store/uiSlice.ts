import { createSlice, PayloadAction } from "@reduxjs/toolkit";

export type ThemeMode = "dark" | "light";
export type Timeframe = "1d" | "15m";

interface UIState {
  theme: ThemeMode;
  sidebarCollapsed: boolean;
  selectedSymbol: string;
  selectedTimeframe: Timeframe;
}

const initialTheme = ((): ThemeMode => {
  if (typeof window !== "undefined") {
    const saved = window.localStorage.getItem("bharatquant_theme");
    if (saved === "light" || saved === "dark") {
      return saved;
    }
  }
  return "dark";
})();

const initialState: UIState = {
  theme: initialTheme,
  sidebarCollapsed: false,
  selectedSymbol: "NIFTY 50",
  selectedTimeframe: "1d",
};

const uiSlice = createSlice({
  name: "ui",
  initialState,
  reducers: {
    toggleTheme(state) {
      state.theme = state.theme === "dark" ? "light" : "dark";
      if (typeof window !== "undefined") {
        window.localStorage.setItem("bharatquant_theme", state.theme);
        document.documentElement.setAttribute("data-theme", state.theme);
      }
    },
    setTheme(state, action: PayloadAction<ThemeMode>) {
      state.theme = action.payload;
      if (typeof window !== "undefined") {
        window.localStorage.setItem("bharatquant_theme", state.theme);
        document.documentElement.setAttribute("data-theme", state.theme);
      }
    },
    toggleSidebar(state) {
      state.sidebarCollapsed = !state.sidebarCollapsed;
    },
    setSelectedSymbol(state, action: PayloadAction<string>) {
      state.selectedSymbol = action.payload;
    },
    setSelectedTimeframe(state, action: PayloadAction<Timeframe>) {
      state.selectedTimeframe = action.payload;
    },
  },
});

export const {
  toggleTheme,
  setTheme,
  toggleSidebar,
  setSelectedSymbol,
  setSelectedTimeframe,
} = uiSlice.actions;

export default uiSlice.reducer;
