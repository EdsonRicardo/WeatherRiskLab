import { createTheme, type PaletteMode } from "@mui/material/styles";

const THEME_KEY = "weather-risk-lab:color-mode";

export function readThemeMode(): PaletteMode {
  if (typeof window === "undefined") return "dark";
  try {
    return window.localStorage.getItem(THEME_KEY) === "light"
      ? "light"
      : "dark";
  } catch {
    return "dark";
  }
}

export function storeThemeMode(mode: PaletteMode) {
  try {
    window.localStorage.setItem(THEME_KEY, mode);
  } catch {
    // The dashboard remains usable with storage disabled.
  }
}

export function dashboardTheme(mode: PaletteMode) {
  const dark = mode === "dark";
  return createTheme({
    palette: {
      mode,
      background: {
        default: dark ? "#0d1523" : "#eef2f7",
        paper: dark ? "#152135" : "#ffffff",
      },
      primary: {
        main: dark ? "#65dbc9" : "#106b5d",
        contrastText: dark ? "#102629" : "#ffffff",
      },
      secondary: { main: dark ? "#93a9cc" : "#52698e" },
      warning: { main: dark ? "#efbc69" : "#925806" },
      text: {
        primary: dark ? "#edf3fb" : "#18253b",
        secondary: dark ? "#a5b6cf" : "#465974",
      },
      divider: dark ? "#2b3c54" : "#d8e1ed",
    },
    shape: { borderRadius: 8 },
    typography: {
      fontFamily: 'system-ui, "Segoe UI", sans-serif',
      h1: { fontSize: "1.55rem", fontWeight: 720, letterSpacing: "-0.02em" },
      h2: { fontSize: "1.125rem", fontWeight: 700 },
      h6: { fontSize: "1rem", fontWeight: 700 },
      subtitle1: { fontSize: "0.95rem", lineHeight: 1.4, fontWeight: 700 },
    },
    components: {
      MuiButton: {
        defaultProps: { disableElevation: true },
        styleOverrides: {
          root: { textTransform: "none", fontWeight: 650 },
        },
      },
      MuiCssBaseline: {
        styleOverrides: {
          body: { fontVariantNumeric: "tabular-nums" },
        },
      },
    },
  });
}
