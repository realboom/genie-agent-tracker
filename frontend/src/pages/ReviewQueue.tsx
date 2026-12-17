import { useCallback, useEffect, useState } from "react";
import { Alert, Box, Button, Checkbox, Chip, FormControlLabel, Paper, TextField, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";
import { api, ApiError, send } from "../api";
import { HealthChip } from "../components/Chips";
import InfoTip from "../components/InfoTip";
import { colors } from "../theme";
import type { Agent, QueueReview } from "../types";

interface Queue { pending_reviews: QueueReview[]; new_demands: Agent[]; needs_attention: Agent[]; unassigned_advisor: Agent[] }

function Section({ title, count, children, help }: { title: string; count: number; children: React.ReactNode; help?: string }) {
  return (
    <Box sx={{ mb: 3 }}>
      <Box sx={{ display: "flex", alignItems: "center", gap: 1, mb: 1 }}>
        <Typography variant="overline" sx={{ color: colors.lava, fontWeight: 700 }}>{title}</Typography>
        <Chip size="small" label={count} sx={{ bgcolor: count ? colors.lava : colors.oatMedium, color: count ? "#fff" : colors.gray, height: 20 }} />
      </Box>
      {help && <Typography variant="body2" color="text.secondary" sx={{ mt: -0.5, mb: 1 }}>{help}</Typography>}
      {count === 0 ? <Typography color="text.secondary" sx={{ mb: 1 }}>Nothing here right now.</Typography> : children}
    </Box>
  );
}

function ReviewCard({ r, onDone }: { r: QueueReview; onDone: (msg: string) => void }) {
  const [checked, setChecked] = useState<Record<string, boolean>>({});
  const [comment, setComment] = useState("");
  const [err, setErr] = useState("");
  const all = r.checklist_items.every((i) => checked[i]);
  const decide = async (decision: string) => {
    try {
      await api(`/api/reviews/${r.review_id}/decision`, send("POST", { decision, comment, checklist: checked }));
      onDone(`${r.agent_name}: ${decision === "Approved" ? "approved" : "changes requested"}.`);
    } catch (e) { setErr((e as ApiError).message + (Object.values((e as ApiError).errors).length ? ` ${Object.values((e as ApiError).errors).join(" ")}` : "")); }
  };
  return (
    <Paper sx={{ p: 2.5, mb: 1.5, borderLeft: `4px solid ${colors.lava}` }}>
      <Box sx={{ display: "flex", gap: 2, flexWrap: "wrap", alignItems: "flex-start" }}>
        <Box sx={{ flex: 1, minWidth: 260 }}>
          <Typography variant="body2" color="text.secondary">{r.request_id} · {r.business_area}</Typography>
          <Typography sx={{ fontWeight: 700, fontSize: 18 }}>
            <RouterLink to={`/agents/${r.request_id}`} style={{ color: colors.navy }}>{r.agent_name}</RouterLink>
          </Typography>
          <Box sx={{ display: "flex", alignItems: "center", gap: 0.5 }}>
            <Chip size="small" label={r.step_name} sx={{ bgcolor: colors.navy, color: "#fff" }} />
            <InfoTip termKey={`step_${r.step_key}`} />
          </Box>
          <Typography variant="body2" sx={{ mt: 1 }}>
            Submitted by {r.submitted_by} · waiting {r.waiting_days} day{r.waiting_days === 1 ? "" : "s"} · COE advisor: {r.coe_advisor_name || "Unassigned"}
          </Typography>
          {r.submission_note && <Alert severity="info" sx={{ mt: 1 }}>{r.submission_note}</Alert>}
        </Box>
        <Box sx={{ flex: 1.3, minWidth: 320 }}>
          <Typography sx={{ fontWeight: 700, mb: 0.5 }}>Review checklist</Typography>
          {r.checklist_items.map((i) => (
            <FormControlLabel key={i} sx={{ display: "flex", alignItems: "flex-start", mb: 0.25 }}
              control={<Checkbox size="small" sx={{ pt: 0.25 }} checked={!!checked[i]} onChange={(e) => setChecked({ ...checked, [i]: e.target.checked })} />}
              label={<Typography variant="body2">{i}</Typography>} />
          ))}
          <TextField fullWidth size="small" multiline minRows={2} label="Comment for the team" value={comment}
            onChange={(e) => setComment(e.target.value)} sx={{ mt: 1 }} placeholder="Required when you request changes" />
          {err && <Alert severity="error" sx={{ mt: 1 }}>{err}</Alert>}
          <Box sx={{ display: "flex", gap: 1, mt: 1.5 }}>
            <Tooltipish disabled={!all} text="Check every item to approve">
              <Button variant="contained" color="secondary" disabled={!all} onClick={() => decide("Approved")}>Approve</Button>
            </Tooltipish>
            <Button variant="outlined" onClick={() => decide("Changes Requested")}>Request changes</Button>
          </Box>
        </Box>
      </Box>
    </Paper>
  );
}

function Tooltipish({ disabled, text, children }: { disabled: boolean; text: string; children: React.ReactNode }) {
  return <span title={disabled ? text : ""}>{children}</span>;
}

function TriageRow({ a, onDone }: { a: Agent; onDone: (msg: string) => void }) {
  const [reason, setReason] = useState("");
  const [deferring, setDeferring] = useState(false);
  const [err, setErr] = useState("");
  const set = async (status: string, note: string) => {
    try { await api(`/api/agents/${a.request_id}/status`, send("POST", { status, note })); onDone(`${a.agent_name} moved to ${status}.`); }
    catch (e) { setErr((e as ApiError).message); }
  };
  const opened = String(a.created_at || "").slice(0, 10);
  return (
    <Paper sx={{ p: 2, mb: 1 }}>
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, flexWrap: "wrap" }}>
        <Box sx={{ flex: 1, minWidth: 240 }}>
          <Typography sx={{ fontWeight: 700 }}><RouterLink to={`/agents/${a.request_id}`} style={{ color: colors.navy }}>{a.agent_name}</RouterLink></Typography>
          <Typography variant="body2" color="text.secondary">{a.request_id} · {a.business_area} · opened {opened} · business owner {a.business_owner_name}</Typography>
          <Typography variant="body2" sx={{ mt: 0.5 }}>{a.use_case_summary}</Typography>
        </Box>
        {!deferring ? (
          <Box sx={{ display: "flex", gap: 1 }}>
            <Button variant="contained" color="secondary" onClick={() => set("Ready to Implement", "Approved at intake triage.")}>Approve: Ready to Implement</Button>
            <Button variant="outlined" onClick={() => setDeferring(true)}>Defer</Button>
          </Box>
        ) : (
          <Box sx={{ display: "flex", gap: 1, alignItems: "center", minWidth: 380 }}>
            <TextField size="small" label="Reason for deferring" value={reason} onChange={(e) => setReason(e.target.value)} sx={{ flex: 1 }} />
            <Button variant="contained" disabled={!reason.trim()} onClick={() => set("Deferred", reason)}>Defer</Button>
            <Button onClick={() => setDeferring(false)}>Cancel</Button>
          </Box>
        )}
      </Box>
      {err && <Alert severity="error" sx={{ mt: 1 }}>{err}</Alert>}
    </Paper>
  );
}

export default function ReviewQueue({ onChanged }: { onChanged: () => void }) {
  const [q, setQ] = useState<Queue | null>(null);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const load = useCallback(() => api<Queue>("/api/review-queue").then(setQ).catch((e) => setError(e.message)), []);
  useEffect(() => { load(); }, [load]);
  const done = (m: string) => { setMsg(m); load(); onChanged(); };

  if (error) return <Alert severity="warning">{error}</Alert>;
  if (!q) return <Typography color="text.secondary">Loading the review queue...</Typography>;
  return (
    <Box sx={{ maxWidth: 1200 }}>
      <Typography variant="h5" sx={{ fontWeight: 700 }}>COE Review Queue</Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>Everything waiting on the Genie COE review team. Only COE members can see this page.</Typography>
      {msg && <Alert severity="success" sx={{ mb: 2 }} onClose={() => setMsg("")}>{msg}</Alert>}
      <Section title="Gate reviews waiting for a decision" count={q.pending_reviews.length}
        help="A team submitted a COE gate. Confirm the checklist, then approve or request changes. Approving Go Live puts the agent In Production.">
        {q.pending_reviews.map((r) => <ReviewCard key={r.review_id} r={r} onDone={done} />)}
      </Section>
      <Section title="New requests to triage" count={q.new_demands.length}
        help="Approve a request to move it to Ready to Implement, or defer it with a reason.">
        {q.new_demands.map((a) => <TriageRow key={a.request_id} a={a} onDone={done} />)}
      </Section>
      <Section title="Needs a COE advisor" count={q.unassigned_advisor.length} help="Approved or in-flight agents with no COE advisor assigned yet. Open one and assign an advisor in the Team panel.">
        <Paper>
          {q.unassigned_advisor.map((a) => (
            <Box key={a.request_id} sx={{ display: "flex", gap: 2, p: 1.5, borderBottom: `1px solid ${colors.line}` }}>
              <RouterLink to={`/agents/${a.request_id}`} style={{ color: colors.navy, fontWeight: 700, flex: 1 }}>{a.agent_name}</RouterLink>
              <Typography variant="body2" color="text.secondary">{a.portfolio_status} · PM {a.pm_name || "TBD"}</Typography>
            </Box>
          ))}
        </Paper>
      </Section>
      <Section title="At risk or delayed" count={q.needs_attention.length} help="In-flight agents with overdue steps. Decide whether to keep or re-baseline the target date.">
        <Paper>
          {q.needs_attention.map((a) => (
            <Box key={a.request_id} sx={{ display: "flex", gap: 2, p: 1.5, alignItems: "center", borderBottom: `1px solid ${colors.line}` }}>
              <RouterLink to={`/agents/${a.request_id}`} style={{ color: colors.navy, fontWeight: 700, minWidth: 260 }}>{a.agent_name}</RouterLink>
              <HealthChip health={a.progress?.health} />
              <Typography variant="body2" color="text.secondary" sx={{ flex: 1 }}>Overdue: {a.progress?.overdue_step_names.join(", ")}</Typography>
            </Box>
          ))}
        </Paper>
      </Section>
    </Box>
  );
}
