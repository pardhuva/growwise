import { Fragment, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  answerInterviewer,
  askInterviewer,
  askTutor,
  getAiHealth,
  getWorkspace,
  startAgents,
} from "../../services/agentService";
import { isUnfinished, withOutput } from "../../utils/agents";
import { getApiErrorMessage } from "../../utils/errorMessages";
import { formatTimestamp } from "../../utils/opportunities";
import AgentPlan from "./AgentPlan";
import AgentProgress from "./AgentProgress";
import InterviewPractice from "./InterviewPractice";
import LearningChat from "./LearningChat";
import OpportunityFindings from "./OpportunityFindings";

const POLL_MILLISECONDS = 2000;

/** The four agents' work on one job. */
export default function AgentWorkspace({ opportunityId }) {
  const [data, setData] = useState(null);
  const [aiHealth, setAiHealth] = useState(null);
  const [isSending, setIsSending] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const load = useCallback(
    () =>
      Promise.all([getWorkspace(opportunityId), getAiHealth()]).then(
        ([loaded, health]) => {
          setData(loaded);
          if (health !== null) setAiHealth(health);
          setErrorMessage("");
        },
        (error) =>
          setErrorMessage(
            getApiErrorMessage(error, "Could not load your workspace.")
          )
      ),
    [opportunityId]
  );

  useEffect(() => {
    load();
  }, [load]);

  const run = data?.run;
  const isWorking = run?.status === "running" || (run?.steps.some(isUnfinished) ?? false);
  useEffect(() => {
    if (!isWorking) return undefined;
    const timer = setInterval(load, POLL_MILLISECONDS);
    return () => clearInterval(timer);
  }, [isWorking, load]);

  /** Returns whether it worked, so a form knows if it can be emptied. */
  const attempt = async (action, fallback) => {
    setIsSending(true);
    setErrorMessage("");
    try {
      await action();
      await load();
      return true;
    } catch (error) {
      setErrorMessage(getApiErrorMessage(error, fallback));
      return false;
    } finally {
      setIsSending(false);
    }
  };

  const isBusy = isWorking || isSending;
  const isRunning = run?.status === "running";
  const aiAvailable = aiHealth ? Boolean(aiHealth.available && aiHealth.model_available) : true;
  const findings = run && withOutput(run.steps, "analyse")[0];
  const plan = run && withOutput(run.steps, "plan")[0];
  const skills = findings?.output.facts.skills ?? [];
  // The agents chose this skill to start with.
  const firstSkillId =
    (run && withOutput(run.steps, "explain")[0]?.output.skill_id) ??
    skills[0]?.skill_id;

  const errorBanner = errorMessage && (
    <p className="banner banner-error" role="alert">
      {errorMessage}
    </p>
  );

  return (
    <>
      <section className="card" aria-labelledby="agents-heading">
        <h2 id="agents-heading">Your Agents</h2>
        {!data && !errorMessage && <p>Loading...</p>}
        {data && !aiAvailable && (
          <p className="banner banner-warning" role="status">
            The AI model is currently unavailable on this server. Your deterministic
            opportunity breakdown and preparation plan remain available, while AI
            summaries, AI Tutor answers, and AI-graded interview feedback are
            disabled until the model is online.
          </p>
        )}
        {data && !run && (
          <p>
            {aiAvailable
              ? "Four agents work one after another on this job. One reads your requirements, one plans, one teaches and one interviews you. It takes a few minutes, because the AI model runs on this server and not in the cloud."
              : "Growwise can still build your rules-based breakdown and preparation plan from your confirmed requirements and assessment evidence."}
          </p>
        )}
        {run && <AgentProgress run={run} />}
        <p role="status">
          {isRunning && "The agents are working. Each result appears when it is ready."}
        </p>
        {data?.is_outdated && (
          <p className="banner banner-warning">
            Your requirements or skill levels changed since this run. Run the agents
            again to use the new ones.
          </p>
        )}
        {errorBanner}
        {data && (
          <div className="button-row">
            <button
              type="button"
              className={run ? "btn-secondary" : "btn-primary"}
              disabled={isBusy}
              onClick={() =>
                attempt(() => startAgents(opportunityId), "Could not start the agents.")
              }
            >
              {isRunning
                ? "Working..."
                : !aiAvailable
                  ? run
                    ? "Rebuild Breakdown & Plan"
                    : "Build Breakdown & Plan"
                  : run
                    ? "Run Again"
                    : "Start the Agents"}
            </button>
            <Link
              to={`/opportunities/${opportunityId}`}
              className="btn-secondary button-link"
            >
              Open the Job
            </Link>
          </div>
        )}
        {run && !isRunning && (
          <p className="field-hint">
            Last run on {formatTimestamp(run.created_at)}. Running again starts a new
            conversation and a new interview.
          </p>
        )}
      </section>
      {findings && <OpportunityFindings step={findings} />}
      {plan && <AgentPlan step={plan} opportunityId={opportunityId} />}
      {skills.length > 0 && !isRunning && (
        // A new run starts both of them afresh.
        <Fragment key={run.id}>
          <LearningChat
            steps={run.steps}
            skills={skills}
            firstSkillId={firstSkillId}
            isBusy={isBusy}
            aiAvailable={aiAvailable}
            onAsk={(skillId, question) =>
              attempt(
                () => askTutor(opportunityId, skillId, question),
                "Could not ask the tutor."
              )
            }
          />
          <InterviewPractice
            steps={run.steps}
            skills={skills}
            firstSkillId={firstSkillId}
            isBusy={isBusy}
            aiAvailable={aiAvailable}
            onAskMe={(skillId) =>
              attempt(
                () => askInterviewer(opportunityId, skillId),
                "Could not ask for a question."
              )
            }
            onAnswer={(questionStepId, answer) =>
              attempt(
                () => answerInterviewer(opportunityId, questionStepId, answer),
                "Could not send your answer."
              )
            }
          />
          {/* Repeated here, because the one above is far from these forms. */}
          {errorBanner}
        </Fragment>
      )}
    </>
  );
}
