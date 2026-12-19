import { useState } from "react";
import { describeAgentError, isUnfinished, withOutput } from "../../utils/agents";
import AiText from "./AiText";
import SkillSelect from "./SkillSelect";

// From the test results in AI_ARCHITECTURE.md. Update both together.
const MEASURED_QUALITY =
  "In our small test the AI judged 29 of 36 key ideas correctly, and most of its mistakes were too generous.";

function Feedback({ step, asked }) {
  const { points, rubric, strengths, missing_concepts: missing, advice } = step.output;
  const source = asked.output.source;
  return (
    <>
      <h4>Your Answer</h4>
      <p className="long-text">{step.input.answer}</p>
      <h4>Feedback</h4>
      <table className="gap-table">
        <caption className="field-hint">
          Practice only. This never changes your skill levels or readiness.
        </caption>
        <thead>
          <tr>
            <th scope="col">Rubric</th>
            <th scope="col">Points</th>
            <th scope="col">Why</th>
          </tr>
        </thead>
        <tbody>
          {rubric.map((item) => (
            <tr key={item.criterion}>
              <th scope="row">{item.criterion}</th>
              <td>
                {item.points} of {item.maximum}
              </td>
              <td>
                {item.explanation}{" "}
                {item.judged_by === "ai" ? "(judged by AI)" : "(counted by a rule)"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <h4>Strengths</h4>
      {strengths.length > 0 ? (
        <ul>
          {strengths.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      ) : (
        <p>Nothing found yet. Use the ideas below and try another question.</p>
      )}
      <h4>Missing Ideas</h4>
      {missing.length > 0 ? (
        <ul>
          {missing.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      ) : (
        <p>None. All {points.length} key ideas were found.</p>
      )}
      <h4>What to Do Next</h4>
      {advice ? (
        <AiText model={step.model}>
          <p>{advice}</p>
        </AiText>
      ) : (
        <p>
          {missing.length > 0 && "Say the missing ideas in your own words. "}
          There is no AI advice this time. {describeAgentError(step.error)}
        </p>
      )}
      <p className="field-hint">
        {source ? (
          <>
            The key ideas were checked against{" "}
            <a href={source} target="_blank" rel="noreferrer">
              this source
            </a>
            .
          </>
        ) : (
          "The key ideas were also written by AI, so check them."
        )}{" "}
        {MEASURED_QUALITY}
      </p>
    </>
  );
}

function Question({ asked, evaluation, isBusy, aiAvailable, onAnswer }) {
  const [answer, setAnswer] = useState("");
  const submit = (event) => {
    event.preventDefault();
    onAnswer(asked.id, answer.trim());
  };

  return (
    <div className="question-card">
      <div className="question-meta">
        <span className="badge">{asked.output.skill_name}</span>
        <span className="badge badge-muted">{asked.output.topic}</span>
        <span className="badge badge-muted">
          {asked.output.source ? "Checked question" : `Asked by AI (${asked.model})`}
        </span>
        {asked.output.is_repeated && (
          <span className="badge status-unverified">Repeated question</span>
        )}
      </div>
      <h3 className="question-prompt long-text">{asked.output.question}</h3>
      {asked.output.is_repeated && asked.output.repeat_reason && (
        <p className="field-hint">{asked.output.repeat_reason}</p>
      )}
      {evaluation?.output ? (
        <Feedback step={evaluation} asked={asked} />
      ) : (
        <form className="stack-form" onSubmit={submit}>
          <div className="form-field">
            <label htmlFor="interview-answer">Your Answer</label>
            <textarea
              id="interview-answer"
              rows={6}
              maxLength={3000}
              value={answer}
              disabled={!aiAvailable}
              onChange={(event) => setAnswer(event.target.value)}
            />
            <span className="field-hint">
              Answer in 3 to 6 sentences, as you would in an interview.
            </span>
          </div>
          {!aiAvailable && (
            <p className="banner banner-warning">
              AI interview grading is unavailable while the AI model is offline.
            </p>
          )}
          {evaluation?.status === "failed" && (
            <p className="banner banner-error" role="alert">
              {describeAgentError(evaluation.error)} Your answer was not judged. Try
              again.
            </p>
          )}
          <p role="status">
            {evaluation &&
              isUnfinished(evaluation) &&
              "The interviewer is reading your answer..."}
          </p>
          <button
            type="submit"
            className="btn-primary"
            disabled={!aiAvailable || isBusy || !answer.trim()}
          >
            Get Feedback
          </button>
        </form>
      )}
    </div>
  );
}

/** A mock interview, one question at a time. */
export default function InterviewPractice({
  steps,
  skills,
  firstSkillId,
  isBusy,
  aiAvailable = true,
  onAskMe,
  onAnswer,
}) {
  const [skillId, setSkillId] = useState(firstSkillId);
  const asks = steps.filter((step) => step.action === "ask");
  const questions = withOutput(steps, "ask");
  // The latest try for each question, because a failed check can be repeated.
  const evaluations = new Map(
    steps
      .filter((step) => step.action === "evaluate")
      .map((step) => [step.input.question_step_id, step])
  );
  const current = questions.at(-1);
  const earlier = questions
    .slice(0, -1)
    .filter((asked) => evaluations.get(asked.id)?.output);

  return (
    <section className="card" aria-labelledby="interview-heading">
      <h2 id="interview-heading">Mock Interview</h2>
      {current && (
        <Question
          key={current.id}
          asked={current}
          evaluation={evaluations.get(current.id)}
          isBusy={isBusy}
          aiAvailable={aiAvailable}
          onAnswer={onAnswer}
        />
      )}
      <p role="status">
        {asks.some(isUnfinished) && "The interviewer is writing a question..."}
      </p>
      {asks.at(-1)?.status === "failed" && (
        <p className="banner banner-error" role="alert">
          {describeAgentError(asks.at(-1).error)} Ask for a question again.
        </p>
      )}
      {!aiAvailable && (
        <p className="banner banner-warning">
          Mock interview question generation and feedback are unavailable while the AI
          model is offline on the server.
        </p>
      )}
      <form
        className="stack-form"
        onSubmit={(event) => {
          event.preventDefault();
          onAskMe(skillId);
        }}
      >
        <SkillSelect
          id="interview-skill"
          label="Skill to Practise"
          skills={skills}
          value={skillId}
          onChange={setSkillId}
        />
        <button
          type="submit"
          className="btn-secondary"
          disabled={!aiAvailable || isBusy}
        >
          {current ? "Ask Me Another Question" : "Ask Me a Question"}
        </button>
      </form>
      {earlier.length > 0 && (
        <details>
          <summary>Earlier questions ({earlier.length})</summary>
          {earlier.map((asked) => (
            <div key={asked.id} className="agent-turn">
              <h3 className="long-text">{asked.output.question}</h3>
              <Feedback step={evaluations.get(asked.id)} asked={asked} />
            </div>
          ))}
        </details>
      )}
    </section>
  );
}
