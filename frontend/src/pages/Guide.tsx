import { useMemo, useState } from "react";
import { Alert, Box, Button, Chip, Paper, TextField, Typography } from "@mui/material";
import EditIcon from "@mui/icons-material/Edit";
import { api, ApiError, send } from "../api";
import { stepTerm, useApp } from "../context";
import { colors } from "../theme";
import type { StepDef, Term } from "../types";

const ORDER = ["Roles", "Portfolio statuses", "Health", "Lifecycle steps", "Other terms"];
const INTRO: Record<string, string> = {
  Roles: "Who's involved in a Genie Agent and what each person is responsible for.",
  "Portfolio statuses": "Where a request sits in the overall portfolio, and what has to be true for it to be there.",
  Health: "How the tracker flags in-flight agents that are slipping.",
  "Lifecycle steps": "The steps every Genie Agent moves through, in order. COE gates complete only through an approved COE review.",
  "Other terms": "Other words you'll see around the tracker.",
};

function TermCard({ t, step, label, canEdit, onSaved }: {
  t: Term; step?: StepDef; label: string; canEdit: boolean; onSaved: () => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState({ term: step?.step_name || t.term, definition: step?.description || t.definition, details: t.details || "" });
  const [err, setErr] = useState("");
  const save = async () => {
    try {
      if (step) {
        await api(`/api/steps/${step.step_id}`, send("PATCH", { step_name: draft.term, description: draft.definition }));
        await api(`/api/glossary/${t.term_key}`, send("PATCH", { term: draft.term, details: draft.details }));
      } else {
        await api(`/api/glossary/${t.term_key}`, send("PATCH", draft));
      }
      setEditing(false); setErr(""); await onSaved();
    } catch (e) { setErr((e as ApiError).message); }
  };
  const name = step?.step_name || t.term;
  const definition = step?.description || t.definition;
  return (
    <Paper sx={{ p: 2, display: "flex", flexDirection: "column", gap: 0.75 }}>
      {editing ? (
        <>
          <TextField size="small" label={step ? "Step name" : "Term"} value={draft.term} onChange={(e) => setDraft({ ...draft, term: e.target.value })} />
          <TextField size="small" label={step ? "What happens" : "Definition"} multiline minRows={2} value={draft.definition}
            onChange={(e) => setDraft({ ...draft, definition: e.target.value })} />
          <TextField size="small" label={label} multiline minRows={2} value={draft.details} onChange={(e) => setDraft({ ...draft, details: e.target.value })} />
          {err && <Alert severity="error">{err}</Alert>}
          <Box sx={{ display: "flex", gap: 1 }}>
            <Button size="small" variant="contained" color="secondary" onClick={save}>Save</Button>
            <Button size="small" onClick={() => setEditing(false)}>Cancel</Button>
          </Box>
        </>
      ) : (
        <>
          <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
            {step && <Chip size="small" label={step.step_order} sx={{ bgcolor: colors.navy, color: "#fff", height: 20, minWidth: 28 }} />}
            <Typography sx={{ fontWeight: 700, color: colors.navy, flex: 1 }}>{name}</Typography>
            {step?.is_coe_gate && <Chip size="small" label="COE gate" sx={{ bgcolor: colors.lava, color: "#fff", height: 20 }} />}
            {canEdit && <Button size="small" startIcon={<EditIcon />} onClick={() => setEditing(true)}>Edit</Button>}
          </Box>
          <Typography variant="body2">{definition}</Typography>
          {t.details && (
            <Typography variant="body2" color="text.secondary"><b style={{ color: colors.navyDark }}>{label}:</b> {t.details}</Typography>
          )}
        </>
      )}
    </Paper>
  );
}

export default function Guide() {
  const { me, glossary, config, reloadGlossary, reloadConfig } = useApp();
  const [cat, setCat] = useState("Roles");
  const isCoe = me.role === "coe";
  const byCat = useMemo(() => {
    const m: Record<string, Term[]> = {};
    glossary.terms.forEach((t) => { (m[t.category] ||= []).push(t); });
    return m;
  }, [glossary]);
  const stepByTerm = Object.fromEntries(config.steps.map((s) => [stepTerm(s.step_key), s]));
  const reload = async () => { await Promise.all([reloadGlossary(), reloadConfig()]); };
  const terms = (byCat[cat] || []).slice().sort((a, b) =>
    cat === "Lifecycle steps" ? (stepByTerm[a.term_key]?.step_order ?? 0) - (stepByTerm[b.term_key]?.step_order ?? 0) : a.sort_order - b.sort_order);

  return (
    <Box sx={{ maxWidth: 1100 }}>
      <Typography variant="h5" sx={{ fontWeight: 700 }}>Guide</Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>
        What every role, status, and step in the tracker means. Look for the small info icon next to these words anywhere in the app.
        {isCoe && " As a Genie COE member, you can edit the wording here."}
      </Typography>
      <Box sx={{ display: "flex", gap: 1, mb: 2, flexWrap: "wrap" }}>
        {ORDER.filter((c) => byCat[c]).map((c) => (
          <Chip key={c} label={`${c} (${byCat[c].length})`} onClick={() => setCat(c)}
            sx={{ fontWeight: 600, bgcolor: cat === c ? colors.navy : "#fff", color: cat === c ? "#fff" : colors.navy, border: `1px solid ${colors.line}` }} />
        ))}
      </Box>
      <Typography sx={{ mb: 1.5, color: colors.gray }}>{INTRO[cat]}</Typography>
      <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 1.5 }}>
        {terms.map((t) => (
          <TermCard key={t.term_key} t={t} step={stepByTerm[t.term_key]} label={glossary.detail_labels[t.category] || "More"}
            canEdit={isCoe} onSaved={reload} />
        ))}
      </Box>
    </Box>
  );
}
