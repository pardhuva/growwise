import { useEffect, useRef } from "react";
import CodeText from "./CodeText";

/** One question. Moving to it puts the keyboard and screen reader on it. */
export default function AssessmentQuestion({
  question,
  total,
  answer,
  takesFocus,
  onAnswer,
}) {
  const fieldsetRef = useRef(null);

  useEffect(() => {
    if (takesFocus) fieldsetRef.current.focus();
  }, [takesFocus]);

  const isChoice =
    question.question_type === "mcq" && Array.isArray(question.options);

  return (
    <fieldset ref={fieldsetRef} tabIndex={-1} className="question-card">
      <legend className="question-legend">
        Question {question.order_index} of {total}
      </legend>

      <div className="question-meta">
        <span className="badge">{question.skill_name}</span>
        <span className="badge badge-muted">{question.difficulty}</span>
        {question.is_repeat && <span className="badge">Repeat</span>}
      </div>

      <p className="question-prompt">
        <CodeText text={question.prompt} />
      </p>

      {isChoice ? (
        <>
          <div className="options-list">
            {question.options.map((option) => (
              <label key={option.key} className="option-label">
                <input
                  type="radio"
                  name={`question-${question.id}`}
                  value={option.key}
                  checked={answer === option.key}
                  onChange={(event) => onAnswer(event.target.value)}
                />
                <span>
                  <strong>{option.key}.</strong> <CodeText text={option.text} />
                </span>
              </label>
            ))}
          </div>
          {answer && (
            <div className="button-row">
              <button
                type="button"
                className="btn-secondary"
                onClick={() => onAnswer("")}
              >
                Clear answer
              </button>
            </div>
          )}
        </>
      ) : (
        <div className="form-field">
          <label htmlFor={`question-${question.id}`}>Your answer</label>
          <input
            id={`question-${question.id}`}
            type="text"
            maxLength={255}
            autoComplete="off"
            placeholder="A word or short phrase"
            value={answer}
            onChange={(event) => onAnswer(event.target.value)}
          />
        </div>
      )}
    </fieldset>
  );
}
