import { useEffect, useState } from "react";
import { getOpportunity } from "../services/opportunityService";
import { getApiErrorMessage } from "../utils/errorMessages";

/** Load one opportunity, separating "does not exist" from a failed request. */
export function useOpportunity(id) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState(null);
  const requestKey = `${id}:${attempt}`;

  useEffect(() => {
    let isCurrent = true;

    getOpportunity(id)
      .then((opportunity) => ({ opportunity }))
      .catch((error) =>
        // 422 means the id in the address is not a possible id.
        [404, 422].includes(error?.response?.status)
          ? { isMissing: true }
          : {
              errorMessage: getApiErrorMessage(
                error,
                "Could not load this opportunity."
              ),
            }
      )
      .then((outcome) => {
        if (isCurrent) setResult({ requestKey, ...outcome });
      });

    return () => {
      isCurrent = false;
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
