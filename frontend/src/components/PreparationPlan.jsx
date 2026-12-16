import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useScrollToHash } from "../hooks/useScrollToHash";
import { getPreparationPlan } from "../services/journeyService";
import { getApiErrorMessage } from "../utils/errorMessages";
import { formatDateOnly, formatStudyTime } from "../utils/opportunities";
import { formatBand } from "../utils/proficiency";

function TimeSummary({ plan }) {
  const { needed_minutes: needed, available_minutes: available } = plan;
  if (available === null) {
    return (
      <p>
        About {formatStudyTime(needed)} of study. Add an application deadline to
        check whether it fits.
      </p>
    );
  }
  if (available === 0) {
    return (
      <p className="banner banner-warning">
        The application deadline has passed, so there is no time left to plan.
        The skills below are still worth learning for other jobs.
      </p>
    );
  }
  if (needed > available) {
    return (
      <p className="banner banner-warning">
        This needs about {formatStudyTime(needed)}, but you have about{" "}
        {formatStudyTime(available)} before the deadline. Start with the skills at
        the top.
      </p>
    );
  }
  return (
    <p>
      About {formatStudyTime(needed)} of study. You have about{" "}
      {formatStudyTime(available)} before the deadline.
    </p>
  );
}

function Step({ step, hasTime }) {
  return (
    <li className="plan-step">
      <strong>{step.skill_name}</strong>
      <div className="question-meta">
        <span className="badge">
          {step.importance === "required" ? "Required" : "Preferred"}
        </span>
        <span className="badge badge-muted">
          {formatBand(step.proficiency_band)}
        </span>
        {hasTime && !step.fits && (
          <span className="badge status-unverified">After the deadline</span>
        )}
        {!step.can_measure_again && (
          <span className="badge status-unverified">No new questions left</span>
        )}
      </div>
      <p className="field-hint">
        {hasTime &&
          `${formatDateOnly(step.starts_on)} to ${formatDateOnly(step.ends_on)} · `}
        about {formatStudyTime(step.minutes)}
      </p>
      {step.topics.length > 0 && (
        <ul>
          {step.topics.map((topic) => (
            <li key={topic.name}>
              {topic.name}
              {topic.needs_revision && <strong> (recent mistakes)</strong>}
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

/** What to study for one job, in order. Changes with the student's evidence. */
export default function PreparationPlan({ opportunityId }) {
  const [plan, setPlan] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");
  const sectionRef = useScrollToHash("plan", plan !== null);

  useEffect(() => {
    let isCurrent = true;
    getPreparationPlan(opportunityId).then(
      (loaded) => isCurrent && setPlan(loaded),
      (error) =>
        isCurrent &&
        setErrorMessage(getApiErrorMessage(error, "Could not load your plan."))
    );
    return () => {
      isCurrent = false;
    };
  }, [opportunityId]);

  return (
    <section ref={sectionRef} aria-labelledby="plan-heading">
      <h2 id="plan-heading">Your Preparation Plan</h2>
      {errorMessage && (
        <p className="banner banner-error" role="alert">
          {errorMessage}
        </p>
      )}
      {!plan && !errorMessage && <p>Loading your plan...</p>}
      {plan && !plan.has_requirements && (
        <p>Your plan appears here once this job has requirements.</p>
      )}
      {plan?.has_requirements && (
        <>
          {plan.skills_to_assess.length > 0 && (
            <p className="banner banner-info">
              Not enough evidence yet on {plan.skills_to_assess.join(", ")}.{" "}
              {plan.can_assess
                ? "Take the assessment above first. Skills that need work are then added to this plan."
                : "The question bank has nothing new on these, so they can't be planned yet."}
            </p>
          )}
          {plan.steps.length > 0 && (
            <>
              <TimeSummary plan={plan} />
              <ol className="plan-list">
                {plan.steps.map((step) => (
                  <Step
                    key={step.skill_id}
                    step={step}
                    hasTime={plan.available_minutes !== 0}
                  />
                ))}
              </ol>
              <p className="field-hint">
                Based on {formatStudyTime(plan.daily_minutes)} a day
                {plan.uses_default_minutes && ", because you haven't set a time"}.{" "}
                <Link to="/profile">Change it in your profile</Link>. Study times
                are our estimates. Studying doesn&apos;t change your skill level:
                a new assessment does.
              </p>
              {plan.steps.some((step) => !step.can_measure_again) && (
                <p className="field-hint">
                  Where no new questions are left, your level stays as it is until
                  more are added. Repeating questions you have already seen would
                  not show what you learned.
                </p>
              )}
            </>
          )}
          {plan.steps.length === 0 && plan.skills_to_assess.length === 0 && (
            <p>
              No skill gaps found
              {plan.uncovered_requirements.length > 0
                ? " in the part of this job that Growwise can check."
                : " for this job. Keep your skills fresh."}
            </p>
          )}
          {plan.uncovered_requirements.length > 0 && (
            <>
              <p>Growwise can&apos;t check these, so prepare them yourself:</p>
              <ul>
                {plan.uncovered_requirements.map((text) => (
                  <li key={text} className="long-text">
                    {text}
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
    </section>
  );
}
