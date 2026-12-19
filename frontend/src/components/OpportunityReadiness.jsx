import { useEffect, useRef, useState } from "react";
import { previewTargetedAssessment } from "../services/assessmentService";
import { listSkills } from "../services/catalogService";
import { getPreparationPlan } from "../services/journeyService";
import {
  addRequirement,
  deleteRequirement,
  getGapReport,
  updateRequirement,
} from "../services/opportunityService";
import { getApiErrorMessage } from "../utils/errorMessages";
import { KIND_LABELS, REQUIREMENT_STATUS_LABELS } from "../utils/opportunities";
import { formatBand } from "../utils/proficiency";
import PreparationPlan from "./PreparationPlan";
import RequirementForm from "./RequirementForm";
import SuggestionReview from "./SuggestionReview";
import TargetedAssessment from "./TargetedAssessment";

// Short enough for four table columns on a phone.
const COLUMN_LABELS = {
  met: "Met",
  gap: "Gap",
  unverified: "Not verified",
  unmapped: "Not covered",
};

const STATUSES = Object.keys(COLUMN_LABELS);

function Summary({ report }) {
  const { coverage_percentage: coverage, readiness_percentage: readiness } = report;
  if (coverage === null) {
    return (
      <p>
        Add what this job asks for below. Growwise will compare it with your skill
        profile.
      </p>
    );
  }
  return (
    <>
      <div className="score-summary-grid">
        <div className="metric-box">
          <span className="metric-label">Verified So Far</span>
          <strong className="metric-value">{coverage}%</strong>
          <span className="field-hint">
            How much of this job your assessments can judge
          </span>
        </div>
        <div className="metric-box">
          <span className="metric-label">Readiness</span>
          <strong className="metric-value">
            {readiness === null ? "Not enough evidence" : `${readiness}%`}
          </strong>
          <span className="field-hint">
            {readiness === null
              ? `Shown once ${report.minimum_coverage_for_readiness}% of the job is verified`
              : "How much of the verified part you meet"}
          </span>
        </div>
      </div>
      <table className="gap-table">
        <caption className="field-hint">
          Each skill is counted once, and required ones count double. This describes your evidence so far. It is
          not your chance of being selected.
        </caption>
        <thead>
          <tr>
            <th scope="col">Importance</th>
            {STATUSES.map((status) => (
              <th key={status} scope="col">
                {COLUMN_LABELS[status]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {["required", "preferred"].map((importance) => (
            <tr key={importance}>
              <th scope="row">
                {importance === "required" ? "Required" : "Preferred"}
              </th>
              {STATUSES.map((status) => (
                <td key={status}>{report[importance][status]}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

function describeSkill(skill) {
  const score =
    skill.proficiency_score === null ? "" : ` ${skill.proficiency_score}%`;
  const notes = [
    skill.is_provisional && "provisional",
    skill.freshness_status === "stale" && "older evidence",
  ].filter(Boolean);
  return `${skill.skill_name}: ${formatBand(skill.proficiency_band)}${score}${
    notes.length ? ` (${notes.join(", ")})` : ""
  }`;
}

function RequirementItem({ item, onEdit, onDelete }) {
  const [isDeleting, setIsDeleting] = useState(false);
  // Work that only mentions a skill. Knowing the skill does not prove the work.
  const onlyMentions =
    item.counts_towards_readiness &&
    item.status === "unmapped" &&
    item.skills.length > 0;
  // Each skill is judged by itself, so one weak skill says nothing about the others.
  const isJudgedPerSkill =
    item.counts_towards_readiness &&
    !onlyMentions &&
    item.skills.length > 1 &&
    item.skill_match === "all";
  let status = "Check this yourself";
  if (onlyMentions) status = "Cannot be checked";
  else if (item.counts_towards_readiness) {
    status = REQUIREMENT_STATUS_LABELS[item.status];
  }

  return (
    <li className="requirement-item">
      <div>
        <strong className="long-text">{item.text}</strong>
        <div className="question-meta">
          {!isJudgedPerSkill && (
            <span className={`badge status-${item.status}`}>{status}</span>
          )}
          <span className="badge badge-muted">
            {item.importance === "required" ? "Required" : "Preferred"}
          </span>
          <span className="badge badge-muted">{KIND_LABELS[item.kind]}</span>
        </div>
        {isJudgedPerSkill ? (
          <ul className="skill-statuses" aria-label={`Skills in ${item.text}`}>
            {item.skills.map((skill) => (
              <li key={skill.skill_id} className="field-hint">
                <span className={`badge status-${skill.status}`}>
                  {REQUIREMENT_STATUS_LABELS[skill.status]}
                </span>{" "}
                {describeSkill(skill)}
              </li>
            ))}
          </ul>
        ) : (
          item.skills.length > 0 && (
            <p className="field-hint">
              {onlyMentions && "Mentions "}
              {!onlyMentions && item.skills.length > 1 && "Any one of: "}
              {item.skills.map(describeSkill).join(" · ")}
              {onlyMentions &&
                ". This is work to do, and a test cannot prove it, so it never counts as met."}
            </p>
          )
        )}
      </div>
      <div className="button-row">
        <button
          type="button"
          className="btn-secondary"
          aria-label={`Edit ${item.text}`}
          onClick={onEdit}
        >
          Edit
        </button>
        <button
          type="button"
          className="btn-secondary"
          aria-label={`Remove ${item.text}`}
          disabled={isDeleting}
          onClick={async () => {
            setIsDeleting(true);
            await onDelete();
            setIsDeleting(false);
          }}
        >
          Remove
        </button>
      </div>
    </li>
  );
}

/** Requirements, gap report and targeted assessment for one opportunity. */
export default function OpportunityReadiness({ opportunityId }) {
  const [version, setVersion] = useState(0);
  const [data, setData] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [editingId, setEditingId] = useState(null);
  const headingRef = useRef(null);

  useEffect(() => {
    let isCurrent = true;
    Promise.all([
      getGapReport(opportunityId),
      previewTargetedAssessment(opportunityId),
      listSkills(),
      getPreparationPlan(opportunityId),
    ])
      .then(([report, preview, skills, plan]) => {
        if (!isCurrent) return;
        setData({ report, preview, skills, plan });
        setErrorMessage("");
      })
      .catch((error) => {
        if (isCurrent) {
          setErrorMessage(
            getApiErrorMessage(error, "Could not load your readiness for this job.")
          );
        }
      });
    return () => {
      isCurrent = false;
    };
  }, [opportunityId, version]);

  const refresh = () => setVersion((value) => value + 1);

  const handleAdd = async (values) => {
    await addRequirement(opportunityId, values);
    refresh();
  };

  const closeEditor = () => {
    setEditingId(null);
    headingRef.current?.focus();
  };

  const handleUpdate = async (values) => {
    await updateRequirement(opportunityId, editingId, values);
    closeEditor();
    refresh();
  };

  const handleDelete = async (requirementId) => {
    try {
      await deleteRequirement(opportunityId, requirementId);
    } catch (error) {
      // Already removed, for example in another tab: only the list is out of date.
      if (error?.response?.status !== 404) {
        setErrorMessage(
          getApiErrorMessage(error, "Could not remove this requirement.")
        );
        return;
      }
    }
    headingRef.current?.focus();
    refresh();
  };

  const error = errorMessage && (
    <div className="banner banner-error" role="alert">
      <p>{errorMessage}</p>
      <button type="button" className="btn-secondary" onClick={refresh}>
        Reload
      </button>
    </div>
  );

  if (!data) {
    return error || <p role="status">Loading your readiness for this job...</p>;
  }

  const { report, preview, skills, plan } = data;
  return (
    <>
      <section aria-labelledby="readiness-heading">
        <h2 id="readiness-heading">Your Readiness</h2>
        {error}
        <Summary report={report} />
      </section>

      <section aria-labelledby="requirements-heading">
        <h2 id="requirements-heading" ref={headingRef} tabIndex={-1}>
          What This Job Asks For
        </h2>
        {report.items.length > 0 && (
          <ul className="requirement-list" aria-label="Requirements">
            {report.items.map((item) =>
              item.requirement_id === editingId ? (
                <li key={item.requirement_id}>
                  <RequirementForm
                    requirement={item}
                    skills={skills}
                    onSave={handleUpdate}
                    onCancel={closeEditor}
                  />
                </li>
              ) : (
                <RequirementItem
                  key={item.requirement_id}
                  item={item}
                  onEdit={() => setEditingId(item.requirement_id)}
                  onDelete={() => handleDelete(item.requirement_id)}
                />
              )
            )}
          </ul>
        )}
        <SuggestionReview opportunityId={opportunityId} onAdded={refresh} />
        {editingId === null && (
          <RequirementForm skills={skills} onSave={handleAdd} />
        )}
      </section>

      <TargetedAssessment
        // A changed plan makes an earlier message out of date.
        key={version}
        opportunityId={opportunityId}
        preview={preview}
      />
      <PreparationPlan
        key={`plan-${version}`}
        opportunityId={opportunityId}
        initialPlan={plan}
      />
    </>
  );
}
