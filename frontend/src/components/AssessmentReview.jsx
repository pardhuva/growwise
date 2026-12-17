import { useEffect, useRef } from "react";
import CodeText from "./CodeText";
import { describeAnswer, isAnswered } from "../utils/assessments";

/** Shows every answer before submitting, and points out the blank ones. */
export default function AssessmentReview({
  questions,
  answers,
  isSubmitting,
  onOpenQuestion,
  onSubmit,
}) {
  const headingRef = useRef(null);

  useEffect(() => {
    headingRef.current.focus();
  }, []);

  const blank = questions.filter((question) => !isAnswered(answers[question.id]));
  const submitLabel = blank.length
    ? `Submit With ${blank.length} Blank`
    : "Submit Assessment";

  return (
    <section aria-labelledby="review-heading">
      <h2 id="review-heading" ref={headingRef} tabIndex={-1}>
        Review Your Answers
      </h2>
      {blank.length > 0 ? (
        <p className="banner banner-warning" role="alert">
          {blank.length === 1 ? "1 question is" : `${blank.length} questions are`}{" "}
          blank. Blank answers count as wrong in your score.
        </p>
      ) : (
        <p>Every question is answered. You can&apos;t change answers after submitting.</p>
      )}

      <ol className="review-list">
        {questions.map((question) => (
          <li key={question.id}>
            <div>
              <p className="review-prompt">
                {question.order_index}. <CodeText text={question.prompt} />
              </p>
              {isAnswered(answers[question.id]) ? (
                <p>
                  Your answer:{" "}
                  <CodeText text={describeAnswer(question, answers[question.id])} />
                </p>
              ) : (
                <p className="review-blank">Blank</p>
              )}
            </div>
            <button
              type="button"
              className="btn-secondary"
              aria-label={`${
                isAnswered(answers[question.id]) ? "Change" : "Answer"
              } question ${question.order_index}`}
              disabled={isSubmitting}
              onClick={() => onOpenQuestion(question)}
            >
              {isAnswered(answers[question.id]) ? "Change" : "Answer"}
            </button>
          </li>
        ))}
      </ol>

      <div className="button-row">
        {blank.length > 0 && (
          <button
            type="button"
            className="btn-primary"
            disabled={isSubmitting}
            onClick={() => onOpenQuestion(blank[0])}
          >
            Go to Blank Question
          </button>
        )}
        <button
          type="button"
          className={blank.length ? "btn-secondary" : "btn-primary"}
          disabled={isSubmitting}
          onClick={onSubmit}
        >
          {isSubmitting ? "Checking answers..." : submitLabel}
        </button>
      </div>
    </section>
  );
}
