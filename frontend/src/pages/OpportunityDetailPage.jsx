import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import ApplicationStatus from "../components/ApplicationStatus";
import OpportunityLoadState from "../components/OpportunityLoadState";
import OpportunityReadiness from "../components/OpportunityReadiness";
import { useOpportunity } from "../hooks/useOpportunity";
import { deleteOpportunity } from "../services/opportunityService";
import { getApiErrorMessage } from "../utils/errorMessages";
import {
  describeDeadline,
  formatDateOnly,
  formatTimestamp,
} from "../utils/opportunities";

function DeleteOpportunity({ id }) {
  const navigate = useNavigate();
  // Focus returns to the Delete button after "Keep It", but not on first load.
  const [wasCancelled, setWasCancelled] = useState(false);
  const [isConfirming, setIsConfirming] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const handleDelete = async () => {
    setIsDeleting(true);
    setErrorMessage("");
    try {
      await deleteOpportunity(id);
    } catch (error) {
      // Already deleted, for example in another tab: the goal is reached.
      if (error?.response?.status !== 404) {
        setErrorMessage(
          getApiErrorMessage(error, "Could not delete this opportunity.")
        );
        setIsDeleting(false);
        return;
      }
    }
    navigate("/opportunities", { replace: true });
  };

  if (!isConfirming) {
    return (
      <div className="button-row">
        <Link to={`/opportunities/${id}/edit`} className="btn-primary button-link">
          Edit
        </Link>
        <button
          type="button"
          className="btn-secondary"
          autoFocus={wasCancelled}
          onClick={() => setIsConfirming(true)}
        >
          Delete
        </button>
      </div>
    );
  }

  return (
    <div
      className="banner banner-error"
      role="group"
      aria-labelledby="delete-question"
    >
      <p id="delete-question">
        Delete this opportunity permanently? This cannot be undone. Your skill
        profile and assessments are not affected.
      </p>
      {errorMessage && <p role="alert">{errorMessage}</p>}
      <div className="button-row">
        <button
          type="button"
          className="btn-danger"
          disabled={isDeleting}
          onClick={handleDelete}
        >
          {isDeleting ? "Deleting..." : "Delete Permanently"}
        </button>
        <button
          type="button"
          className="btn-secondary"
          autoFocus
          disabled={isDeleting}
          onClick={() => {
            setWasCancelled(true);
            setErrorMessage("");
            setIsConfirming(false);
          }}
        >
          Keep It
        </button>
      </div>
    </div>
  );
}

export default function OpportunityDetailPage() {
  const { id } = useParams();
  const { opportunity, retry, ...loadState } = useOpportunity(id);

  if (!opportunity) {
    return <OpportunityLoadState {...loadState} onRetry={retry} />;
  }

  const deadline = describeDeadline(opportunity.application_deadline);

  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="opportunity-heading">
        <p>
          <Link to="/opportunities">Back to opportunities</Link>
        </p>
        <h1 id="opportunity-heading" className="long-text">
          {opportunity.title}
        </h1>
        <p className="subtitle long-text">{opportunity.company_name}</p>

        <dl className="profile-list">
          <div>
            <dt>Application Deadline</dt>
            <dd>
              {opportunity.application_deadline
                ? `${formatDateOnly(opportunity.application_deadline)} · ${deadline.label}`
                : deadline.label}
            </dd>
          </div>
          <div>
            <dt>Job Posting</dt>
            <dd>
              {opportunity.job_url ? (
                <a
                  href={opportunity.job_url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Open job posting
                </a>
              ) : (
                "No link added"
              )}
            </dd>
          </div>
          <div>
            <dt>Added</dt>
            <dd>{formatTimestamp(opportunity.created_at)}</dd>
          </div>
        </dl>

        <ApplicationStatus
          key={`status-${id}`}
          opportunityId={id}
          initialStatus={opportunity.application_status}
        />

        <h2>Job Description</h2>
        {/* Focusable, so long descriptions can be scrolled from the keyboard. */}
        <div
          className="job-description long-text"
          data-testid="job-description"
          role="region"
          aria-label="Job description"
          tabIndex={0}
        >
          {opportunity.job_description}
        </div>

        <OpportunityReadiness
          key={`readiness-${id}`}
          opportunityId={id}
        />

        <p>
          <Link to={`/workspace/${id}`}>
            Prepare for this job in the AI Workspace
          </Link>
        </p>

        <DeleteOpportunity id={id} />
      </section>
    </main>
  );
}
