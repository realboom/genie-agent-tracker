import { useEffect, useState } from "react";
import { Alert, Box, Button, Paper, Typography } from "@mui/material";
import ContentCopyIcon from "@mui/icons-material/ContentCopy";
import OpenInNewIcon from "@mui/icons-material/OpenInNew";
import { api } from "../api";

export default function WeeklyUpdate() {
  const [html, setHtml] = useState("");
  const [error, setError] = useState("");
  const [copied, setCopied] = useState("");

  useEffect(() => { api<string>("/api/weekly.html").then(setHtml).catch((e) => setError(e.message)); }, []);

  const copy = async () => {
    try {
      const text = new DOMParser().parseFromString(html, "text/html").body.innerText;
      await navigator.clipboard.write([new ClipboardItem({
        "text/html": new Blob([html], { type: "text/html" }),
        "text/plain": new Blob([text], { type: "text/plain" }),
      })]);
      setCopied("Copied. Paste it into an email and the formatting comes with it.");
    } catch {
      setCopied("Your browser blocked clipboard access. Use Open in new tab, then select all and copy.");
    }
  };

  return (
    <Box sx={{ maxWidth: 1000 }}>
      <Box sx={{ display: "flex", alignItems: "center", mb: 2, gap: 1 }}>
        <Box sx={{ flex: 1 }}>
          <Typography variant="h5" sx={{ fontWeight: 700 }}>Weekly Update</Typography>
          <Typography color="text.secondary">Generated live from the tracker. Copy it into the weekly status email.</Typography>
        </Box>
        <Button variant="contained" color="secondary" startIcon={<ContentCopyIcon />} onClick={copy} disabled={!html}>Copy for email</Button>
        <Button variant="outlined" startIcon={<OpenInNewIcon />} onClick={() => {
          const win = window.open("", "_blank"); if (win) { win.document.write(html); win.document.close(); }
        }} disabled={!html}>Open in new tab</Button>
      </Box>
      {copied && <Alert severity="info" sx={{ mb: 2 }} onClose={() => setCopied("")}>{copied}</Alert>}
      {error && <Alert severity="error">{error}</Alert>}
      {/* Server-rendered HTML; every value is escaped on the server. */}
      <Paper sx={{ p: 3 }}><div dangerouslySetInnerHTML={{ __html: html }} /></Paper>
    </Box>
  );
}
