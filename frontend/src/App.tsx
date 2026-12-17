import { useCallback, useEffect, useState } from "react";
import { Alert, AppBar, Badge, Box, Button, Chip, Container, MenuItem, TextField, Toolbar, Typography } from "@mui/material";
import { Link as RouterLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { api, getViewAs, setViewAs } from "./api";
import { Ctx } from "./context";
import { colors } from "./theme";
import type { Config, Glossary, Me } from "./types";
import Portfolio from "./pages/Portfolio";
import NewRequest from "./pages/NewRequest";
import AgentDetailPage from "./pages/AgentDetail";
import WeeklyUpdate from "./pages/WeeklyUpdate";
import ReviewQueue from "./pages/ReviewQueue";
import Guide from "./pages/Guide";

export default function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [config, setConfig] = useState<Config | null>(null);
  const [glossary, setGlossary] = useState<Glossary | null>(null);
  const [pending, setPending] = useState(0);
  const [error, setError] = useState("");
  const loc = useLocation();

  const reloadConfig = useCallback(async () => setConfig(await api<Config>("/api/config")), []);
  const reloadGlossary = useCallback(async () => setGlossary(await api<Glossary>("/api/glossary")), []);
  const reloadPending = useCallback(() => {
    api<{ pending_reviews: number }>("/api/portfolio").then((p) => setPending(p.pending_reviews)).catch(() => {});
  }, []);

  useEffect(() => {
    Promise.all([api<Me>("/api/me"), reloadConfig(), reloadGlossary()])
      .then(([m]) => { setMe(m); if (getViewAs() && !m.persona) setViewAs(""); })
      .catch((e) => setError(e.message));
    reloadPending();
  }, [reloadConfig, reloadGlossary, reloadPending]);

  const isCoe = me?.role === "coe";
  const nav = [
    { to: "/", label: "Portfolio" },
    { to: "/new", label: "New Request" },
    ...(isCoe ? [{ to: "/review", label: "Review Queue", badge: pending }] : []),
    ...(isCoe ? [{ to: "/weekly", label: "Weekly Update" }] : []),
    { to: "/guide", label: "Guide" },
  ];
  const active = (to: string) => (to === "/" ? loc.pathname === "/" || loc.pathname.startsWith("/agents") : loc.pathname.startsWith(to));
  const switchPersona = (id: string) => { setViewAs(id); window.location.reload(); };
  const persona = me?.personas.find((p) => p.id === me.persona);

  return (
    <Box sx={{ minHeight: "100vh" }}>
      <AppBar position="sticky" sx={{ bgcolor: colors.navy, borderBottom: `3px solid ${colors.lava}` }}>
        <Toolbar sx={{ gap: 1.5 }}>
          <Typography variant="h6" sx={{ fontWeight: 700, mr: 2, whiteSpace: "nowrap" }}>Genie Agent Tracker</Typography>
          {nav.map((n) => (
            <Button key={n.to} component={RouterLink} to={n.to}
              sx={{ color: "#fff", opacity: active(n.to) ? 1 : 0.72, whiteSpace: "nowrap", borderRadius: 0,
                borderBottom: active(n.to) ? `2px solid ${colors.lava}` : "2px solid transparent" }}>
              {"badge" in n && n.badge ? <Badge badgeContent={n.badge} color="secondary" sx={{ "& .MuiBadge-badge": { right: -10 } }}>{n.label}</Badge> : n.label}
            </Button>
          ))}
          <Box sx={{ flex: 1 }} />
          {me && me.personas.length > 0 && (
            <TextField select size="small" label="View as" value={me.persona || ""} onChange={(e) => switchPersona(e.target.value)}
              slotProps={{ select: { displayEmpty: true, renderValue: (v) => (v ? persona?.label : (me.demo_mode ? "Me (real access)" : "Me (COE)")) as string } }}
              sx={{ width: 200, "& .MuiInputBase-root": { color: "#fff", bgcolor: "rgba(255,255,255,0.08)" },
                "& .MuiInputLabel-root": { color: "rgba(255,255,255,0.75)" }, "& .MuiOutlinedInput-notchedOutline": { borderColor: "rgba(255,255,255,0.3)" },
                "& .MuiSvgIcon-root": { color: "#fff" } }}>
              <MenuItem value="">{me.demo_mode ? "Me (real access)" : "Me (COE)"}</MenuItem>
              {me.personas.filter((p) => p.id !== "self-coe").map((p) => (
                <MenuItem key={p.id} value={p.id}>
                  <Box><Typography>{p.label}</Typography><Typography variant="caption" color="text.secondary">{p.description}</Typography></Box>
                </MenuItem>
              ))}
            </TextField>
          )}
          {me && (
            <Box sx={{ textAlign: "right" }}>
              <Chip size="small" label={isCoe ? "Genie COE" : "Team member"}
                sx={{ bgcolor: isCoe ? colors.lava : "rgba(255,255,255,0.15)", color: "#fff", fontWeight: 600 }} />
              <Typography variant="caption" sx={{ display: "block", opacity: 0.8 }}>{me.email}</Typography>
            </Box>
          )}
        </Toolbar>
      </AppBar>
      {me?.persona && (
        <Alert severity="warning" sx={{ borderRadius: 0 }} action={<Button color="inherit" size="small" onClick={() => switchPersona("")}>Switch back</Button>}>
          {me.demo_mode ? "Demo mode: " : "Preview: "}you're viewing the app as <b>{persona?.label}</b> ({me.email}, {isCoe ? "Genie COE" : "team member"}). {persona?.description}
        </Alert>
      )}
      <Container maxWidth="xl" sx={{ py: 3 }}>
        {error && <Typography color="error">Could not load the app: {error}</Typography>}
        {me && config && glossary && (
          <Ctx.Provider value={{ me, config, glossary, reloadGlossary, reloadConfig }}>
            <Routes>
              <Route path="/" element={<Portfolio />} />
              <Route path="/new" element={<NewRequest config={config} me={me} />} />
              <Route path="/agents/:rid" element={<AgentDetailPage config={config} me={me} onChanged={reloadPending} />} />
              <Route path="/review" element={isCoe ? <ReviewQueue onChanged={reloadPending} /> : <Navigate to="/" />} />
              <Route path="/weekly" element={isCoe ? <WeeklyUpdate /> : <Navigate to="/" />} />
              <Route path="/guide" element={<Guide />} />
            </Routes>
          </Ctx.Provider>
        )}
      </Container>
    </Box>
  );
}
