import { AGENTS, describeAgentError } from "../../utils/agents";

const STATUSES = {
  pending: ["Waiting", "badge-muted"],
  running: ["Working...", ""],
  completed: ["Done", "status-met"],
  partial: ["AI part failed", "status-unverified"],
  failed: ["Failed", "status-gap"],
  skipped: ["Not needed", "badge-muted"],
};

/** How each of the four agents is doing in the current run. */
export default function AgentProgress({ run }) {
  return (
    <ol className="agent-list" aria-label="Agents">
      {AGENTS.map((agent, index) => {
        const step = run.steps[index];
        const [label, style] = STATUSES[step.status];
        return (
          <li key={agent.key} className="agent-item">
            <span className={`badge ${style}`}>{label}</span>
            <strong>{agent.name}</strong>
            <span className="field-hint">{agent.task}</span>
            {step.error && (
              <span className="agent-error">
                {describeAgentError(step.error)}
                {step.status === "partial" &&
                  " You can still see what Growwise itself knows."}
              </span>
            )}
          </li>
        );
      })}
    </ol>
  );
}
