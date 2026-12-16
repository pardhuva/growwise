import { Link } from "react-router-dom";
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

function Task({ task, model, opportunityId, hasTime }) {
  return (
    <li className="plan-step">
      <strong className="long-text">{task.title}</strong>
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
            {task.activities.map((activity) => (
              <li key={activity.text}>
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
  return (
    <section className="card" aria-labelledby="agent-plan-heading">
      <h2 id="agent-plan-heading">Your Preparation Plan</h2>
      {facts.steps.length > 0 && (
        <p>
          About {formatStudyTime(facts.needed_minutes)} of study, at{" "}
          {formatStudyTime(facts.daily_minutes)} a day. <TimeLeft facts={facts} />
        </p>
      )}
      <p className="field-hint">
        Growwise&apos;s planner sets the order, time and dates. AI only suggests
        what to do for the first skills.
      </p>
      {tasks.length === 0 ? (
        <p>
          Nothing is left to do: you meet every requirement that Growwise can
          check.
        </p>
      ) : (
        <ol className="plan-list">
          {tasks.map((task) => (
            <Task
              key={task.priority}
              task={task}
              model={step.model}
              opportunityId={opportunityId}
              hasTime={facts.available_minutes !== 0}
            />
          ))}
        </ol>
      )}
    </section>
  );
}
