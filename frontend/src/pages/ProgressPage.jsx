import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getProgressHistory,
  getRevisionRecommendations,
  getSkillDetail,
  getSkillIntelligence,
} from "../services/intelligenceService";
import { formatSkillScope } from "../utils/assessments";
import { getApiErrorMessage, isRequestCanceled } from "../utils/errorMessages";
import { formatBand, formatProficiency } from "../utils/proficiency";

function formatHistoryScore(score, band) {
  return score !== null ? `${score}% (${formatBand(band)})` : formatBand(band);
}

/** The details open far below the button, so bring them to the student. */
function showDetail(element) {
  element?.scrollIntoView?.({ block: "center" });
  element?.focus({ preventScroll: true });
}

export default function ProgressPage() {
  const [overview, setOverview] = useState(null);
  const [recommendations, setRecommendations] = useState([]);
  const [history, setHistory] = useState([]);
  const [selectedSkillDetail, setSelectedSkillDetail] = useState(null);
  const [loadingSkillId, setLoadingSkillId] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState("");
  const [detailErrorMessage, setDetailErrorMessage] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    let isMounted = true;

    const loadIntelligence = async () => {
      try {
        const [skillsData, recsData, progressData] = await Promise.all([
          getSkillIntelligence({ signal: controller.signal }),
          getRevisionRecommendations({ signal: controller.signal }),
          getProgressHistory(null, { signal: controller.signal }),
        ]);
        if (!isMounted) return;
        setOverview(skillsData);
        setRecommendations(recsData);
        setHistory(progressData.history || []);
      } catch (error) {
        if (isMounted && !isRequestCanceled(error)) {
          setErrorMessage(
            getApiErrorMessage(error, "Unable to load your skill intelligence.")
          );
        }
      } finally {
        if (isMounted && !controller.signal.aborted) setIsLoading(false);
      }
    };

    loadIntelligence();
    return () => {
      isMounted = false;
      controller.abort();
    };
  }, []);

  const handleInspectSkill = async (skillId) => {
    setDetailErrorMessage("");
    if (selectedSkillDetail?.skill?.skill_id === skillId) {
      setSelectedSkillDetail(null);
      return;
    }

    setLoadingSkillId(skillId);
    try {
      const detail = await getSkillDetail(skillId);
      setSelectedSkillDetail(detail);
    } catch (error) {
      setDetailErrorMessage(
        getApiErrorMessage(error, "Unable to load topic evidence for skill.")
      );
    } finally {
      setLoadingSkillId(null);
    }
  };

  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="progress-heading">
        <h1 id="progress-heading">Student Intelligence & Progress</h1>
        <p className="subtitle">
          Evidence-based skill proficiency, confidence, freshness, and topic
          weaknesses across your learning history.
        </p>

        {isLoading && <p role="status">Loading skill intelligence...</p>}

        {!isLoading && errorMessage && (
          <p className="banner banner-error" role="alert">
            {errorMessage}
          </p>
        )}

        {!isLoading && overview && (
          <>
            <div className="score-summary-grid">
              <div className="metric-box">
                <span className="metric-label">Total Tracked Skills</span>
                <strong className="metric-value">
                  {overview.summary.total_skills}
                </strong>
                <span className="field-hint">
                  Strong: {overview.summary.strong_count} · Moderate:{" "}
                  {overview.summary.moderate_count}
                </span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Skills Needing Attention</span>
                <strong className="metric-value">
                  {overview.summary.needs_improvement_count +
                    overview.summary.developing_count}
                </strong>
                <span className="field-hint">
                  Needs improvement: {overview.summary.needs_improvement_count} ·
                  Developing: {overview.summary.developing_count}
                </span>
              </div>
              <div className="metric-box">
                <span className="metric-label">Unverified Skills</span>
                <strong className="metric-value">
                  {overview.summary.insufficient_evidence_count +
                    overview.summary.untested_count}
                </strong>
                <span className="field-hint">
                  Not enough evidence:{" "}
                  {overview.summary.insufficient_evidence_count} · Untested:{" "}
                  {overview.summary.untested_count}
                </span>
              </div>
            </div>

            {overview.skills.length === 0 ? (
              <div className="banner banner-info">
                <p>
                  No skill intelligence recorded yet. Complete an initial
                  assessment to generate your baseline skill profile.
                </p>
                <Link to="/assessments/new" className="btn-primary inline-link">
                  Start Initial Assessment
                </Link>
              </div>
            ) : (
              <>
                <div className="gap-report-box">
                  <h2>Revision Recommendations</h2>
                  {recommendations.length === 0 ? (
                    <p className="banner banner-success">
                      All assessed skills look strong and fresh right now.
                    </p>
                  ) : (
                    <ul className="assessment-history-list">
                      {recommendations.map((rec) => (
                        <li key={rec.skill_id} className="history-item">
                          <div>
                            <strong>
                              {rec.skill_name} ({rec.priority_level} priority)
                            </strong>
                            <p className="field-hint">{rec.reason}</p>
                          </div>
                          <button
                            type="button"
                            className="btn-secondary"
                            disabled={loadingSkillId === rec.skill_id}
                            onClick={() => handleInspectSkill(rec.skill_id)}
                          >
                            {loadingSkillId === rec.skill_id
                              ? "Loading..."
                              : selectedSkillDetail?.skill?.skill_id ===
                                rec.skill_id
                              ? "Hide Topics"
                              : "Inspect Topics"}
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <h2>Skill Proficiency Overview</h2>
                <div className="profile-list">
                  {overview.skills.map((skill) => (
                    <div key={skill.skill_id}>
                      <dt>
                        {skill.skill_name}
                        {skill.skill_scope
                          ? ` (${formatSkillScope(skill.skill_scope)})`
                          : ""}
                      </dt>
                      <dd>
                        {formatProficiency({
                          score: skill.proficiency_score,
                          correct: skill.correct_questions_count,
                          total: skill.graded_questions_count,
                          band: skill.proficiency_band,
                          isProvisional: skill.is_provisional,
                        })}
                      </dd>
                      <p className="field-hint">
                        Confidence: {skill.confidence_level} (
                        {skill.confidence_score}) · Freshness:{" "}
                        {skill.freshness_status}
                      </p>
                      {skill.weak_topics.length > 0 && (
                        <p className="field-hint">
                          Weak topics: {skill.weak_topics.join(", ")}
                        </p>
                      )}
                      <button
                        type="button"
                        className="btn-secondary"
                        style={{ marginTop: "0.5rem" }}
                        disabled={loadingSkillId === skill.skill_id}
                        onClick={() => handleInspectSkill(skill.skill_id)}
                      >
                        {loadingSkillId === skill.skill_id
                          ? "Loading..."
                          : selectedSkillDetail?.skill?.skill_id ===
                            skill.skill_id
                          ? "Hide Topic Evidence"
                          : "View Topic Evidence"}
                      </button>
                    </div>
                  ))}
                </div>

                {detailErrorMessage && (
                  <p className="banner banner-error" role="alert">
                    {detailErrorMessage}
                  </p>
                )}

                {selectedSkillDetail && (
                  <section
                    key={selectedSkillDetail.skill.skill_id}
                    ref={showDetail}
                    tabIndex={-1}
                    className="gap-report-box"
                    aria-labelledby="topic-evidence-heading"
                  >
                    <h2 id="topic-evidence-heading">
                      Topic Evidence: {selectedSkillDetail.skill.skill_name}
                    </h2>
                    {selectedSkillDetail.topic_evidence.length === 0 ? (
                      <p className="field-hint">
                        No topic-level evidence recorded for this skill yet.
                      </p>
                    ) : (
                      <ul className="assessment-history-list">
                        {selectedSkillDetail.topic_evidence.map((topic) => (
                          <li key={topic.topic_id} className="history-item">
                            <div>
                              <strong>{topic.topic_name}</strong>
                              <p className="field-hint">
                                {topic.questions_correct}/
                                {topic.questions_total} correct
                                {topic.accuracy_percentage !== null
                                  ? ` (${topic.accuracy_percentage}%)`
                                  : ""}
                                {topic.repeated_mistakes
                                  ? topic.sessions_with_mistakes !== undefined
                                    ? ` · Repeated mistakes (${topic.sessions_with_mistakes} sessions)`
                                    : " · Repeated mistakes"
                                  : ""}
                                {topic.multiple_mistakes_in_session
                                  ? " · Multiple mistakes in a session"
                                  : ""}
                                {topic.needs_revision
                                  ? " · Needs revision"
                                  : " · On track"}
                              </p>
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </section>
                )}

                <h2>Progress History</h2>
                {history.length === 0 ? (
                  <p className="field-hint">No proficiency changes recorded yet.</p>
                ) : (
                  <ul className="assessment-history-list">
                    {history.map((entry) => (
                      <li key={entry.id} className="history-item">
                        <div>
                          <strong>{entry.skill_name}</strong>
                          <p className="field-hint">
                            {entry.previous_band !== "untested"
                              ? formatHistoryScore(
                                  entry.previous_score,
                                  entry.previous_band
                                )
                              : "Initial"}{" "}
                            → {formatHistoryScore(entry.new_score, entry.new_band)}{" "}
                            ·{" "}
                            {entry.summary_reason}
                          </p>
                        </div>
                        <span className="badge badge-muted">
                          Confidence: {entry.confidence_after}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </>
            )}
          </>
        )}
      </section>
    </main>
  );
}
