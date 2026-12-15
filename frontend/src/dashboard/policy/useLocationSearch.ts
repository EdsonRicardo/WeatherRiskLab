import { useEffect, useState } from "react";

import { describeError, searchLocations } from "../../api/client";
import type { LocationMatch } from "../../api/contracts";

type SearchState = {
  term: string;
  results: LocationMatch[];
  error?: string;
};

export function useLocationSearch(text: string, enabled: boolean) {
  const term = enabled ? text.trim() : "";
  const eligible = term.length >= 2 && term.length <= 100;
  const [state, setState] = useState<SearchState>({ term: "", results: [] });

  useEffect(() => {
    if (!eligible) return;
    const controller = new AbortController();
    const debounce = setTimeout(() => {
      void searchLocations(term, controller.signal).then(
        (results) => {
          if (!controller.signal.aborted) setState({ term, results });
        },
        (error: unknown) => {
          if (!controller.signal.aborted) {
            setState({
              term,
              results: [],
              error: describeError(error, "search"),
            });
          }
        },
      );
    }, 300);
    return () => {
      clearTimeout(debounce);
      controller.abort();
    };
  }, [eligible, term]);

  return {
    results: eligible && state.term === term ? state.results : [],
    loading: eligible && state.term !== term,
    error: eligible && state.term === term ? state.error : undefined,
  };
}
