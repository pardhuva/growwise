import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useScrollToHash } from "../hooks/useScrollToHash";
import {
  getPreparationPlan,
  setStudyPlanTaskCompletion,
} from "../services/journeyService";
import { getApiErrorMessage, isRequestCanceled } from "../utils/errorMessages";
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

function Step({ step, hasTime, isUpdating, onToggle }) {
  const taskKey = step.task_key || `study:${step.skill_id}`;
  const isCompleted = Boolean(step.is_completed);

  return (
    <li className={`plan-step ${isCompleted ? "plan-step-done" : ""}`.trim()}>
      <div className="plan-step-header">
        <label className="plan-task-toggle">
          <input
            type="checkbox"
            checked={isCompleted}
            disabled={isUpdating}
            onChange={() => onToggle(taskKey, !isCompleted)}
          />
          <strong>{step.skill_name}</strong>
        </label>
        {isCompleted && <span className="badge status-met">Completed</span>}
      </div>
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
export default function PreparationPlan({ opportunityId, initialPlan }) {
  const [fetchedPlan, setFetchedPlan] = useState(null);
  const [updatedPlan, setUpdatedPlan] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [toggleError, setToggleError] = useState("");
  const [updatingKey, setUpdatingKey] = useState(null);
  const plan = updatedPlan ?? initialPlan ?? fetchedPlan;
  const sectionRef = useScrollToHash("plan", plan !== null);

  useEffect(() => {
    if (initialPlan !== undefined) {
      return undefined;
    }
    const controller = new AbortController();
    let isCurrent = true;
    getPreparationPlan(opportunityId, { signal: controller.signal }).then(
      (loaded) => {
        if (isCurrent) setFetchedPlan(loaded);
      },
      (error) => {
        if (!isCurrent || isRequestCanceled(error)) return;
        setErrorMessage(getApiErrorMessage(error, "Could not load your plan."));
      }
    );
    return () => {
      isCurrent = false;
      controller.abort();
    };
  }, [opportunityId, initialPlan]);

  const handleToggle = async (taskKey, nextCompleted) => {
    setToggleError("");
    setUpdatingKey(taskKey);
    try {
      const updated = await setStudyPlanTaskCompletion(
        opportunityId,
        taskKey,
        nextCompleted
      );
      setUpdatedPlan((current) => {
        const base = current ?? initialPlan ?? fetchedPlan;
        if (!base) return base;
        const steps = base.steps.map((item) => {
          const itemKey = item.task_key || `study:${item.skill_id}`;
          if (itemKey !== taskKey) return item;
          return {
            ...item,
            is_completed: updated.is_completed,
            completed_at: updated.completed_at,
          };
        });
        return {
          ...base,
          steps,
          completed_tasks_count: updated.completed_tasks_count,
          total_tasks_count: updated.total_tasks_count,
          progress_percentage: updated.progress_percentage,
        };
      });
    } catch (error) {
      setToggleError(
        getApiErrorMessage(error, "Could not update task completion.")
      );
    } finally {
      setUpdatingKey(null);
    }
  };

  const totalCount = plan ? (plan.total_tasks_count ?? plan.steps.length) : 0;
  const completedCount = plan
    ? (plan.completed_tasks_count ??
        plan.steps.filter((item) => item.is_completed).length)
    : 0;
  const progressPercentage = plan
    ? (plan.progress_percentage ??
        (totalCount ? Math.round((completedCount / totalCount) * 1000) / 10 : 0))
    : 0;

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
              <p className="field-hint">
                Preparation progress: {completedCount} of {totalCount} tasks
                complete ({progressPercentage}%).
              </p>
              {toggleError && (
                <p className="banner banner-error" role="alert">
                  {toggleError}
                </p>
              )}
              <ol className="plan-list">
                {plan.steps.map((step) => {
                  const taskKey = step.task_key || `study:${step.skill_id}`;
                  return (
                    <Step
                      key={taskKey}
                      step={step}
                      hasTime={plan.available_minutes !== 0}
                      isUpdating={updatingKey === taskKey}
                      onToggle={handleToggle}
                    />
                  );
                })}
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
