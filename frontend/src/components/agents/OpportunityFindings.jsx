import { REQUIREMENT_STATUS_LABELS } from "../../utils/opportunities";
import AiText from "./AiText";

/** What the Opportunity Intelligence Agent found. */
export default function OpportunityFindings({ step }) {
  const { facts, summary, focus } = step.output;
  const statusOf = Object.fromEntries(
    facts.skills.map((skill) => [skill.name, skill.status])
  );
  const describe = (finding) => {
    if (finding.skills.length > 1 && finding.skill_match === "any") {
      return `Any one of: ${finding.skills.join(", ")}`;
    }
    // Each skill of a group has its own status.
    const names = finding.skills.map((name) =>
      finding.skills.length > 1 && finding.status !== "unmapped" && statusOf[name]
        ? `${name} (${REQUIREMENT_STATUS_LABELS[statusOf[name]].toLowerCase()})`
        : name
    );
    const label = finding.status === "unmapped" ? "Mentions" : "Skills";
    return `${label}: ${names.join(", ")}`;
  };
  return (
    <section className="card" aria-labelledby="findings-heading">
      <h2 id="findings-heading">What This Job Needs</h2>
      {summary && (
        <AiText model={step.model}>
          <p>{summary}</p>
        </AiText>
      )}
      <h3>Your Requirements</h3>
      <p className="field-hint">
        From the requirements you confirmed and your assessment results. AI
        doesn&apos;t decide these.
      </p>
      <ul className="requirement-list">
        {facts.findings.map((finding) => (
          <li key={finding.requirement_id} className="agent-finding">
            <span className={`badge status-${finding.status}`}>
              {finding.is_checkable
                ? REQUIREMENT_STATUS_LABELS[finding.status]
                : "Check it yourself"}
            </span>
            <span className="badge badge-muted">
              {finding.importance === "required" ? "Required" : "Preferred"}
            </span>
            <span className="long-text">{finding.text}</span>
            {finding.skills.length > 0 && (
              <span className="field-hint">
                {describe(finding)}
              </span>
            )}
          </li>
        ))}
      </ul>
      {focus.length > 0 && (
        <>
          <h3>Why These Skills Matter Here</h3>
          <AiText model={step.model}>
            <ul>
              {focus.map((note) => (
                <li key={note.skill_id}>
                  <strong>{note.skill_name}:</strong> {note.why_it_matters}
                </li>
              ))}
            </ul>
          </AiText>
        </>
      )}
    </section>
  );
}
