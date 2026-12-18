import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import CodeText from "../components/CodeText";
import { getAssessmentResults } from "../services/assessmentService";
import {
  describeAnswer,
  describeAssessment,
  formatSkillScope,
  isAnswered,
} from "../utils/assessments";
import { getApiErrorMessage, isRequestCanceled } from "../utils/errorMessages";
import { formatBand, formatProficiency } from "../utils/proficiency";

export default function AssessmentResultPage() {
  const { id } = useParams();

  const [results, setResults] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    let isMounted = true;

    const loadResults = async () => {
      try {
        const data = await getAssessmentResults(id, {
          signal: controller.signal,
        });
        if (isMounted) setResults(data);
      } catch (error) {
        if (isMounted && !isRequestCanceled(error)) {
          setErrorMessage(
            getApiErrorMessage(error, "Unable to load assessment results.")
          );
        }
      } finally {
        if (isMounted && !controller.signal.aborted) setIsLoading(false);
      }
    };

    loadResults();
    return () => {
      isMounted = false;
      controller.abort();
    };
  }, [id]);

  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="results-heading">
        {isLoading && <p role="status">Loading assessment results...</p>}

        {!isLoading && errorMessage && (
          <p className="banner banner-error" role="alert">
            {errorMessage}
          </p>
        )}

        {!isLoading && results && (
          <>
            <h1 id="results-heading">Assessment & Skill Gap Report</h1>
            <p className="subtitle">
              {describeAssessment(results.assessment)} (Attempt #
              {results.assessment.attempt_number})
            </p>

            <div className="score-summary-grid">
              <div className="metric-box">
                <span className="metric-label">Overall Score</span>
                <strong className="metric-value">
                  {results.assessment.score_percentage}%
                </strong>
                <span className="field-hint">
                  {results.assessment.correct_count} /{" "}
                  {results.assessment.total_questions} correct · New answers:{" "}
                  {formatBand(results.skill_gap_report.overall_proficiency_band)}
                </span>
              </div>

              {!results.assessment.focus_label && (
                <>
                  <div className="metric-box">
                    <span className="metric-label">Common Backend Skills</span>
                    <strong className="metric-value">
                      {results.skill_gap_report.common_skills_score !== null
                        ? `${results.skill_gap_report.common_skills_score}%`
                        : "N/A"}
                    </strong>
                  </div>

                  <div className="metric-box">
                    <span className="metric-label">Path-Specific Skills</span>
                    <strong className="metric-value">
                      {results.skill_gap_report.path_specific_skills_score !==
                      null
                        ? `${results.skill_gap_report.path_specific_skills_score}%`
                        : "N/A"}
                    </strong>
                  </div>
                </>
              )}
            </div>

            <p className="field-hint">
              Overall Score counts all {results.assessment.total_questions}{" "}
              questions in this attempt (skipped and repeated questions count
              as not scored correct here). Skill proficiency bands (Needs
              Improvement &lt;50%, Developing 50–69%, Moderate 70–84%, Strong
              &ge;85%) use only new, answered questions once a skill has at
              least 2 counted answers.
            </p>

            <div className="gap-report-box">
              <h2>Skill Gap Summary</h2>
              {results.skill_gap_report.gap_skills.length > 0 ||
              (results.skill_gap_report.developing_skills?.length ?? 0) > 0 ? (
                <div className="banner banner-error">
                  {results.skill_gap_report.gap_skills.length > 0 && (
                    <p>
                      <strong>Priority Gaps (&lt;50%):</strong>{" "}
                      {results.skill_gap_report.gap_skills.join(", ")}
                    </p>
                  )}
                  {(results.skill_gap_report.developing_skills?.length ?? 0) >
                    0 && (
                    <p>
                      <strong>Developing Skills (50–69%):</strong>{" "}
                      {results.skill_gap_report.developing_skills.join(", ")}
                    </p>
                  )}
                </div>
              ) : results.skill_gap_report.insufficient_evidence_skills.length >
                0 ? (
                <p className="banner banner-info">
                  Not enough new answers to confirm skill gaps yet.
                </p>
              ) : (
                <p className="banner banner-success">
                  No skill gaps found in the skills of this assessment.
                </p>
              )}

              {results.skill_gap_report.insufficient_evidence_skills.length >
                0 && (
                <p>
                  <strong>Not Enough Evidence Yet:</strong>{" "}
                  {results.skill_gap_report.insufficient_evidence_skills.join(
                    ", "
                  )}
                </p>
              )}

              {results.skill_gap_report.strong_skills.length > 0 && (
                <p>
                  <strong>Strong Skills:</strong>{" "}
                  {results.skill_gap_report.strong_skills.join(", ")}
                </p>
              )}

              {results.skill_gap_report.moderate_skills.length > 0 && (
                <p>
                  <strong>Moderate Skills:</strong>{" "}
                  {results.skill_gap_report.moderate_skills.join(", ")}
                </p>
              )}

              {results.skill_gap_report.untested_skills.length > 0 && (
                <p className="field-hint">
                  <strong>Not in This Assessment:</strong>{" "}
                  {results.skill_gap_report.untested_skills.join(", ")}
                </p>
              )}

              <h3>Recommended Next Steps</h3>
              <ul>
                {results.skill_gap_report.recommended_next_steps.map(
                  (step, idx) => (
                    <li key={`${step}-${idx}`}>{step}</li>
                  )
                )}
              </ul>
            </div>

            <h2>Skill-Wise Performance</h2>
            <div className="profile-list">
              {results.skill_results.map((skill) => (
                <div key={skill.skill_id}>
                  <dt>
                    {skill.skill_name}
                    {formatSkillScope(skill.skill_scope) &&
                      ` (${formatSkillScope(skill.skill_scope)})`}
                  </dt>
                  <dd>
                    {formatProficiency({
                      score: skill.score_percentage,
                      correct: skill.evidence_correct_count,
                      total: skill.evidence_questions_count,
                      band: skill.proficiency_band,
                      isProvisional: skill.is_provisional,
                    })}
                    {skill.is_gap ? " · Gap" : ""}
                  </dd>
                  {skill.evidence_questions_count < skill.total_questions && (
                    <p className="field-hint">
                      This attempt: {skill.correct_count} of{" "}
                      {skill.total_questions} correct,{" "}
                      {skill.evidence_questions_count} counted as new evidence.
                      Blank and repeated questions are not used to judge
                      proficiency.
                    </p>
                  )}
                </div>
              ))}
            </div>

            <h2>Question Review</h2>
            <div className="stack-form">
              {results.question_reviews.map((item) => {
                const answered = isAnswered(item.submitted_answer);
                const outcomeLabel = item.is_correct
                  ? "Correct"
                  : answered
                  ? "Incorrect"
                  : "Skipped (blank)";

                return (
                  <article
                    key={item.assessment_question_id}
                    className={`question-card ${
                      item.is_correct ? "review-correct" : "review-incorrect"
                    }`}
                  >
                    <div className="question-meta">
                      <span className="badge">Q{item.order_index}</span>
                      <span className="badge badge-muted">{item.skill_name}</span>
                      <span className="badge badge-muted">{item.topic_name}</span>
                      <span className="badge">{outcomeLabel}</span>
                      {item.is_repeat && <span className="badge">Repeat</span>}
                    </div>
                    <p className="question-prompt">
                      <CodeText text={item.prompt} />
                    </p>
                    <p>
                      <strong>Your Answer:</strong>{" "}
                      <CodeText text={describeAnswer(item, item.submitted_answer)} />
                    </p>
                    <p>
                      <strong>Expected Answer:</strong>{" "}
                      <CodeText text={describeAnswer(item, item.correct_answer)} />
                    </p>
                    {item.explanation && (
                      <p className="field-hint">
                        <strong>Explanation:</strong>{" "}
                        <CodeText text={item.explanation} />
                      </p>
                    )}
                  </article>
                );
              })}
            </div>

            <div className="button-row" style={{ marginTop: "1.5rem" }}>
              {results.assessment.opportunity_id && (
                <Link
                  to={`/opportunities/${results.assessment.opportunity_id}`}
                  className="btn-primary inline-link"
                >
                  See Readiness for This Job
                </Link>
              )}
              <Link to="/progress" className="btn-primary inline-link">
                View Skill Intelligence & Progress
              </Link>
              <Link to="/assessments/new" className="btn-secondary inline-link">
                Take Another Assessment
              </Link>
              <Link to="/dashboard" className="btn-secondary inline-link">
                Back to Dashboard
              </Link>
            </div>
          </>
        )}
      </section>
    </main>
  );
}
