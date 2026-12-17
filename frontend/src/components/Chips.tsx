import { Box, Chip, LinearProgress, Typography } from "@mui/material";
import { colors } from "../theme";
import type { Health } from "../types";

const healthColor: Record<Health, string> = { "On Track": colors.green, "At Risk": colors.amber, Delayed: colors.red };

export function HealthChip({ health }: { health?: Health | null }) {
  if (!health) return <Typography variant="body2" color="text.secondary">n/a</Typography>;
  return (
    <Chip size="small" label={health}
      sx={{ bgcolor: healthColor[health] + "1A", color: healthColor[health], fontWeight: 700, border: `1px solid ${healthColor[health]}55` }} />
  );
}

const statusColor: Record<string, string> = {
  "New Demand": colors.gray,
  "Ready to Implement": "#2272B4",
  Implementation: colors.navy,
  Pilot: colors.lava,
  "In Production": colors.green,
  Deferred: "#8A9BA3",
};

export function StatusChip({ status }: { status: string }) {
  const c = statusColor[status] || colors.gray;
  return <Chip size="small" label={status} sx={{ bgcolor: c, color: "#fff", fontWeight: 600 }} />;
}

export function ProgressBar({ value }: { value: number }) {
  return (
    <Box sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 110 }}>
      <LinearProgress variant="determinate" value={value}
        sx={{ flex: 1, height: 8, borderRadius: 4, bgcolor: colors.oatMedium, "& .MuiLinearProgress-bar": { bgcolor: colors.lava } }} />
      <Typography variant="body2" sx={{ minWidth: 34 }}>{value}%</Typography>
    </Box>
  );
}
