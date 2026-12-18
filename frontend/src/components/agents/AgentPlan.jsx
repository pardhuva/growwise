import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getPreparationPlan,
  setStudyPlanTaskCompletion,
} from "../../services/journeyService";
import { getApiErrorMessage, isRequestCanceled } from "../../utils/errorMessages";
import { formatDateOnly, formatStudyTime } from "../../utils/opportunities";
import AiText from "./AiText";

const ACTIVITY_LABELS = {
  read: "Read",
  practise: "Practise",
  build: "Build",
  explain: "Explain",
};

function TimeLeft({ facts }) {
  const { deadline, available_minutes: available } = facts;
  if (available === null) return "This job has no deadline.";
  if (available === 0) return "The application deadline has passed.";
  return `You have about ${formatStudyTime(available)} before ${formatDateOnly(deadline)}.`;
}

function Task({
  task,
  model,
  opportunityId,
  hasTime,
  isCompleted,
  isUpdating,
  onToggle,
}) {
  const canComplete = task.kind === "study" && task.skill_id != null;
  const taskKey = canComplete ? `study:${task.skill_id}` : null;

  return (
    <li className={`plan-step ${isCompleted ? "plan-step-done" : ""}`.trim()}>
      <div className="plan-step-header">
        {canComplete ? (
          <label className="plan-task-toggle">
            <input
              type="checkbox"
              checked={isCompleted}
              disabled={isUpdating}
              onChange={() => onToggle(taskKey, !isCompleted)}
            />
            <strong className="long-text">{task.title}</strong>
          </label>
        ) : (
          <strong className="long-text">{task.title}</strong>
        )}
        {isCompleted && <span className="badge status-met">Completed</span>}
      </div>
      <p className="field-hint">{task.reason}</p>
      {task.kind === "assess" && (
        <p>
          <Link to={`/opportunities/${opportunityId}`}>
            Start it from the job&apos;s page
          </Link>
        </p>
      )}
      {task.kind === "study" && (
        <p className="field-hint">
          {hasTime &&
            `${formatDateOnly(task.starts_on)} to ${formatDateOnly(task.ends_on)} · `}
          about {formatStudyTime(task.minutes)}
          {hasTime && !task.fits && (
            <>
              {" "}
              <span className="badge status-unverified">After the deadline</span>
            </>
          )}
        </p>
      )}
      {task.activities.length > 0 && (
        <AiText model={model}>
          <ul>
            {task.activities.map((activity, index) => (
              <li key={`${activity.kind}-${activity.topic}-${index}`}>
                <strong>
                  {ACTIVITY_LABELS[activity.kind]} ({activity.topic}):
                </strong>{" "}
                {activity.text}
              </li>
            ))}
          </ul>
          <p>{task.advice}</p>
        </AiText>
      )}
    </li>
  );
}

/** What to do, in order. Growwise's planner sets the order and the dates. */
export default function AgentPlan({ step, opportunityId }) {
  const { facts, tasks } = step.output;
  const [completedKeys, setCompletedKeys] = useState([]);
  const [progressSummary, setProgressSummary] = useState(null);
  const [updatingKey, setUpdatingKey] = useState(null);
  const [toggleError, setToggleError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    let isCurrent = true;
    getPreparationPlan(opportunityId, { signal: controller.signal }).then(
      (loaded) => {
        if (!isCurrent || !loaded) return;
        const done = (loaded.steps || [])
          .filter((item) => item.is_completed)
          .map((item) => item.task_key || `study:${item.skill_id}`);
        setCompletedKeys(done);
        if ((loaded.total_tasks_count ?? 0) > 0) {
          setProgressSummary({
            completed: loaded.completed_tasks_count,
            total: loaded.total_tasks_count,
            percentage: loaded.progress_percentage,
          });
        }
      },
      (error) => {
        if (isRequestCanceled(error)) return;
      }
    );
    return () => {
      isCurrent = false;
      controller.abort();
    };
  }, [opportunityId]);

  const handleToggle = async (taskKey, nextCompleted) => {
    setToggleError("");
    setUpdatingKey(taskKey);
    try {
      const updated = await setStudyPlanTaskCompletion(
        opportunityId,
        taskKey,
        nextCompleted
      );
      setCompletedKeys((current) =>
        updated.is_completed
          ? Array.from(new Set([...current, taskKey]))
          : current.filter((item) => item !== taskKey)
      );
      setProgressSummary({
        completed: updated.completed_tasks_count,
        total: updated.total_tasks_count,
        percentage: updated.progress_percentage,
      });
    } catch (error) {
      setToggleError(
        getApiErrorMessage(error, "Could not update task completion.")
      );
    } finally {
      setUpdatingKey(null);
    }
  };

  return (
    <section className="card" aria-labelledby="agent-plan-heading">
      <h2 id="agent-plan-heading">Your Preparation Plan</h2>
      {facts.steps.length > 0 && (
        <p>
          About {formatStudyTime(facts.needed_minutes)} of study, at{" "}
          {formatStudyTime(facts.daily_minutes)} a day. <TimeLeft facts={facts} />
        </p>
      )}
      {progressSummary && progressSummary.total > 0 && (
        <p className="field-hint">
          Preparation progress: {progressSummary.completed} of{" "}
          {progressSummary.total} tasks complete ({progressSummary.percentage}%).
        </p>
      )}
      <p className="field-hint">
        Growwise&apos;s planner sets the order, time and dates. AI only suggests
        what to do for the first skills. Completing tasks tracks study progress
        only and does not raise your verified skill level.
      </p>
      {toggleError && (
        <p className="banner banner-error" role="alert">
          {toggleError}
        </p>
      )}
      {tasks.length === 0 ? (
        <p>
          Nothing is left to do: you meet every requirement that Growwise can
          check.
        </p>
      ) : (
        <ol className="plan-list">
          {tasks.map((task) => {
            const taskKey =
              task.kind === "study" && task.skill_id != null
                ? `study:${task.skill_id}`
                : null;
            return (
              <Task
                key={task.priority}
                task={task}
                model={step.model}
                opportunityId={opportunityId}
                hasTime={facts.available_minutes !== 0}
                isCompleted={Boolean(taskKey && completedKeys.includes(taskKey))}
                isUpdating={Boolean(taskKey && updatingKey === taskKey)}
                onToggle={handleToggle}
              />
            );
          })}
        </ol>
      )}
    </section>
  );
}
