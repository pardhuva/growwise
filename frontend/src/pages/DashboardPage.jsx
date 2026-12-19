import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/useAuth";
import { getDashboard } from "../services/journeyService";
import { getApiErrorMessage, isRequestCanceled } from "../utils/errorMessages";
import {
  APPLICATION_STATUS_LABELS,
  describeDeadline,
} from "../utils/opportunities";

/** The words and destination for each kind of next step from the server. */
const NEXT_STEPS = {
  complete_profile: () => ({
    title: "Set up your profile",
    text: "Tell us your education, career goal and daily study time.",
    action: "Set Up Profile",
    to: "/profile",
  }),
  resume_assessment: (step) => ({
    title: "Finish your assessment",
    text: `${step.label}. Your answers so far are saved.`,
    action: "Resume Assessment",
    to: `/assessments/${step.assessment_id}`,
  }),
  add_opportunity: () => ({
    title: "Add a job you want",
    text: "Paste its description to see what it asks for and where you stand.",
    action: "Add Opportunity",
    to: "/opportunities/new",
  }),
  take_first_assessment: () => ({
    title: "Check your current skills",
    text: "A short assessment shows what you already know.",
    action: "Start Assessment",
    to: "/assessments/new",
  }),
  add_requirements: (step) => ({
    title: "List what the job asks for",
    text: step.label,
    action: "Add Requirements",
    to: `/opportunities/${step.opportunity_id}`,
  }),
  assess_job: (step) => ({
    title: "Check your skills for this job",
    text: `${step.label}. Not enough evidence yet on ${step.detail}.`,
    action: "Go to Assessment",
    to: `/opportunities/${step.opportunity_id}#assessment`,
  }),
  study_skill: (step) => ({
    title: `Study ${step.detail}`,
    text: step.can_measure_again
      ? `It comes first in your plan for ${step.label}. Take a new assessment once you have studied it.`
      : `It comes first in your plan for ${step.label}. You have used every question Growwise has on it, so your level can't change until more are added.`,
    action: "Open Plan",
    to: `/opportunities/${step.opportunity_id}#plan`,
  }),
  check_yourself: (step) => ({
    title: "Check the rest yourself",
    text: `${step.label}. Growwise can't confirm: ${step.detail}. Compare these with your experience before you decide to apply.`,
    action: "Review Requirements",
    to: `/opportunities/${step.opportunity_id}`,
  }),
  apply: (step) => ({
    title: "Apply for this job",
    text: `${step.label}. You have shown every skill that Growwise can check for it.${
      step.detail ? ` Check these yourself first: ${step.detail}.` : ""
    }`,
    action: "Open Job",
    to: `/opportunities/${step.opportunity_id}`,
  }),
};

function NextSteps({ steps }) {
  if (steps.length === 0) {
    return (
      <p className="banner banner-success">
        You are up to date. Add another job, or take an assessment to keep your
        skills fresh.
      </p>
    );
  }
  return (
    <ol className="next-steps">
      {steps.map((step, index) => {
        const { title, text, action, to } = NEXT_STEPS[step.kind](step);
        return (
          <li key={`${step.kind}-${step.opportunity_id}`}>
            <div>
              <strong className="long-text">{title}</strong>
              <p className="long-text">{text}</p>
            </div>
            <Link
              to={to}
              className={`${index === 0 ? "btn-primary" : "btn-secondary"} button-link`}
            >
              {action}
            </Link>
          </li>
        );
      })}
    </ol>
  );
}

function Metric({ label, value, hint }) {
  return (
    <div className="metric-box">
      <span className="metric-label">{label}</span>
      <strong className="metric-value">{value}</strong>
      <span className="field-hint">{hint}</span>
    </div>
  );
}

/** What the evidence says about a job, so that silence never looks like success. */
function describeJob(job) {
  if (job.state === "no_requirements") return "No requirements yet";
  const unconfirmed = [
    job.unverified_count > 0 && `${job.unverified_count} not verified yet`,
    job.unmapped_count > 0 && `${job.unmapped_count} not covered by Growwise`,
  ].filter(Boolean);
  return [
    job.total_count > 0
      ? `${job.met_count} of ${job.total_count} ${
          job.total_count === 1 ? "skill check" : "skill checks"
        } met`
      : "Nothing here that Growwise can check",
    ...unconfirmed,
    job.readiness_percentage !== null &&
      (job.coverage_percentage < 100
        ? `Readiness ${job.readiness_percentage}% of the ${job.coverage_percentage}% verified`
        : `Readiness ${job.readiness_percentage}%`),
    job.total_tasks_count > 0 &&
      `Prep progress ${job.completed_tasks_count ?? 0}/${job.total_tasks_count} (${job.progress_percentage ?? 0}%)`,
  ]
    .filter(Boolean)
    .join(" · ");
}

function Job({ job }) {
  const deadline = describeDeadline(job.application_deadline);
  return (
    <li className="history-item">
      <div className="opportunity-summary">
        <Link to={`/opportunities/${job.id}`}>
          <strong>{job.title}</strong>
        </Link>
        <div>{job.company_name}</div>
        <div className="field-hint">{describeJob(job)}</div>
        {job.state !== "no_requirements" && (
          <div className="job-links">
            <Link to={`/workspace/${job.id}`} aria-label={`AI Workspace for ${job.title}`}>
              AI Workspace
            </Link>
            <Link to={`/resume/${job.id}`} aria-label={`Resume Check for ${job.title}`}>
              Resume Check
            </Link>
          </div>
        )}
      </div>
      <div className="question-meta">
        <span className="badge">
          {APPLICATION_STATUS_LABELS[job.application_status]}
        </span>
        <span className="badge badge-muted">{deadline.label}</span>
      </div>
    </li>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let isCurrent = true;
    getDashboard({ signal: controller.signal }).then(
      (loaded) => {
        if (isCurrent) setData(loaded);
      },
      (error) => {
        if (!isCurrent || isRequestCanceled(error)) return;
        setErrorMessage(
          getApiErrorMessage(error, "Could not load your dashboard.")
        );
      }
    );
    return () => {
      isCurrent = false;
      controller.abort();
    };
  }, [attempt]);

  const hiddenJobs = data
    ? data.active_opportunities_count - data.opportunities.length
    : 0;

  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="dashboard-heading">
        <h1 id="dashboard-heading">Welcome, {user?.name}</h1>

        {errorMessage && (
          <div className="banner banner-error" role="alert">
            <p>{errorMessage}</p>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => {
                setErrorMessage("");
                setAttempt((value) => value + 1);
              }}
            >
              Try Again
            </button>
          </div>
        )}
        {!data && !errorMessage && <p role="status">Loading your dashboard...</p>}

        {data && (
          <>
            <h2>What to Do Next</h2>
            <NextSteps steps={data.next_steps} />

            <div className="page-heading-row">
              <h2>Your Opportunities</h2>
              <Link to="/opportunities/new">Add opportunity</Link>
            </div>
            {data.opportunities.length === 0 ? (
              <p>You are not preparing for any job yet.</p>
            ) : (
              <ul className="assessment-history-list">
                {data.opportunities.map((job) => (
                  <Job key={job.id} job={job} />
                ))}
              </ul>
            )}
            {hiddenJobs > 0 && (
              <p>
                <Link to="/opportunities">See {hiddenJobs} more</Link>
              </p>
            )}

            <h2>Your Skills</h2>
            <div className="score-summary-grid">
              <Metric
                label="Demonstrated"
                value={data.skills.demonstrated}
                hint="Skills you have shown at a good level"
              />
              <Metric
                label="Need Work"
                value={data.skills.needs_work}
                hint="Skills where your answers show a gap"
              />
              <Metric
                label="Not Enough Evidence"
                value={data.skills.not_enough_evidence}
                hint="Started, but too few answers to judge"
              />
              <Metric
                label="Assessments Completed"
                value={data.completed_assessments_count}
                hint="Each one updates your skills"
              />
            </div>
            <p>
              <Link to="/progress">See all skills and progress</Link>
            </p>
          </>
        )}
      </section>
    </main>
  );
}
