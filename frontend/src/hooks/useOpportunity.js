import { useEffect, useState } from "react";
import { getOpportunity } from "../services/opportunityService";
import { getApiErrorMessage, isRequestCanceled } from "../utils/errorMessages";

/** Load one opportunity, separating "does not exist" from a failed request. */
export function useOpportunity(id) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState(null);
  const requestKey = `${id}:${attempt}`;

  useEffect(() => {
    const controller = new AbortController();
    let isCurrent = true;

    getOpportunity(id, { signal: controller.signal })
      .then((opportunity) => ({ opportunity }))
      .catch((error) => {
        if (isRequestCanceled(error)) return null;
        // 422 means the id in the address is not a possible id.
        return [404, 422].includes(error?.response?.status)
          ? { isMissing: true }
          : {
              errorMessage: getApiErrorMessage(
                error,
                "Could not load this opportunity."
              ),
            };
      })
      .then((outcome) => {
        if (isCurrent && outcome) setResult({ requestKey, ...outcome });
      });

    return () => {
      isCurrent = false;
      controller.abort();
    };
  }, [id, requestKey]);

  const current = result?.requestKey === requestKey ? result : null;
  return {
    opportunity: current?.opportunity ?? null,
    isLoading: current === null,
    isMissing: Boolean(current?.isMissing),
    errorMessage: current?.errorMessage ?? "",
    retry: () => setAttempt((value) => value + 1),
  };
}
