import { useState, type FormEvent } from "react";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import CircularProgress from "@mui/material/CircularProgress";
import Divider from "@mui/material/Divider";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";

import {
  LONDON_REFERENCE_POLICY,
  type PolicyRequest,
} from "../../api/contracts";
import LocationAutocomplete from "./LocationAutocomplete";
import {
  draftFromPolicy,
  toPolicyRequest,
  validateDraft,
  type PolicyDraft,
} from "./policyDraft";

interface Props {
  draft: PolicyDraft;
  onDraftChange: (draft: PolicyDraft) => void;
  onRun: (policy: PolicyRequest) => void;
  running: boolean;
  onCancel: () => void;
}

export default function PolicyForm({
  draft,
  onDraftChange,
  onRun,
  running,
  onCancel,
}: Props) {
  const [locationText, setLocationText] = useState(draft.location?.name ?? "");
  const [showErrors, setShowErrors] = useState(false);
  const errors = showErrors ? validateDraft(draft) : {};

  function submit(event: FormEvent) {
    event.preventDefault();
    setShowErrors(true);
    const policy = toPolicyRequest(draft);
    if (policy) onRun(policy);
  }

  const fields = [
    { name: "threshold", label: "Daily threshold (mm)" },
    { name: "payout", label: "Binary payout (GBP)" },
    { name: "annualLimit", label: "Annual coverage limit (GBP)" },
  ] as const;

  return (
    <Paper
      component="aside"
      variant="outlined"
      aria-label="Policy configuration"
      sx={{
        p: 2,
        position: { lg: "sticky" },
        top: { lg: 68 },
        maxHeight: { lg: "calc(100dvh - 84px)" },
        overflowY: { lg: "auto" },
      }}
    >
      <Box component="form" onSubmit={submit} noValidate>
        <Stack spacing={2}>
          <Typography component="h2" variant="h6">
            Policy configuration
          </Typography>
          <LocationAutocomplete
            location={draft.location}
            text={locationText}
            error={errors.location}
            onChange={(location, text) => {
              setLocationText(text);
              onDraftChange({ ...draft, location });
            }}
          />
          <Stack direction="row" spacing={1}>
            {(
              [
                ["startYear", "Start year"],
                ["endYear", "End year"],
              ] as const
            ).map(([name, label]) => (
              <TextField
                key={name}
                label={label}
                size="small"
                value={draft[name]}
                onChange={(event) =>
                  onDraftChange({ ...draft, [name]: event.target.value })
                }
                error={Boolean(errors[name])}
                helperText={errors[name]}
                slotProps={{
                  htmlInput: { inputMode: "numeric", maxLength: 4 },
                }}
                fullWidth
              />
            ))}
          </Stack>
          <Divider />
          <Box>
            <Typography variant="caption" color="text.secondary">
              Trigger variable and comparison
            </Typography>
            <Typography variant="body2">
              {"Daily precipitation \u00b7 Greater than"}
            </Typography>
          </Box>
          {fields.map(({ name, label }) => (
            <TextField
              key={name}
              label={label}
              size="small"
              value={draft[name]}
              onChange={(event) =>
                onDraftChange({ ...draft, [name]: event.target.value })
              }
              error={Boolean(errors[name])}
              helperText={errors[name]}
              slotProps={{ htmlInput: { inputMode: "decimal" } }}
            />
          ))}
          <Button type="submit" variant="contained" disabled={running}>
            {running ? (
              <>
                <CircularProgress color="inherit" size={15} sx={{ mr: 1 }} />
                {"Running backtest\u2026"}
              </>
            ) : (
              "Run backtest"
            )}
          </Button>
          {running && (
            <Button onClick={onCancel} color="inherit">
              Cancel
            </Button>
          )}
          <Button
            variant="text"
            size="small"
            onClick={() => {
              const preset = draftFromPolicy(LONDON_REFERENCE_POLICY);
              setLocationText(LONDON_REFERENCE_POLICY.location.name);
              setShowErrors(false);
              onDraftChange(preset);
            }}
          >
            Load London preset
          </Button>
        </Stack>
      </Box>
    </Paper>
  );
}
