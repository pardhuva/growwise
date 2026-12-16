import { useState } from "react";
import { describeAgentError, isUnfinished } from "../../utils/agents";
import AiText from "./AiText";
import SkillSelect from "./SkillSelect";

const MIN_QUESTION_LENGTH = 3;

/** Where an answer comes from. The server decides this by comparing words. */
const BASIS_TEXTS = {
  notes: "Uses a Growwise note, which you can read below.",
  general:
    "Growwise has no note that covers this. It is general knowledge from the AI model, so check it yourself.",
};

function Lesson({ step }) {
  const { skill_name: skill, question, sources, explanation, basis } = step.output;
  if (basis === "refused") {
    return (
      <li className="agent-turn">
        <p className="long-text">
          <strong>You asked about {skill}:</strong> {question}
        </p>
        <p className="banner banner-warning">
          This does not look like a question about {skill}, so the tutor did not answer
          it. If it is one, ask again and name the part of {skill} that you mean.
        </p>
      </li>
    );
  }
  return (
    <li className="agent-turn">
      <p className="long-text">
        <strong>{question ? `You asked about ${skill}:` : skill}</strong> {question}
      </p>
      {explanation ? (
        <AiText model={step.model}>
          <p>{explanation}</p>
          {question && BASIS_TEXTS[basis] && (
            <p className="field-hint">{BASIS_TEXTS[basis]}</p>
          )}
        </AiText>
      ) : (
        <p className="banner banner-warning">
          {describeAgentError(step.error)} Here is what Growwise itself has on this
          skill.
        </p>
      )}
      <details open={!explanation}>
        <summary>From Growwise ({sources.length})</summary>
        {sources.map((source) => (
          <blockquote key={source.title + source.text} className="long-text">
            <strong>{source.title}</strong>
            <br />
            {source.text}
          </blockquote>
        ))}
      </details>
    </li>
  );
}

/** A conversation with the Learning Agent about the job's skills. */
export default function LearningChat({ steps, skills, firstSkillId, isBusy, onAsk }) {
  const [skillId, setSkillId] = useState(firstSkillId);
  const [question, setQuestion] = useState("");
  const turns = steps.filter((step) => step.action === "explain");
  const last = turns.at(-1);
  const asked = question.trim();

  const ask = async (event) => {
    event.preventDefault();
    if (await onAsk(skillId, asked)) setQuestion("");
  };

  return (
    <section className="card" aria-labelledby="learning-heading">
      <h2 id="learning-heading">Learn With Your Tutor</h2>
      <p className="field-hint">
        Growwise has short notes on each skill, and explanations of questions you
        have already answered. The tutor gets the ones that share words with your
        question, and each answer says whether it used one. Everything else is general
        knowledge from the AI model, which nobody has checked. It only answers questions
        about the chosen skill.
      </p>
      <ol className="agent-turns" aria-label="Explanations">
        {turns
          .filter((step) => step.output)
          .map((step) => (
            <Lesson key={step.id} step={step} />
          ))}
      </ol>
      <p role="status">{turns.some(isUnfinished) && "The tutor is writing..."}</p>
      {last?.status === "failed" && (
        <p className="banner banner-error" role="alert">
          {describeAgentError(last.error)} Try asking again.
        </p>
      )}
      <form className="stack-form" onSubmit={ask}>
        <SkillSelect
          id="tutor-skill"
          label="Skill"
          skills={skills}
          value={skillId}
          onChange={setSkillId}
        />
        <div className="form-field">
          <label htmlFor="tutor-question">Your Question</label>
          <textarea
            id="tutor-question"
            rows={3}
            maxLength={500}
            placeholder="For example: can you show me a simple example?"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
          />
        </div>
        <button
          type="submit"
          className="btn-primary"
          disabled={isBusy || (asked !== "" && asked.length < MIN_QUESTION_LENGTH)}
        >
          {asked ? "Ask the Tutor" : "Explain This Skill"}
        </button>
      </form>
    </section>
  );
}
