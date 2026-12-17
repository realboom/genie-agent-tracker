import Grid from "@mui/material/Grid2";
import { useCallback, useEffect, useState } from "react";
import {
  Alert, Box, Button, Chip, MenuItem, Paper, TextField, Tooltip, Typography,
} from "@mui/material";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import EditIcon from "@mui/icons-material/Edit";
import ExpandLessIcon from "@mui/icons-material/ExpandLess";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import { Link as RouterLink, useParams } from "react-router-dom";
import { api, ApiError, send } from "../api";
import { HealthChip, ProgressBar, StatusChip } from "../components/Chips";
import FieldInput from "../components/FieldInput";
import InfoTip from "../components/InfoTip";
import { FIELD_TERM, HEALTH_TERM, STATUS_TERM, stepTerm } from "../context";
import { colors } from "../theme";
import type { AgentDetail, Config, Field, Me, Review, Step } from "../types";

const fmtDate = (d?: string | null) => (d ? new Date(String(d).slice(0, 10) + "T00:00:00").toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) : "");
const today = () => new Date().toISOString().slice(0, 10);

function Section({ title, children, action, collapsible, forceOpen }: {
  title: string; children: React.ReactNode; action?: React.ReactNode; collapsible?: boolean; forceOpen?: boolean;
}) {
  const [open, setOpen] = useState(!collapsible);
  const shown = open || forceOpen;
  return (
    <Paper sx={{ px: 2.5, py: collapsible && !shown ? 1 : 2, mb: collapsible ? 1 : 2 }}>
      <Box sx={{ display: "flex", alignItems: "center", mb: shown ? 1.5 : 0 }}>
        <Box onClick={() => collapsible && setOpen(!open)} sx={{ display: "flex", alignItems: "center", flex: 1, cursor: collapsible ? "pointer" : "default" }}>
          <Typography variant="overline" sx={{ color: colors.lava, fontWeight: 700, flex: 1, lineHeight: 1.5 }}>{title}</Typography>
          {collapsible && !forceOpen && (shown ? <ExpandLessIcon fontSize="small" /> : <ExpandMoreIcon fontSize="small" />)}
        </Box>
        {shown && action}
      </Box>
      {shown && children}
    </Paper>
  );
}

function StepRow({ step, canEdit, statuses, onSave, isCurrent, pending, lastReview, onSubmitReview }: {
  step: Step; canEdit: boolean; isCoe: boolean; statuses: string[]; isCurrent: boolean;
  onSave: (sid: number, changes: Record<string, any>) => Promise<void>;
  pending: boolean; lastReview?: Review; onSubmitReview: (sid: number, note: string) => Promise<void>;
}) {
  const [reviewNote, setReviewNote] = useState("");
  const [owner, setOwner] = useState(step.owner || "");
  const [notes, setNotes] = useState(step.notes || "");
  useEffect(() => { setOwner(step.owner || ""); setNotes(step.notes || ""); }, [step.owner, step.notes]);
  const done = step.status === "Complete";
  const overdue = !done && !!step.due_date && String(step.due_date).slice(0, 10) < today();
  const gate = step.is_coe_gate;
  const [open, setOpen] = useState(isCurrent || overdue || pending);

  return (
    <Box sx={{ display: "flex", gap: 2, px: 1.5, py: 1, mb: 0.75, borderRadius: 2, bgcolor: done ? "#00A9720D" : colors.oat,
      border: `1px solid ${overdue ? colors.red : isCurrent ? colors.navy : colors.line}` }}>
      <Box sx={{ width: 30, pt: 0.5, textAlign: "center" }}>
        {done ? <CheckCircleIcon sx={{ color: colors.green }} /> : (
          <Box sx={{ width: 26, height: 26, borderRadius: "50%", bgcolor: step.status === "Draft" ? colors.line : colors.navy,
            color: "#fff", fontSize: 13, fontWeight: 700, display: "flex", alignItems: "center", justifyContent: "center" }}>{step.step_order}</Box>
        )}
      </Box>
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Box onClick={() => setOpen(!open)} sx={{ display: "flex", alignItems: "center", gap: 1, flexWrap: "wrap", cursor: "pointer" }}>
          <Typography sx={{ fontWeight: 700 }}>{step.step_name}<InfoTip termKey={stepTerm(step.step_key)} title={step.step_name} /></Typography>
          {isCurrent && <Chip size="small" label="Current step" sx={{ bgcolor: colors.navy, color: "#fff", height: 20 }} />}
          {gate && <Chip size="small" label="COE gate" sx={{ bgcolor: colors.lava, color: "#fff", height: 20 }} />}
          {pending && <Chip size="small" label="Waiting for COE review" sx={{ bgcolor: colors.amber, color: "#fff", height: 20 }} />}
          {overdue && <Chip size="small" label={`Overdue since ${fmtDate(step.due_date)}`} sx={{ bgcolor: colors.red, color: "#fff", height: 20 }} />}
          <Box sx={{ flex: 1 }} />
          {!open && (
            <Typography variant="body2" color="text.secondary">
              {done ? `Completed ${fmtDate(step.completed_date)}` : step.status}
              {step.owner ? ` · ${step.owner}` : ""}{!done && step.due_date ? ` · Due ${fmtDate(step.due_date)}` : ""}
            </Typography>
          )}
          {open ? <ExpandLessIcon fontSize="small" /> : <ExpandMoreIcon fontSize="small" />}
        </Box>
        {open && <>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>{step.description}</Typography>
        <Grid container spacing={1.5} sx={{ pb: 0.5 }}>
          <Grid size={{ xs: 12, sm: 4 }}>
            <TextField select fullWidth size="small" label="Status" value={step.status} disabled={!canEdit}
              onChange={(e) => onSave(step.step_id, { status: e.target.value })}>
              {statuses.map((s) => (
                <MenuItem key={s} value={s} disabled={s === "Complete" && gate && !done}>
                  {s}{s === "Complete" && gate && !done ? " (approved in COE review)" : ""}
                </MenuItem>
              ))}
            </TextField>
          </Grid>
          <Grid size={{ xs: 12, sm: 4 }}>
            <TextField fullWidth size="small" label="Owner" value={owner} disabled={!canEdit}
              onChange={(e) => setOwner(e.target.value)}
              onBlur={() => owner !== (step.owner || "") && onSave(step.step_id, { owner })} />
          </Grid>
          <Grid size={{ xs: 12, sm: 4 }}>
            <TextField fullWidth size="small" type="date" label="Due date" disabled={!canEdit}
              slotProps={{ inputLabel: { shrink: true } }} value={step.due_date ? String(step.due_date).slice(0, 10) : ""}
              onChange={(e) => onSave(step.step_id, { due_date: e.target.value || null })} />
          </Grid>
          <Grid size={12}>
            <TextField fullWidth size="small" label="Notes" value={notes} disabled={!canEdit} multiline minRows={1}
              onChange={(e) => setNotes(e.target.value)}
              onBlur={() => notes !== (step.notes || "") && onSave(step.step_id, { notes })} />
          </Grid>
          {gate && !done && lastReview?.decision === "Changes Requested" && !pending && (
            <Grid size={12}>
              <Alert severity="warning">COE requested changes ({lastReview.decided_by}): {lastReview.decision_comment}</Alert>
            </Grid>
          )}
          {gate && !done && canEdit && !pending && (
            <Grid size={12}>
              <Box sx={{ display: "flex", gap: 1, alignItems: "center" }}>
                <TextField size="small" fullWidth label="Note for the COE reviewers (optional)" value={reviewNote} onChange={(e) => setReviewNote(e.target.value)} />
                <Button variant="contained" color="secondary" sx={{ whiteSpace: "nowrap" }}
                  onClick={async () => { await onSubmitReview(step.step_id, reviewNote); setReviewNote(""); }}>Submit for COE review</Button>
              </Box>
            </Grid>
          )}
          {gate && pending && (
            <Grid size={12}><Alert severity="info">Submitted for COE review. A Genie COE member will approve it or request changes from the Review Queue.</Alert></Grid>
          )}
        </Grid>
        </>}
      </Box>
    </Box>
  );
}

function ReadValue({ field, value }: { field: Field; value: any }) {
  const tip = FIELD_TERM[field.key];
  let v: React.ReactNode = value;
  if (field.type === "bool") v = value === true ? "Yes" : value === false ? "No" : "";
  if (field.type === "date") v = fmtDate(value);
  return (
    <Box sx={{ mb: 1.5 }}>
      <Typography variant="caption" color="text.secondary">{field.label}{tip && <InfoTip termKey={tip} />}</Typography>
      <Typography sx={{ whiteSpace: "pre-wrap" }}>{v === "" || v === null || v === undefined ? <span style={{ color: colors.gray }}>Not provided</span> : v}</Typography>
    </Box>
  );
}

export default function AgentDetailPage({ config, me, onChanged }: { config: Config; me: Me; onChanged: () => void }) {
  const { rid } = useParams();
  const [d, setD] = useState<AgentDetail | null>(null);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState<{ sev: "error" | "success" | "warning"; text: string } | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState<Record<string, any>>({});
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [newStatus, setNewStatus] = useState("");
  const [note, setNote] = useState("");
  const isCoe = me.role === "coe";

  const load = useCallback(() => api<AgentDetail>(`/api/agents/${rid}`).then((x) => { setD(x); setNewStatus(x.agent.portfolio_status); }).catch((e) => setError(e.message)), [rid]);
  useEffect(() => { load(); }, [load]);

  const fail = (e: unknown) => {
    const err = e as ApiError;
    if (err.stale) setBanner({ sev: "warning", text: "Someone else changed this request while you were editing. Your view has been refreshed; please re-apply your change." });
    else setBanner({ sev: "error", text: err.message });
    if (err.errors) setFieldErrors(err.errors);
    if (err.stale) { setEditing(null); load(); }
  };

  const submitReview = async (sid: number, note: string) => {
    try {
      await api(`/api/agents/${rid}/steps/${sid}/review`, send("POST", { note: note || null }));
      setBanner({ sev: "success", text: "Submitted for COE review." }); await load(); onChanged();
    } catch (e) { fail(e); }
  };

  const saveStep = async (sid: number, changes: Record<string, any>) => {
    try { await api(`/api/agents/${rid}/steps/${sid}`, send("PATCH", changes)); setBanner(null); await load(); } catch (e) { fail(e); }
  };

  const startEdit = (key: string, fields: Field[]) => {
    const init: Record<string, any> = {};
    fields.forEach((f) => { init[f.key] = d!.agent[f.key]; });
    if (key === "roles") init.target_date = d!.agent.target_date;
    setDraft(init); setFieldErrors({}); setEditing(key);
  };

  const saveEdit = async () => {
    const changes: Record<string, any> = {};
    for (const [k, v] of Object.entries(draft)) if (v !== d!.agent[k]) changes[k] = v === "" ? null : v;
    if (Object.keys(changes).length === 0) { setEditing(null); return; }
    try {
      await api(`/api/agents/${rid}`, send("PATCH", changes, { "If-Match": d!.agent.updated_at }));
      setEditing(null); setBanner({ sev: "success", text: "Saved." }); await load();
    } catch (e) { fail(e); }
  };

  const saveStatus = async () => {
    try {
      await api(`/api/agents/${rid}/status`, send("POST", { status: newStatus, note: note || null }));
      setNote(""); setBanner({ sev: "success", text: `Status set to ${newStatus}.` }); await load(); onChanged();
    } catch (e) { fail(e); }
  };

  if (error) return <Typography color="error">{error}</Typography>;
  if (!d) return <Typography color="text.secondary">Loading...</Typography>;
  const a = d.agent;
  const p = a.progress;
  const inflight = ["Implementation", "Pilot"].includes(a.portfolio_status);
  const roleFields = config.role_fields.filter((f) => isCoe || !f.key.startsWith("coe_advisor"));
  const targetLocked = ["Implementation", "Pilot", "In Production"].includes(a.portfolio_status) && !isCoe;
  const targetField: Field = { key: "target_date", label: "Target go-live date", type: "date", required: false,
    description: targetLocked ? "Locked: once implementation starts, only the Genie COE can re-baseline this date." : "Target date agreed with the COE." };
  const pendingSteps = new Set(d.reviews.filter((r) => r.decision === "Pending").map((r) => r.step_id));
  const lastReview = (sid: number) => [...d.reviews].reverse().find((r) => r.step_id === sid);

  const editButtons = (key: string, fields: Field[]) => !d.can_edit ? null : editing === key ? (
    <Box sx={{ display: "flex", gap: 1 }}>
      <Button size="small" variant="contained" color="secondary" onClick={saveEdit}>Save</Button>
      <Button size="small" onClick={() => { setEditing(null); setFieldErrors({}); }}>Cancel</Button>
    </Box>
  ) : <Button size="small" startIcon={<EditIcon />} onClick={() => startEdit(key, fields)} disabled={editing !== null}>Edit</Button>;

  return (
    <Box>
      <Button component={RouterLink} to="/" startIcon={<ArrowBackIcon />} sx={{ mb: 1 }}>Portfolio</Button>
      <Paper sx={{ p: 2.5, mb: 2, borderTop: `4px solid ${colors.lava}` }}>
        <Box sx={{ display: "flex", alignItems: "flex-start", gap: 2, flexWrap: "wrap" }}>
          <Box sx={{ flex: 1, minWidth: 280 }}>
            <Typography variant="body2" color="text.secondary">{a.request_id} · {a.business_area}</Typography>
            <Typography variant="h5" sx={{ fontWeight: 700 }}>{a.agent_name}</Typography>
            <Box sx={{ display: "flex", gap: 1, mt: 1, alignItems: "center", flexWrap: "wrap" }}>
              <StatusChip status={a.portfolio_status} /><InfoTip termKey={STATUS_TERM[a.portfolio_status]} />
              {inflight && <><HealthChip health={p?.health} /><InfoTip termKey={p ? HEALTH_TERM[p.health] : undefined} /></>}
              {a.contains_phi && <Chip size="small" label="Contains PHI" variant="outlined" />}
            </Box>
          </Box>
          <Box sx={{ minWidth: 260 }}>
            {p && <ProgressBar value={p.percent_complete} />}
            <Typography variant="body2" sx={{ mt: 0.5 }}>
              {p?.current_step_name ? <>Current step: <b>{p.current_step_name}</b></> : "All lifecycle steps complete"}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Target: {fmtDate(a.target_date) || "Not set"}{a.go_live_date ? ` · Live ${fmtDate(a.go_live_date)}` : ""}
            </Typography>
          </Box>
        </Box>
        {a.status_note && <Alert severity="info" sx={{ mt: 2 }}>{a.status_note}</Alert>}
        {!d.can_edit && <Alert severity="warning" sx={{ mt: 2 }}>View only. The requester, PM, business owner, COE advisor, and Genie COE can edit this request.</Alert>}
      </Paper>
      {banner && <Alert severity={banner.sev} sx={{ mb: 2 }} onClose={() => setBanner(null)}>{banner.text}</Alert>}

      <Grid container spacing={2}>
        <Grid size={{ xs: 12, lg: 8 }}>
          <Section title={`Lifecycle · ${p?.completed_steps ?? 0} of ${p?.total_steps ?? 0} steps complete`}>
            {d.steps.map((s) => <StepRow key={s.step_id} step={s} pending={pendingSteps.has(s.step_id)} lastReview={lastReview(s.step_id)} onSubmitReview={submitReview} isCurrent={p?.current_step_id === s.step_id} canEdit={d.can_edit} isCoe={isCoe} statuses={config.step_statuses} onSave={saveStep} />)}
          </Section>

          <Typography variant="overline" sx={{ color: colors.gray, fontWeight: 700, display: "block", mt: 1, mb: 0.5 }}>Intake form (click a section to open it)</Typography>
          {config.sections.map((s) => (
            <Section key={s.id} title={s.title} action={editButtons(s.id, s.fields)} collapsible forceOpen={editing === s.id}>
              <Grid container spacing={2}>
                {s.fields.map((f) => (
                  <Grid key={f.key} size={{ xs: 12, md: f.type === "longtext" ? 12 : 6 }}>
                    {editing === s.id
                      ? <FieldInput field={f} value={draft[f.key]} error={fieldErrors[f.key]} onChange={(v) => setDraft((x) => ({ ...x, [f.key]: v }))} />
                      : <ReadValue field={f} value={a[f.key]} />}
                  </Grid>
                ))}
              </Grid>
            </Section>
          ))}
        </Grid>

        <Grid size={{ xs: 12, lg: 4 }}>
          {isCoe && (
            <Section title="COE actions">
              <TextField select fullWidth size="small" label="Portfolio status" value={newStatus} onChange={(e) => setNewStatus(e.target.value)} sx={{ mb: 1.5 }}>
                {config.portfolio_statuses.map((s) => <MenuItem key={s} value={s}>{s}</MenuItem>)}
              </TextField>
              <TextField fullWidth size="small" label="Status note (optional)" value={note} onChange={(e) => setNote(e.target.value)} multiline minRows={2} sx={{ mb: 1.5 }}
                placeholder="Example: Approved by COE review board on 11/4" />
              {newStatus === "Deferred" && !note.trim() && <Typography variant="caption" color="error" sx={{ display: "block", mb: 1 }}>Add a reason to defer this request.</Typography>}
              <Button variant="contained" color="secondary" fullWidth onClick={saveStatus}
                disabled={(newStatus === a.portfolio_status && !note) || (newStatus === "Deferred" && !note.trim())}>Update status</Button>
            </Section>
          )}

          <Section title={`COE reviews (${d.reviews.length})`}>
            {d.reviews.length === 0 && <Typography variant="body2" color="text.secondary">No gate reviews yet. The team submits each COE gate from the lifecycle.</Typography>}
            {[...d.reviews].reverse().map((r) => (
              <Box key={r.review_id} sx={{ mb: 1.25, pb: 1.25, borderBottom: `1px solid ${colors.line}` }}>
                <Box sx={{ display: "flex", gap: 1, alignItems: "center" }}>
                  <Chip size="small" label={r.decision} sx={{ height: 20, color: "#fff", bgcolor: r.decision === "Approved" ? colors.green : r.decision === "Pending" ? colors.amber : colors.red }} />
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>{r.step_name}</Typography>
                </Box>
                <Typography variant="caption" color="text.secondary">
                  Submitted by {r.submitted_by}{r.decided_by ? ` · decided by ${r.decided_by}` : ""}
                </Typography>
                {r.decision_comment && <Typography variant="body2">{r.decision_comment}</Typography>}
              </Box>
            ))}
          </Section>

          <Section title="Team" action={editButtons("roles", roleFields)}>
            {(editing === "roles" ? [...roleFields, targetField] : config.role_fields).map((f) => editing === "roles"
              ? <Box key={f.key} sx={{ mb: 1.5 }}><FieldInput field={f} value={draft[f.key]} error={fieldErrors[f.key]}
                  disabled={f.key === "target_date" && targetLocked} onChange={(v) => setDraft((x) => ({ ...x, [f.key]: v }))} /></Box>
              : <ReadValue key={f.key} field={f} value={a[f.key]} />)}
            {editing !== "roles" && <ReadValue field={targetField} value={a.target_date} />}
            {editing !== "roles" && !isCoe && <Typography variant="caption" color="text.secondary">The Genie COE assigns the COE advisor.</Typography>}
          </Section>

          <Section title="Activity">
            {d.activity.slice(0, 25).map((e) => {
              let det: Record<string, any> = {};
              try { det = JSON.parse(e.details || "{}"); } catch { /* ignore */ }
              const summary = e.action === "status_changed" ? `Status: ${det.from} → ${det.to}${det.note ? ` (${det.note})` : ""}`
                : e.action === "step_updated" ? `${det.step}: ${Object.entries(det).filter(([k]) => k !== "step").map(([k, v]) => `${k.replace("_", " ")} ${v ?? "cleared"}`).join(", ")}`
                : e.action === "submitted" ? "Request submitted"
                : e.action === "review_submitted" ? `Submitted ${det.step} for COE review`
                : e.action === "review_decided" ? `COE ${det.decision === "Approved" ? "approved" : "requested changes on"} ${det.step}${det.comment ? `: ${det.comment}` : ""}`
                : e.action === "rebaselined" ? `Target date re-baselined from ${det.from ?? "not set"} to ${det.to}`
                : `Updated ${Object.keys(det).map((k) => k.replace(/_/g, " ")).join(", ")}`;
              return (
                <Box key={e.event_id} sx={{ mb: 1.25, pb: 1.25, borderBottom: `1px solid ${colors.line}` }}>
                  <Tooltip title={e.event_ts}><Typography variant="caption" color="text.secondary">{new Date(e.event_ts.replace(" ", "T") + "Z").toLocaleString()} · {e.actor}</Typography></Tooltip>
                  <Typography variant="body2">{summary}</Typography>
                </Box>
              );
            })}
          </Section>
        </Grid>
      </Grid>
    </Box>
  );
}
