import { useEffect, useMemo, useState } from "react";
import { Box, Button, FormControlLabel, MenuItem, Paper, Switch, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography } from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import { api } from "../api";
import { HealthChip, ProgressBar, StatusChip } from "../components/Chips";
import InfoTip from "../components/InfoTip";
import { HEALTH_TERM, STATUS_TERM, useApp } from "../context";
import { colors } from "../theme";
import type { Agent } from "../types";

interface Portfolio { by_status: Record<string, number>; by_health: Record<string, number>; total: number; pending_reviews: number }

const ORDER = ["New Demand", "Ready to Implement", "Implementation", "Pilot", "In Production", "Deferred"];
// Table order: work in flight first, then the queue, then done and parked.
const ROW_ORDER = ["Pilot", "Implementation", "Ready to Implement", "New Demand", "In Production", "Deferred"];

function Tile({ label, value, color, onClick, selected, termKey }: { label: string; value: number; color: string; onClick?: () => void; selected?: boolean; termKey?: string }) {
  return (
    <Paper onClick={onClick} sx={{ p: 2, flex: 1, minWidth: 130, cursor: onClick ? "pointer" : "default",
      borderColor: selected ? color : undefined, borderWidth: selected ? 2 : 1, bgcolor: selected ? color + "0D" : "#fff" }}>
      <Typography sx={{ fontSize: 30, fontWeight: 700, color, lineHeight: 1.1 }}>{value}</Typography>
      <Typography variant="body2" color="text.secondary">{label}<InfoTip termKey={termKey} /></Typography>
    </Paper>
  );
}

const fmt = (d?: string | null) => (d ? new Date(d + "T00:00:00").toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) : "");

export default function Portfolio() {
  const [agents, setAgents] = useState<Agent[] | null>(null);
  const [pf, setPf] = useState<Portfolio | null>(null);
  const [status, setStatus] = useState("");
  const [health, setHealth] = useState("");
  const [q, setQ] = useState("");
  const [error, setError] = useState("");
  const nav = useNavigate();
  const { me } = useApp();
  const [mineOnly, setMineOnly] = useState(false);
  const mineCount = (agents || []).filter((a) => a.is_mine).length;
  useEffect(() => { if (me.role !== "coe" && mineCount > 0) setMineOnly(true); }, [me.role, mineCount]);

  useEffect(() => {
    Promise.all([api<Agent[]>("/api/agents"), api<Portfolio>("/api/portfolio")])
      .then(([a, p]) => { setAgents(a); setPf(p); })
      .catch((e) => setError(e.message));
  }, []);

  const rows = useMemo(() => (agents || [])
    .filter((a) => !mineOnly || a.is_mine)
    .filter((a) => !status || a.portfolio_status === status)
    .filter((a) => !health || (["Implementation", "Pilot"].includes(a.portfolio_status) && a.progress?.health === health))
    .filter((a) => !q || `${a.agent_name} ${a.business_area} ${a.request_id} ${a.pm_name || ""} ${a.coe_advisor_name || ""}`.toLowerCase().includes(q.toLowerCase()))
    .sort((a, b) => ROW_ORDER.indexOf(a.portfolio_status) - ROW_ORDER.indexOf(b.portfolio_status) || a.agent_name.localeCompare(b.agent_name)),
  [agents, status, health, q, mineOnly]);

  if (error) return <Typography color="error">{error}</Typography>;
  if (!agents || !pf) return <Typography color="text.secondary">Loading portfolio...</Typography>;

  return (
    <Box>
      <Box sx={{ display: "flex", alignItems: "center", mb: 2 }}>
        <Box sx={{ flex: 1 }}>
          <Typography variant="h5" sx={{ fontWeight: 700 }}>Genie Agent Portfolio</Typography>
          <Typography color="text.secondary">Every Genie Agent request, from intake to production.</Typography>
        </Box>
        <Button variant="contained" color="secondary" startIcon={<AddIcon />} component={RouterLink} to="/new">New Request</Button>
      </Box>

      <Typography variant="overline" sx={{ color: colors.lava, fontWeight: 700 }}>By status</Typography>
      <Box sx={{ display: "flex", gap: 1.5, flexWrap: "wrap", mb: 2 }}>
        {ORDER.map((s) => (
          <Tile key={s} label={s} termKey={STATUS_TERM[s]} value={pf.by_status[s] || 0} color={colors.navy} selected={status === s}
            onClick={() => { setStatus(status === s ? "" : s); setHealth(""); }} />
        ))}
        <Tile label="Total" value={pf.total} color={colors.lava} selected={!status && !health} onClick={() => { setStatus(""); setHealth(""); }} />
      </Box>

      <Typography variant="overline" sx={{ color: colors.lava, fontWeight: 700 }}>In-flight health (implementation and pilot)</Typography>
      <Box sx={{ display: "flex", gap: 1.5, mb: 3, alignItems: "stretch" }}>
        {(["On Track", "At Risk", "Delayed"] as const).map((h) => (
          <Tile key={h} label={h} termKey={HEALTH_TERM[h]} value={pf.by_health[h] || 0}
            color={h === "On Track" ? colors.green : h === "At Risk" ? colors.amber : colors.red}
            selected={health === h} onClick={() => { setHealth(health === h ? "" : h); setStatus(""); }} />
        ))}
        {me.role === "coe" && (
          <Tile label="Gate reviews waiting on the COE" value={pf.pending_reviews} color={colors.lava} onClick={() => nav("/review")} termKey="term_coe_gate" />
        )}
        <Box sx={{ flex: 1 }} />
      </Box>

      <Paper>
        <Box sx={{ display: "flex", gap: 2, p: 2 }}>
          <TextField size="small" label="Search" value={q} onChange={(e) => setQ(e.target.value)} sx={{ width: 320 }}
            placeholder="Agent, area, request #, PM, advisor" />
          <TextField size="small" select label="Status" value={status} onChange={(e) => setStatus(e.target.value)} sx={{ width: 220 }}>
            <MenuItem value="">All statuses</MenuItem>
            {ORDER.map((s) => <MenuItem key={s} value={s}>{s}</MenuItem>)}
          </TextField>
          <FormControlLabel sx={{ ml: 1 }} control={<Switch checked={mineOnly} onChange={(e) => setMineOnly(e.target.checked)} color="secondary" />}
            label={`My agents (${mineCount})`} />
          <Box sx={{ flex: 1 }} />
          <Typography variant="body2" color="text.secondary" sx={{ alignSelf: "center" }}>{rows.length} of {agents.length} agents</Typography>
        </Box>
        <Table size="small">
          <TableHead>
            <TableRow sx={{ "& th": { fontWeight: 700, bgcolor: colors.oat } }}>
              <TableCell sx={{ whiteSpace: "nowrap" }}>Request #</TableCell><TableCell>Genie Agent</TableCell><TableCell>Status</TableCell>
              <TableCell>Current step</TableCell><TableCell>Progress<InfoTip termKey="term_percent_complete" /></TableCell><TableCell>Health</TableCell>
              <TableCell>Target date</TableCell><TableCell>PM<InfoTip termKey="role_pm" /></TableCell><TableCell sx={{ whiteSpace: "nowrap" }}>COE advisor<InfoTip termKey="role_coe_advisor" /></TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((a) => {
              const inflight = ["Implementation", "Pilot"].includes(a.portfolio_status);
              return (
                <TableRow key={a.request_id} hover sx={{ cursor: "pointer" }} onClick={() => nav(`/agents/${a.request_id}`)}>
                  <TableCell sx={{ color: colors.gray, whiteSpace: "nowrap" }}>{a.request_id}</TableCell>
                  <TableCell>
                    <Typography sx={{ fontWeight: 600 }}>{a.agent_name}</Typography>
                    <Typography variant="body2" color="text.secondary">{a.business_area}</Typography>
                  </TableCell>
                  <TableCell><StatusChip status={a.portfolio_status} /></TableCell>
                  <TableCell sx={{ maxWidth: 260 }}>
                    {inflight ? (a.progress?.current_step_name || "All steps complete") : <Typography variant="body2" color="text.secondary">n/a</Typography>}
                  </TableCell>
                  <TableCell>{a.progress && (inflight || a.portfolio_status === "In Production") && <ProgressBar value={a.progress.percent_complete} />}</TableCell>
                  <TableCell>{inflight ? <HealthChip health={a.progress?.health} /> : null}</TableCell>
                  <TableCell sx={{ whiteSpace: "nowrap" }}>{fmt(a.target_date)}</TableCell>
                  <TableCell>{a.pm_name}</TableCell>
                  <TableCell>{a.coe_advisor_name || <Typography variant="body2" color="text.secondary">Unassigned</Typography>}</TableCell>
                </TableRow>
              );
            })}
            {rows.length === 0 && (
              <TableRow><TableCell colSpan={9}><Typography color="text.secondary" sx={{ py: 3, textAlign: "center" }}>No agents match these filters.</Typography></TableCell></TableRow>
            )}
          </TableBody>
        </Table>
      </Paper>
    </Box>
  );
}
