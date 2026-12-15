import { useMemo } from "react";
import Autocomplete from "@mui/material/Autocomplete";
import Box from "@mui/material/Box";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";

import type { Location, LocationMatch } from "../../api/contracts";
import { DETAIL_SEPARATOR } from "../../formatting";
import { useLocationSearch } from "./useLocationSearch";

type Option = { location: Location } & Partial<Omit<LocationMatch, "location">>;

interface Props {
  location: Location | null;
  text: string;
  error?: string;
  onChange: (location: Location | null, text: string) => void;
}

function optionKey(option: Option): string {
  const { name, latitude, longitude, timezone } = option.location;
  return JSON.stringify([name, latitude, longitude, timezone]);
}

export default function LocationAutocomplete({
  location,
  text,
  error,
  onChange,
}: Props) {
  const search = useLocationSearch(text, location === null);
  const value = useMemo(() => (location ? { location } : null), [location]);

  return (
    <Autocomplete<Option>
      options={search.results}
      value={value}
      inputValue={text}
      filterOptions={(options) => options}
      loading={search.loading}
      loadingText={"Searching locations\u2026"}
      noOptionsText={
        search.error ??
        (text.trim().length < 2
          ? "Type at least two characters."
          : "No matching locations.")
      }
      getOptionLabel={(option) => option.location.name}
      getOptionKey={(option) =>
        option.provider_location_id ?? optionKey(option)
      }
      isOptionEqualToValue={(option, current) =>
        optionKey(option) === optionKey(current)
      }
      onInputChange={(_, next, reason) => {
        if (reason === "input" || reason === "clear") onChange(null, next);
      }}
      onChange={(_, next) =>
        onChange(next?.location ?? null, next?.location.name ?? "")
      }
      renderOption={(props, option) => {
        const { key, ...attributes } = props;
        const context = [
          ...new Set([
            option.admin2,
            option.admin1,
            option.country ?? option.country_code,
          ]),
        ]
          .filter((part) => part && part !== option.location.name)
          .join(", ");
        return (
          <Box component="li" key={key} {...attributes}>
            <Box>
              <Typography variant="body2">{option.location.name}</Typography>
              <Typography variant="caption" color="text.secondary">
                {context || option.location.timezone}
              </Typography>
            </Box>
          </Box>
        );
      }}
      renderInput={(params) => (
        <TextField
          {...params}
          label="Location"
          placeholder="Search for a city"
          size="small"
          error={Boolean(error ?? search.error)}
          helperText={
            error ??
            search.error ??
            (location
              ? location.name + DETAIL_SEPARATOR + location.timezone
              : undefined)
          }
          slotProps={{ formHelperText: { sx: { overflowWrap: "anywhere" } } }}
        />
      )}
    />
  );
}
