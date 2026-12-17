import { useState } from "react";
import { describeAgentError, isUnfinished } from "../../utils/agents";
import AiText from "./AiText";
import SkillSelect from "./SkillSelect";

const MIN_QUESTION_LENGTH = 3;

/** Where an answer comes from. The server decides this by comparing words. */
const BASIS_TEXTS = {
  notes: "Stays close to the Growwise note above. If they disagree, trust the note.",
  general:
    "Growwise has no note that covers this. It is general knowledge from the AI model, so check it yourself.",
};

/** A question the student already answered. Growwise wrote it, not the AI model. */
function SupportingNote({ note }) {
  return (
    <section className="tutor-note" aria-label="Growwise note">
      <span className="badge">Checked Growwise note</span>
      <p className="long-text">{note.question}</p>
      <p className="long-text">
        <strong>{note.answer}</strong>
      </p>
      <p className="long-text">{note.text}</p>
    </section>
  );
}

function Lesson({ step }) {
  const { skill_name: skill, question, sources, explanation, basis } = step.output;
  // Both are missing in answers from before 2026-12-17.
  const { note = null, to_check: toCheck = [] } = step.output;
  // The old answers that used a note only have it in the list below.
  const basisText =
    basis === "notes" && !note
      ? "Uses a Growwise note, which you can read below."
      : basis === "general" && note
        ? "The AI model added its own knowledge here. Trust the Growwise note above."
        : BASIS_TEXTS[basis];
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
      {note && <SupportingNote note={note} />}
      {explanation ? (
        <AiText model={step.model}>
          <p>{explanation}</p>
          {question && basisText && <p className="field-hint">{basisText}</p>}
          {toCheck.length > 0 && (
            <p className="field-hint">
              <strong>Check before you use it:</strong> {toCheck.join(", ")}. No Growwise
              note confirms {toCheck.length === 1 ? "this detail" : "these details"}, so
              look in the official documentation.
            </p>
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
        have already answered. The note that fits your question best is shown above the
        answer. The answer itself is written by an AI model and can be wrong, even next
        to a note. It only answers questions about the chosen skill.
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
