import { Box, IconButton, Tooltip, Typography } from "@mui/material";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { findTerm, useApp } from "../context";
import { colors } from "../theme";

/** Small (i) icon that explains a term from the glossary on hover or tap. */
export default function InfoTip({ termKey, title }: { termKey?: string; title?: string }) {
  const { glossary } = useApp();
  const t = findTerm(glossary, termKey);
  if (!t) return null;
  const label = glossary.detail_labels[t.category] || "More";
  return (
    <Tooltip arrow enterTouchDelay={0} placement="top"
      title={
        <Box sx={{ p: 0.5, maxWidth: 320 }}>
          <Typography sx={{ fontWeight: 700, fontSize: 13 }}>{title || t.term}</Typography>
          <Typography sx={{ fontSize: 12.5, mt: 0.5 }}>{t.definition}</Typography>
          {t.details && <Typography sx={{ fontSize: 12.5, mt: 0.75 }}><b>{label}:</b> {t.details}</Typography>}
        </Box>
      }
      slotProps={{ tooltip: { sx: { bgcolor: colors.navyDark } }, arrow: { sx: { color: colors.navyDark } } }}>
      <IconButton size="small" sx={{ p: 0.25, ml: 0.25, color: colors.gray, verticalAlign: "middle" }}
        aria-label={`What is ${t.term}?`} onClick={(e) => e.stopPropagation()}>
        <InfoOutlinedIcon sx={{ fontSize: 16 }} />
      </IconButton>
    </Tooltip>
  );
}
