import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import CodeText from "../components/CodeText";
import { getAssessment, submitAssessment } from "../services/assessmentService";
import { describeAssessment, formatSkillScope } from "../utils/assessments";
import { getApiErrorMessage } from "../utils/errorMessages";

export default function AssessmentTakePage() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [assessment, setAssessment] = useState(null);
  const [answers, setAnswers] = useState({});
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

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

  const handleAnswerChange = (questionId, value) => {
    setAnswers((prev) => ({
      ...prev,
      [questionId]: value,
    }));
  };

  const answeredCount = assessment
    ? assessment.questions.filter(
        (q) =>
          typeof answers[q.id] === "string" && answers[q.id].trim().length > 0
      ).length
    : 0;

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!assessment) return;

    setErrorMessage("");
    setIsSubmitting(true);

    const payloadAnswers = assessment.questions.map((q) => ({
      assessment_question_id: q.id,
      submitted_answer: answers[q.id] ?? null,
    }));

    try {
      await submitAssessment(assessment.id, payloadAnswers);
      navigate(`/assessments/${assessment.id}/results`, { replace: true });
    } catch (error) {
      setErrorMessage(
        getApiErrorMessage(error, "Failed to submit assessment answers.")
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="assessment-take-heading">
        {isLoading && <p role="status">Loading assessment questions...</p>}

        {!isLoading && errorMessage && !assessment && (
          <p className="banner banner-error" role="alert">
            {errorMessage}
          </p>
        )}

        {!isLoading && assessment && (
          <>
            <div className="assessment-header">
              <div>
                <h1 id="assessment-take-heading">
                  {describeAssessment(assessment)}
                </h1>
                <p className="subtitle">
                  Attempt #{assessment.attempt_number} · Target level:{" "}
                  {assessment.experience_level} · {answeredCount} of{" "}
                  {assessment.total_questions} answered
                </p>
              </div>
            </div>

            {errorMessage && (
              <p className="banner banner-error" role="alert">
                {errorMessage}
              </p>
            )}

            {assessment.repeated_questions_count > 0 && (
              <p className="banner banner-info">
                {assessment.repeated_questions_count} of{" "}
                {assessment.total_questions} questions are repeats, marked below.
                They are graded but won&apos;t change your skill level.
              </p>
            )}

            <form onSubmit={handleSubmit} className="stack-form">
              {assessment.questions.map((q) => (
                <fieldset key={q.id} className="question-card">
                  <legend className="question-legend">
                    Question {q.order_index} of {assessment.total_questions}
                  </legend>

                  <div className="question-meta">
                    <span className="badge">
                      {[formatSkillScope(q.skill_scope), q.skill_name]
                        .filter(Boolean)
                        .join(": ")}
                    </span>
                    <span className="badge badge-muted">{q.topic_name}</span>
                    <span className="badge badge-muted">{q.difficulty}</span>
                    {q.is_repeat && <span className="badge">Repeat</span>}
                  </div>

                  <p className="question-prompt">
                    <CodeText text={q.prompt} />
                  </p>

                  {q.question_type === "mcq" && Array.isArray(q.options) ? (
                    <div className="options-list">
                      {q.options.map((opt) => {
                        const inputId = `q-${q.id}-opt-${opt.key}`;
                        return (
                          <label
                            key={opt.key}
                            htmlFor={inputId}
                            className="option-label"
                          >
                            <input
                              id={inputId}
                              type="radio"
                              name={`question-${q.id}`}
                              value={opt.key}
                              checked={answers[q.id] === opt.key}
                              onChange={(e) =>
                                handleAnswerChange(q.id, e.target.value)
                              }
                            />
                            <span>
                              <strong>{opt.key}.</strong> <CodeText text={opt.text} />
                            </span>
                          </label>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="form-field">
                      <label htmlFor={`q-${q.id}-text`}>Your answer</label>
                      <input
                        id={`q-${q.id}-text`}
                        name={`question-${q.id}`}
                        type="text"
                        maxLength={255}
                        placeholder="Enter concise technical answer"
                        value={answers[q.id] || ""}
                        onChange={(e) =>
                          handleAnswerChange(q.id, e.target.value)
                        }
                      />
                    </div>
                  )}
                </fieldset>
              ))}

              <button
                type="submit"
                className="btn-primary"
                disabled={isSubmitting}
              >
                {isSubmitting ? "Evaluating answers..." : "Submit Assessment"}
              </button>
            </form>
          </>
        )}
      </section>
    </main>
  );
}
