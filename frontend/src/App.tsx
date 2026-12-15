import { useMemo, useState } from "react";
import CssBaseline from "@mui/material/CssBaseline";
import { ThemeProvider } from "@mui/material/styles";

import DashboardPage from "./dashboard/DashboardPage";
import { dashboardTheme, readThemeMode, storeThemeMode } from "./theme";

export default function App() {
  const [mode, setMode] = useState(readThemeMode);
  const theme = useMemo(() => dashboardTheme(mode), [mode]);

  function toggleTheme() {
    const next = mode === "dark" ? "light" : "dark";
    setMode(next);
    storeThemeMode(next);
  }

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline enableColorScheme />
      <DashboardPage mode={mode} onToggleTheme={toggleTheme} />
    </ThemeProvider>
  );
}
