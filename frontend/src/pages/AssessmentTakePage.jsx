import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import AssessmentQuestion from "../components/AssessmentQuestion";
import AssessmentReview from "../components/AssessmentReview";
import {
  getAssessment,
  saveDraftAnswers,
  submitAssessment,
} from "../services/assessmentService";
import { createAnswerSaver } from "../utils/answerSaver";
import { describeAssessment, isAnswered } from "../utils/assessments";
import { getApiErrorMessage } from "../utils/errorMessages";

// Typed answers are saved after a short pause, not on every key.
const TYPING_PAUSE_MS = 600;

const SAVE_MESSAGES = {
  idle: "Your answers are saved as you go, so you can leave and come back.",
  saving: "Saving...",
  saved: "All answers saved.",
};

function toPayload(entries) {
  return [...entries].map(([questionId, answer]) => ({
    assessment_question_id: questionId,
    submitted_answer: answer || null,
  }));
}

export default function AssessmentTakePage() {
  const { id } = useParams();
  // A fresh start for each assessment, so answers never carry over.
  return <TakeAssessment key={id} id={id} />;
}

function TakeAssessment({ id }) {
  const navigate = useNavigate();

  const [assessment, setAssessment] = useState(null);
  const [answers, setAnswers] = useState({});
  // A position in the question list, or its length for the review step.
  const [position, setPosition] = useState(0);
  const [hasMoved, setHasMoved] = useState(false);
  const [saveStatus, setSaveStatus] = useState("idle");
  const [saveError, setSaveError] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const saverRef = useRef(null);

  useEffect(() => {
    const saver = createAnswerSaver({
      send: (unsaved) => saveDraftAnswers(id, toPayload(unsaved)),
      onStatus: (status, error) => {
        setSaveStatus(status);
        if (status === "refused") {
          setSaveError(getApiErrorMessage(error, "Your answers can't be saved."));
        }
      },
    });
    saverRef.current = saver;

    const warnIfUnsaved = (event) => {
      if (saver.hasUnsaved()) event.preventDefault();
    };
    window.addEventListener("beforeunload", warnIfUnsaved);
    return () => {
      window.removeEventListener("beforeunload", warnIfUnsaved);
      saver.close();
    };
  }, [id]);

  useEffect(() => {
    let isMounted = true;

    const loadAssessment = async () => {
      try {
        const data = await getAssessment(id);
        if (!isMounted) return;

        if (data.status === "submitted") {
          navigate(`/assessments/${id}/results`, { replace: true });
          return;
        }

        const firstBlank = data.questions.findIndex(
          (question) => !isAnswered(question.draft_answer)
        );
        setAnswers(
          Object.fromEntries(
            data.questions.map((question) => [
              question.id,
              question.draft_answer ?? "",
            ])
          )
        );
        setPosition(firstBlank === -1 ? data.questions.length : firstBlank);
        setAssessment(data);
      } catch (error) {
        if (isMounted) {
          setErrorMessage(
            getApiErrorMessage(error, "Unable to load this assessment.")
          );
        }
      } finally {
        if (isMounted) setIsLoading(false);
      }
    };

    loadAssessment();
    return () => {
      isMounted = false;
    };
  }, [id, navigate]);

  if (!assessment) {
    return (
      <main className="page-container wide-container">
        <section className="card">
          {isLoading && <p role="status">Loading assessment questions...</p>}
          {errorMessage && (
            <p className="banner banner-error" role="alert">
              {errorMessage}
            </p>
          )}
        </section>
      </main>
    );
  }

  const { questions } = assessment;
  const isReviewing = position === questions.length;
  const question = questions[position];
  const answeredCount = questions.filter((q) => isAnswered(answers[q.id])).length;

  const goTo = (nextPosition) => {
    setHasMoved(true);
    setPosition(nextPosition);
  };

  const handleAnswer = (value) => {
    setAnswers((previous) => ({ ...previous, [question.id]: value }));
    saverRef.current.change(
      question.id,
      value,
      question.question_type === "mcq" ? 0 : TYPING_PAUSE_MS
    );
  };

  const handleSubmit = async () => {
    setErrorMessage("");
    setIsSubmitting(true);
    saverRef.current.pause();
    try {
      await submitAssessment(
        assessment.id,
        toPayload(questions.map((q) => [q.id, answers[q.id]]))
      );
      navigate(`/assessments/${assessment.id}/results`, { replace: true });
    } catch (error) {
      setErrorMessage(
        getApiErrorMessage(error, "Failed to submit assessment answers.")
      );
      setIsSubmitting(false);
      saverRef.current.resume();
    }
  };

  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="assessment-take-heading">
        <h1 id="assessment-take-heading">{describeAssessment(assessment)}</h1>
        <p className="subtitle">
          Attempt #{assessment.attempt_number} · Target level:{" "}
          {assessment.experience_level} · {answeredCount} of {questions.length}{" "}
          answered
        </p>

        <progress
          className="answer-progress"
          aria-label="Questions answered"
          value={answeredCount}
          max={questions.length}
        />
        {SAVE_MESSAGES[saveStatus] && (
          <p className="save-status">{SAVE_MESSAGES[saveStatus]}</p>
        )}
        {saveStatus === "retrying" && (
          <p className="banner banner-error" role="alert">
            Your latest answers are not saved yet. Keep this page open while we
            try again.
          </p>
        )}
        {saveStatus === "refused" && (
          <p className="banner banner-error" role="alert">
            {saveError}
          </p>
        )}

        {assessment.repeated_questions_count > 0 && (
          <p className="banner banner-info">
            {assessment.repeated_questions_count} of {questions.length} questions
            are repeats, marked &quot;Repeat&quot;. They are graded but won&apos;t
            change your skill level.
          </p>
        )}

        <nav aria-label="Questions">
          <ol className="question-map">
            {questions.map((q, index) => (
              <li key={q.id}>
                <button
                  type="button"
                  className={isAnswered(answers[q.id]) ? "is-answered" : undefined}
                  aria-label={`Question ${q.order_index}, ${
                    isAnswered(answers[q.id]) ? "answered" : "blank"
                  }`}
                  aria-current={index === position ? "step" : undefined}
                  disabled={isSubmitting}
                  onClick={() => goTo(index)}
                >
                  {q.order_index}
                </button>
              </li>
            ))}
            <li>
              <button
                type="button"
                aria-current={isReviewing ? "step" : undefined}
                disabled={isSubmitting}
                onClick={() => goTo(questions.length)}
              >
                Review
              </button>
            </li>
          </ol>
        </nav>

        {errorMessage && (
          <p className="banner banner-error" role="alert">
            {errorMessage}
          </p>
        )}

        {isReviewing ? (
          <AssessmentReview
            questions={questions}
            answers={answers}
            isSubmitting={isSubmitting}
            onOpenQuestion={(q) => goTo(questions.indexOf(q))}
            onSubmit={handleSubmit}
          />
        ) : (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              goTo(position + 1);
            }}
          >
            <AssessmentQuestion
              key={question.id}
              question={question}
              total={questions.length}
              answer={answers[question.id]}
              takesFocus={hasMoved}
              onAnswer={handleAnswer}
            />
            <div className="button-row question-nav">
              <button
                type="button"
                className="btn-secondary"
                disabled={position === 0}
                onClick={() => goTo(position - 1)}
              >
                Previous
              </button>
              <button type="submit" className="btn-primary">
                {position === questions.length - 1 ? "Review Answers" : "Next"}
              </button>
            </div>
          </form>
        )}
      </section>
    </main>
  );
}
