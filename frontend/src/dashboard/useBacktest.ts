import { useEffect, useRef, useState } from "react";

import { describeError, runBacktest, validationFeedback } from "../api/client";
import type {
  ApiErrorDetail,
  BacktestResponse,
  PolicyRequest,
} from "../api/contracts";

type CompletedRun = { policy: PolicyRequest; response: BacktestResponse };

export function useBacktest() {
  const request = useRef<AbortController | null>(null);
  const [running, setRunning] = useState(false);
  const [completed, setCompleted] = useState<CompletedRun | null>(null);
  const [notice, setNotice] = useState<{
    message: string;
    severity: "info" | "error";
    details?: readonly ApiErrorDetail[];
  } | null>(null);

  useEffect(
    () => () => {
      const active = request.current;
      request.current = null;
      active?.abort();
    },
    [],
  );

  function run(policy: PolicyRequest) {
    if (request.current) return;
    const snapshot = structuredClone(policy);
    const active = new AbortController();
    request.current = active;
    setRunning(true);
    setNotice(null);
    void runBacktest(snapshot, active.signal)
      .then(
        (response) => {
          if (request.current === active)
            setCompleted({ policy: snapshot, response });
        },
        (error: unknown) => {
          if (request.current === active) {
            const validation = validationFeedback(error);
            setNotice({
              message: validation?.message ?? describeError(error, "backtest"),
              details: validation?.details,
              severity: "error",
            });
          }
        },
      )
      .finally(() => {
        if (request.current === active) {
          request.current = null;
          setRunning(false);
        }
      });
  }

  function cancel() {
    const active = request.current;
    request.current = null;
    active?.abort();
    setRunning(false);
    setNotice({
      message:
        "Request cancelled in this browser. The server may still finish the backtest.",
      severity: "info",
    });
  }

  return { running, completed, notice, run, cancel };
}
