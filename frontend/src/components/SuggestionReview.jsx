import { useCallback, useEffect, useRef, useState } from "react";
import {
  acceptSuggestion,
  dismissSuggestion,
  getSuggestions,
  startSuggestions,
} from "../services/opportunityService";
import { getApiErrorMessage } from "../utils/errorMessages";
import { KIND_LABELS } from "../utils/opportunities";
import RequirementForm from "./RequirementForm";

const POLL_MILLISECONDS = 2000;
const MAX_REQUIREMENT_LENGTH = 300;

// From the test results in AI_ARCHITECTURE.md. Update both together.
const MEASURED_QUALITY = {
  rules:
    "In our small test, about 1 in 10 suggestions was wrong, and more than half of the real requirements were missed.",
  rules_and_ai:
    "In our small test, about 1 in 5 suggestions was wrong, and some real requirements were missed.",
};

const FOUND_BY_LABELS = { rule: "Found by a rule", ai: "Found by AI" };

/** The text that was searched, scrolled to the quote. */
function SourceText({ id, run, suggestion }) {
  const boxRef = useRef(null);
  const markRef = useRef(null);

  useEffect(() => {
    const box = boxRef.current;
    // Moves the page only as far as needed to show the box.
    box.scrollIntoView?.({ block: "nearest" });
    box.scrollTop = markRef.current.offsetTop - box.clientHeight / 3;
  }, []);

  // Python counts an emoji as one character, but JavaScript counts it as two.
  const characters = Array.from(run.source_text);
  const part = (start, end) => characters.slice(start, end).join("");
  return (
    <div
      id={id}
      ref={boxRef}
      className="job-description source-text long-text"
      role="region"
      aria-label="Where this was found in the job description"
      tabIndex={0}
    >
      {part(0, suggestion.source_start)}
      <mark ref={markRef}>{part(suggestion.source_start, suggestion.source_end)}</mark>
      {part(suggestion.source_end)}
    </div>
  );
}

function Suggestion({ suggestion, run, isBusy, onSave, onAdd, onDismiss }) {
  const [isEditing, setIsEditing] = useState(false);
  const [isSourceShown, setIsSourceShown] = useState(false);
  const { id, quote, kind, importance, decision } = suggestion;
  const sourceId = `suggestion-source-${id}`;
  const isPending = decision === "pending";
  const isAdded = suggestion.requirement_id !== null;
  const isTooLong = Array.from(quote).length > MAX_REQUIREMENT_LENGTH;

  return (
    <li className="suggestion-item">
      <blockquote className="long-text">{quote}</blockquote>
      <div className="question-meta">
        <span className="badge status-unverified">
          {isAdded
            ? "Added by you"
            : decision === "added"
              ? "Added, then removed"
              : decision === "dismissed"
                ? "Dismissed"
                : "Suggestion, not confirmed"}
        </span>
        <span className="badge badge-muted">
          {importance === "required" ? "Required?" : "Preferred?"}
        </span>
        <span className="badge badge-muted">{KIND_LABELS[kind]}?</span>
        <span className="badge badge-muted">
          {FOUND_BY_LABELS[suggestion.found_by]}
        </span>
      </div>
      {isTooLong && !isAdded && (
        <p className="field-hint">
          This is longer than {MAX_REQUIREMENT_LENGTH} characters, so shorten it
          before adding.
        </p>
      )}
      {isSourceShown && (
        <SourceText id={sourceId} run={run} suggestion={suggestion} />
      )}
      {isEditing ? (
        <RequirementForm
          draft={{ text: quote, kind, importance }}
          onSave={(values) => onSave(suggestion, values)}
          onCancel={() => setIsEditing(false)}
        />
      ) : (
        <div className="button-row">
          {!isAdded && !isTooLong && (
            <button
              type="button"
              className="btn-primary"
              aria-label={`Add ${quote}`}
              disabled={isBusy}
              onClick={() => onAdd(suggestion, { text: quote, kind, importance })}
            >
              Add
            </button>
          )}
          {!isAdded && (
            <button
              type="button"
              className="btn-secondary"
              aria-label={`Edit and add ${quote}`}
              disabled={isBusy}
              onClick={() => setIsEditing(true)}
            >
              Edit and Add
            </button>
          )}
          {isPending && (
            <button
              type="button"
              className="btn-secondary"
              aria-label={`Dismiss ${quote}`}
              disabled={isBusy}
              onClick={() => onDismiss(suggestion)}
            >
              Dismiss
            </button>
          )}
          <button
            type="button"
            className="btn-secondary"
            aria-label={`${isSourceShown ? "Hide" : "Show"} source of ${quote}`}
            aria-expanded={isSourceShown}
            aria-controls={isSourceShown ? sourceId : undefined}
            onClick={() => setIsSourceShown(!isSourceShown)}
          >
            {isSourceShown ? "Hide Source" : "Show Source"}
          </button>
        </div>
      )}
    </li>
  );
}

const isPendingAndValid = (item) =>
  item.decision === "pending" &&
  Array.from(item.quote).length <= MAX_REQUIREMENT_LENGTH;

function Results({ run, onAddAll, ...itemProps }) {
  const pending = run.suggestions.filter((item) => item.decision === "pending");
  const addable = run.suggestions.filter(isPendingAndValid);
  const decided = run.suggestions.filter((item) => item.decision !== "pending");
  const list = (items, label) => (
    <ul className="requirement-list" aria-label={label}>
      {items.map((item) => (
        <Suggestion
          key={item.id}
          suggestion={item}
          run={run}
          {...itemProps}
        />
      ))}
    </ul>
  );

  return (
    <>
      <div className="banner banner-info">
        <p>
          <strong>These are automatic suggestions, not confirmed facts.</strong>{" "}
          Nothing here counts until you add it. {MEASURED_QUALITY[run.method]}{" "}
          Check each one against its source, and read the job description yourself.
        </p>
        {run.unchecked_lines > 0 && (
          <p>
            {run.unchecked_lines === 1
              ? "1 line was unclear and has not been checked."
              : `${run.unchecked_lines} lines were unclear and have not been checked.`}
          </p>
        )}
        {run.is_outdated && (
          <p>
            You changed the job description after this search, so these come from
            the older text.
          </p>
        )}
      </div>
      {addable.length > 1 && (
        <p>
          <button
            type="button"
            className="btn-primary"
            disabled={itemProps.isBusy}
            onClick={() => onAddAll(addable)}
          >
            Add All {addable.length}
          </button>{" "}
          <span className="field-hint">
            Dismiss any wrong ones first. You can edit or remove them later.
          </span>
        </p>
      )}
      {pending.length > 0
        ? list(pending, "Suggestions to review")
        : run.suggestions.length > 0 && (
            <p>You have reviewed every suggestion.</p>
          )}
      {run.suggestions.length === 0 && (
        <p>Nothing new was found. Add what you see in the job description yourself.</p>
      )}
      {decided.length > 0 && (
        <details>
          <summary>Already reviewed ({decided.length})</summary>
          {list(decided, "Reviewed suggestions")}
        </details>
      )}
    </>
  );
}

/**
 * Suggested requirements that the student checks one by one. Shows nothing when
 * the feature is switched off, and never searches without being asked.
 */
export default function SuggestionReview({ opportunityId, onAdded }) {
  const [data, setData] = useState(null);
  const [isBusy, setIsBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const headingRef = useRef(null);

  const load = useCallback(
    () =>
      getSuggestions(opportunityId).then(
        (loaded) => {
          setData(loaded);
          setErrorMessage("");
        },
        (error) =>
          setErrorMessage(
            getApiErrorMessage(
              error,
              "Could not load suggestions. You can still add requirements yourself."
            )
          )
      ),
    [opportunityId]
  );

  useEffect(() => {
    load();
  }, [load]);

  const run = data?.run;
  const isRunning = run?.status === "running";
  useEffect(() => {
    if (!isRunning) return undefined;
    const timer = setInterval(load, POLL_MILLISECONDS);
    return () => clearInterval(timer);
  }, [isRunning, load]);

  const attempt = async (action, fallback) => {
    setIsBusy(true);
    setErrorMessage("");
    try {
      await action();
    } catch (error) {
      setErrorMessage(getApiErrorMessage(error, fallback));
    } finally {
      setIsBusy(false);
    }
  };

  const handleStart = () =>
    attempt(async () => {
      const started = await startSuggestions(opportunityId);
      setData({ ...data, run: started });
    }, "Could not start the search.");

  const handleAccept = async (suggestion, values) => {
    await acceptSuggestion(opportunityId, suggestion.id, values);
    headingRef.current?.focus();
    onAdded();
    await load();
  };

  const handleAddAll = (suggestions) =>
    attempt(async () => {
      try {
        for (const { id, quote, kind, importance } of suggestions) {
          await acceptSuggestion(opportunityId, id, {
            text: quote,
            kind,
            importance,
          }).catch((error) => {
            // Already one of the job's requirements, so there is nothing to add.
            if (error?.response?.status !== 409) throw error;
          });
        }
      } finally {
        // Also after a failure, because some may have been added before it.
        headingRef.current?.focus();
        onAdded();
        await load();
      }
    }, "Could not add every requirement. Check the list and try again.");

  const handleDismiss = (suggestion) =>
    attempt(async () => {
      await dismissSuggestion(opportunityId, suggestion.id);
      headingRef.current?.focus();
      await load();
    }, "Could not dismiss this suggestion.");

  const error = errorMessage && (
    <p className="banner banner-error" role="alert">
      {errorMessage}
    </p>
  );
  if (!data?.is_enabled) return error || null;

  return (
    <section className="suggestion-review" aria-labelledby="suggestions-heading">
      <h3 id="suggestions-heading" ref={headingRef} tabIndex={-1}>
        Suggestions from the Job Description
      </h3>
      <p className="field-hint">
        Let Growwise read the job description and list what it asks for. You
        check the list before anything is added. This is a trial that has not
        reached our quality target yet. Your text stays on this server.
      </p>
      {error}
      <p role="status">
        {isRunning && "Reading the job description. This can take a few minutes..."}
      </p>
      {run?.status === "failed" && (
        <p className="banner banner-error">
          The last search did not finish. Try again, or add requirements yourself.
        </p>
      )}
      {run?.status === "completed" && (
        <Results
          key={run.id}
          run={run}
          isBusy={isBusy}
          // The form shows its own errors, so only "Add" reports them here.
          onSave={handleAccept}
          onAdd={(suggestion, values) =>
            attempt(
              () => handleAccept(suggestion, values),
              "Could not add this requirement."
            )
          }
          onAddAll={handleAddAll}
          onDismiss={handleDismiss}
        />
      )}
      <button
        type="button"
        className={run ? "btn-secondary" : "btn-primary"}
        disabled={isBusy || isRunning}
        onClick={handleStart}
      >
        {isRunning ? "Searching..." : run ? "Search Again" : "Find Requirements for Me"}
      </button>
    </section>
  );
}
