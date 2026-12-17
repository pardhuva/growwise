import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import JobPicker from "../components/JobPicker";
import { checkResume } from "../services/opportunityService";
import { getApiErrorMessage } from "../utils/errorMessages";

const MAX_LENGTH = 20000;

const IN_RESUME = {
  met: "On your resume, and your results support it.",
  gap: "On your resume, but your results show a gap. Study it before an interview.",
  unverified: "On your resume, but you have not shown it here yet. Take an assessment.",
};
const NOT_IN_RESUME = {
  met: "Your results support it, but your resume does not name it. Add it.",
  gap: "Not on your resume, and your results show a gap. Study it first.",
  unverified: "Not on your resume. Add it only if you have really used it.",
};

function SkillRow({ skill }) {
  const advice = (skill.in_resume ? IN_RESUME : NOT_IN_RESUME)[skill.status];
  return (
    <li className="history-item">
      <div>
        <strong>{skill.skill_name}</strong>
        <div className="field-hint">{advice}</div>
      </div>
      <div className="question-meta">
        <span className={`badge status-${skill.status}`}>
          {{ met: "Shown", gap: "Gap", unverified: "Not shown yet" }[skill.status]}
        </span>
        {skill.importance && (
          <span className="badge badge-muted">
            {skill.importance === "required" ? "Required" : "Preferred"}
            {skill.is_alternative && ", one of several"}
          </span>
        )}
      </div>
    </li>
  );
}

function Result({ result, opportunityId }) {
  const needed = result.skills.filter((skill) => skill.importance);
  const others = result.skills.filter((skill) => !skill.importance);
  const uncovered = result.uncovered_requirements;
  return (
    <section className="card" aria-labelledby="resume-result-heading">
      <h2 id="resume-result-heading">Your Resume and This Job</h2>
      {needed.length > 0 && (
        <>
          <h3>Skills the Job Needs</h3>
          <p>
            Your resume names {needed.filter((skill) => skill.in_resume).length} of{" "}
            {needed.length}.
          </p>
          <ul className="assessment-history-list">
            {needed.map((skill) => (
              <SkillRow key={skill.skill_id} skill={skill} />
            ))}
          </ul>
        </>
      )}
      {needed.length === 0 && uncovered.length === 0 && (
        <p>
          This job has no requirements yet.{" "}
          <Link to={`/opportunities/${opportunityId}`}>Add them first</Link>.
        </p>
      )}
      {uncovered.length > 0 && (
        <>
          <h3>Compare These Yourself</h3>
          <p>Growwise has no skill for these requirements.</p>
          <ul>
            {uncovered.map((text) => (
              <li key={text} className="long-text">
                {text}
              </li>
            ))}
          </ul>
        </>
      )}
      {others.length > 0 && (
        <>
          <h3>Other Skills on Your Resume</h3>
          <ul className="assessment-history-list">
            {others.map((skill) => (
              <SkillRow key={skill.skill_id} skill={skill} />
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

function ResumeCheck({ opportunityId }) {
  const [text, setText] = useState("");
  const [result, setResult] = useState(null);
  const [isChecking, setIsChecking] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const submit = async (event) => {
    event.preventDefault();
    setIsChecking(true);
    setErrorMessage("");
    setResult(null);
    try {
      setResult(await checkResume(opportunityId, text));
    } catch (error) {
      setErrorMessage(getApiErrorMessage(error, "Could not check your resume."));
    } finally {
      setIsChecking(false);
    }
  };

  return (
    <>
      <section className="card">
        <form className="stack-form" onSubmit={submit}>
          <div className="form-field">
            <label htmlFor="resume-text">Resume Text</label>
            <textarea
              id="resume-text"
              rows={12}
              maxLength={MAX_LENGTH}
              value={text}
              onChange={(event) => setText(event.target.value)}
              aria-describedby="resume-hint"
            />
            <p id="resume-hint" className="field-hint">
              Your text is not saved. The check only looks for the names of skills
              Growwise knows, so it can miss other spellings and can't judge how well you
              describe your work.
            </p>
          </div>
          {errorMessage && (
            <p className="banner banner-error" role="alert">
              {errorMessage}
            </p>
          )}
          <button
            type="submit"
            className="btn-primary"
            disabled={isChecking || !text.trim()}
          >
            {isChecking ? "Checking..." : "Check Resume"}
          </button>
        </form>
      </section>
      {result && <Result result={result} opportunityId={opportunityId} />}
    </>
  );
}

export default function ResumePage() {
  const { id } = useParams();
  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="resume-heading">
        <h1 id="resume-heading">Resume Check</h1>
        <p className="subtitle">
          See which skills a job needs, which your resume names, and which your
          assessments support. No AI is used.
        </p>
        <JobPicker id={id} path="/resume" />
      </section>
      {id && <ResumeCheck key={id} opportunityId={id} />}
    </main>
  );
}
