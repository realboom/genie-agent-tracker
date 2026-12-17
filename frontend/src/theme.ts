import { createTheme } from "@mui/material/styles";

export const colors = {
  navy: "#1B3139",
  navyDark: "#0B2026",
  lava: "#FF3621",
  oat: "#F9F7F4",
  oatMedium: "#EEEDE9",
  gray: "#5A6F77",
  line: "#DCE0E2",
  green: "#00A972",
  amber: "#B57A00",
  red: "#C41E1E",
};

export const theme = createTheme({
  palette: {
    primary: { main: colors.navy },
    secondary: { main: colors.lava },
    background: { default: colors.oat, paper: "#FFFFFF" },
    text: { primary: colors.navyDark, secondary: colors.gray },
  },
  typography: { fontFamily: '"DM Sans", "Segoe UI", Arial, sans-serif', button: { textTransform: "none", fontWeight: 600 } },
  shape: { borderRadius: 8 },
  components: {
    MuiPaper: { defaultProps: { elevation: 0 }, styleOverrides: { root: { border: `1px solid ${colors.line}` } } },
    MuiAppBar: { styleOverrides: { root: { border: "none" } } },
  },
});
