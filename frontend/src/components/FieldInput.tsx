import { Checkbox, FormControlLabel, FormHelperText, MenuItem, TextField, Box } from "@mui/material";
import type { Field } from "../types";

interface Props {
  field: Field;
  value: any;
  error?: string;
  disabled?: boolean;
  onChange: (v: any) => void;
}

export default function FieldInput({ field, value, error, disabled, onChange }: Props) {
  const label = field.label + (field.required ? " *" : "");
  if (field.type === "bool") {
    return (
      <Box>
        <FormControlLabel disabled={disabled} label={label}
          control={<Checkbox checked={value === true} onChange={(e) => onChange(e.target.checked)} />} />
        <FormHelperText error={!!error} sx={{ mt: -0.5, ml: 4 }}>{error || field.description}</FormHelperText>
      </Box>
    );
  }
  const common = {
    fullWidth: true, size: "small" as const, label, disabled, error: !!error,
    helperText: error || field.description, value: value ?? "",
  };
  if (field.type === "select") {
    return (
      <TextField select {...common} onChange={(e) => onChange(e.target.value)}>
        {(field.options || []).map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
      </TextField>
    );
  }
  if (field.type === "date") {
    return <TextField type="date" {...common} slotProps={{ inputLabel: { shrink: true } }}
      value={value ? String(value).slice(0, 10) : ""} onChange={(e) => onChange(e.target.value || null)} />;
  }
  if (field.type === "int") {
    return <TextField type="number" {...common} slotProps={{ htmlInput: { min: 0 } }}
      onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))} />;
  }
  return <TextField {...common} type={field.type === "email" ? "email" : "text"}
    multiline={field.type === "longtext"} minRows={field.min_lines ? 6 : field.type === "longtext" ? 2 : undefined}
    onChange={(e) => onChange(e.target.value)} />;
}
