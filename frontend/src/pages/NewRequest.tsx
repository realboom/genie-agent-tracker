import Grid from "@mui/material/Grid2";
import { useState } from "react";
import { Alert, Box, Button, Chip, Paper, Typography } from "@mui/material";
import { useNavigate } from "react-router-dom";
import { api, ApiError, send } from "../api";
import FieldInput from "../components/FieldInput";
import { colors } from "../theme";
import type { Agent, Config, Me } from "../types";

const wide = (t: string) => t === "longtext";

export default function NewRequest({ config }: { config: Config; me: Me }) {
  const [values, setValues] = useState<Record<string, any>>({ internal_only: true });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState("");
  const [saving, setSaving] = useState(false);
  const nav = useNavigate();

  const set = (k: string, v: any) => { setValues((p) => ({ ...p, [k]: v })); setErrors((e) => { const n = { ...e }; delete n[k]; return n; }); };

  const submit = async () => {
    setSaving(true); setMsg("");
    const payload: Record<string, any> = {};
    for (const [k, v] of Object.entries(values)) if (v !== "" && v !== null && v !== undefined) payload[k] = v;
    try {
      const a = await api<Agent>("/api/agents", send("POST", payload));
      nav(`/agents/${a.request_id}`);
    } catch (e) {
      const err = e as ApiError;
      setErrors(err.errors || {}); setMsg(err.message);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } finally { setSaving(false); }
  };

  return (
    <Box sx={{ maxWidth: 1000 }}>
      <Typography variant="h5" sx={{ fontWeight: 700 }}>New Genie Agent Request</Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>
        Tell the Genie COE what you need. Required fields are marked with *. A request can't be submitted without a named business owner who commits to the work.
      </Typography>
      {msg && <Alert severity="error" sx={{ mb: 2 }}>{msg}{Object.keys(errors).length > 0 && ` (${Object.keys(errors).length} field${Object.keys(errors).length > 1 ? "s" : ""})`}</Alert>}
      {config.sections.map((s, i) => (
        <Paper key={s.id} sx={{ p: 2.5, mb: 2, borderLeft: s.hard_gate ? `4px solid ${colors.lava}` : undefined }}>
          <Box sx={{ display: "flex", alignItems: "center", gap: 1, mb: 1.5 }}>
            <Typography sx={{ fontWeight: 700, color: colors.navy }}>{i + 1}. {s.title}</Typography>
            <Chip size="small" label={`Filled by ${s.filled_by}`} sx={{ bgcolor: colors.oatMedium }} />
            {s.hard_gate && <Chip size="small" label="Required to submit" sx={{ bgcolor: colors.lava, color: "#fff" }} />}
          </Box>
          {s.id === "data" && (
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
              Optional at intake. The Genie Agent builder fills these in during discovery.
            </Typography>
          )}
          <Grid container spacing={2}>
            {s.fields.map((f) => (
              <Grid key={f.key} size={{ xs: 12, md: wide(f.type) ? 12 : 6 }}>
                <FieldInput field={f} value={values[f.key]} error={errors[f.key]} onChange={(v) => set(f.key, v)} />
                {f.min_lines && (
                  <Typography variant="caption" color="text.secondary">
                    {String(values[f.key] || "").split("\n").filter((l) => l.trim()).length} of {config.min_questions} questions
                  </Typography>
                )}
              </Grid>
            ))}
          </Grid>
        </Paper>
      ))}
      <Box sx={{ display: "flex", gap: 2, mb: 6 }}>
        <Button variant="contained" color="secondary" size="large" onClick={submit} disabled={saving}>
          {saving ? "Submitting..." : "Submit request"}
        </Button>
        <Button onClick={() => nav("/")}>Cancel</Button>
      </Box>
    </Box>
  );
}
