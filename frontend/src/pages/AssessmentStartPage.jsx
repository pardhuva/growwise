import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  listMyAssessments,
  previewAssessment,
  startAssessment,
} from "../services/assessmentService";
import {
  getCareerFields,
  getTechnologyPaths,
  getTechnologyPathSkills,
} from "../services/catalogService";
import { getMyProfile } from "../services/profileService";
import { describeAssessment } from "../utils/assessments";
import { getApiErrorMessage, isRequestCanceled } from "../utils/errorMessages";

function describeRepeats({ total_questions, repeated_questions_count }) {
  if (repeated_questions_count === 0) {
    return `All ${total_questions} questions are new to you.`;
  }
  if (repeated_questions_count === total_questions) {
    return `You have already seen every question available for this track, so all ${total_questions} are repeats. They are graded for practice but won't change your skill level.`;
  }
  return `${repeated_questions_count} of ${total_questions} questions are repeats because some skills have no new questions left. Repeats are graded but won't change your skill level.`;
}

export default function AssessmentStartPage() {
  const navigate = useNavigate();

  const [careerFields, setCareerFields] = useState([]);
  const [techPaths, setTechPaths] = useState([]);
  const [pathSkills, setPathSkills] = useState(null);
  const [pastAssessments, setPastAssessments] = useState([]);

  const [selectedFieldId, setSelectedFieldId] = useState("");
  const [selectedPathId, setSelectedPathId] = useState("");
  const [questionCount, setQuestionCount] = useState("12");

  const [isLoading, setIsLoading] = useState(true);
  const [isStarting, setIsStarting] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [inProgressConflict, setInProgressConflict] = useState(null);
  const [previewResult, setPreviewResult] = useState({ key: "", data: null });

  // Results are stored with the choices they describe, so an outdated preview
  // is never shown after the student changes a choice.
  const previewKey =
    selectedFieldId && selectedPathId
      ? [selectedFieldId, selectedPathId, questionCount].join("|")
      : "";
  const isPreviewLoading = previewKey !== "" && previewResult.key !== previewKey;
  const preview = isPreviewLoading ? null : previewResult.data;

  useEffect(() => {
    if (!previewKey) return undefined;
    let isCurrent = true;

    const loadPreview = async () => {
      let data = null;
      try {
        data = await previewAssessment({
          career_field_id: Number(selectedFieldId),
          technology_path_id: Number(selectedPathId),
          question_count: Number(questionCount),
        });
      } catch {
        // The assessment page marks repeats too, so this must not block starting.
      }
      if (isCurrent) setPreviewResult({ key: previewKey, data });
    };

    loadPreview();
    return () => {
      isCurrent = false;
    };
  }, [
    previewKey,
    selectedFieldId,
    selectedPathId,
    questionCount,
  ]);

  useEffect(() => {
    const controller = new AbortController();
    let isMounted = true;

    const loadInitial = async () => {
      try {
        const [fields, assessments] = await Promise.all([
          getCareerFields({ signal: controller.signal }),
          listMyAssessments({ signal: controller.signal }),
        ]);
        if (!isMounted) return;

        setCareerFields(fields);
        setPastAssessments(assessments);

        let defaultFieldId = fields[0]?.id ? String(fields[0].id) : "";
        let defaultPathId = "";

        try {
          const profile = await getMyProfile({
            allowMissing: true,
            signal: controller.signal,
          });
          if (profile?.career_field_id) {
            defaultFieldId = String(profile.career_field_id);
          }
          if (profile?.technology_path_id) {
            defaultPathId = String(profile.technology_path_id);
          }
        } catch (error) {
          if (isRequestCanceled(error)) return;
          // Profile is optional before starting an assessment
        }

        if (!isMounted) return;
        setSelectedFieldId(defaultFieldId);

        if (defaultFieldId) {
          const paths = await getTechnologyPaths(Number(defaultFieldId), {
            signal: controller.signal,
          });
          if (!isMounted) return;
          setTechPaths(paths);

          const resolvedPathId =
            defaultPathId && paths.some((p) => String(p.id) === defaultPathId)
              ? defaultPathId
              : paths[0]?.id
              ? String(paths[0].id)
              : "";
          setSelectedPathId(resolvedPathId);

          if (resolvedPathId) {
            const skillsData = await getTechnologyPathSkills(
              Number(resolvedPathId),
              { signal: controller.signal }
            );
            if (isMounted) setPathSkills(skillsData);
          }
        }
      } catch (error) {
        if (isMounted && !isRequestCanceled(error)) {
          setErrorMessage(
            getApiErrorMessage(error, "Failed to load career catalog.")
          );
        }
      } finally {
        if (isMounted && !controller.signal.aborted) setIsLoading(false);
      }
    };

    loadInitial();
    return () => {
      isMounted = false;
      controller.abort();
    };
  }, []);

  const handleFieldChange = async (event) => {
    const newFieldId = event.target.value;
    setSelectedFieldId(newFieldId);
    setSelectedPathId("");
    setPathSkills(null);
    setErrorMessage("");
    setInProgressConflict(null);

    if (!newFieldId) {
      setTechPaths([]);
      return;
    }

    try {
      const paths = await getTechnologyPaths(Number(newFieldId));
      setTechPaths(paths);
      if (paths[0]?.id) {
        const firstPathId = String(paths[0].id);
        setSelectedPathId(firstPathId);
        const skillsData = await getTechnologyPathSkills(Number(firstPathId));
        setPathSkills(skillsData);
      }
    } catch (error) {
      setErrorMessage(
        getApiErrorMessage(error, "Could not load technology paths.")
      );
    }
  };

  const handlePathChange = async (event) => {
    const newPathId = event.target.value;
    setSelectedPathId(newPathId);
    setPathSkills(null);
    setErrorMessage("");
    setInProgressConflict(null);

    if (!newPathId) return;

    try {
      const skillsData = await getTechnologyPathSkills(Number(newPathId));
      setPathSkills(skillsData);
    } catch (error) {
      setErrorMessage(
        getApiErrorMessage(error, "Could not load skills for this path.")
      );
    }
  };

  const launchAssessment = async (forceNew = false) => {
    setErrorMessage("");
    setInProgressConflict(null);

    if (!selectedFieldId || !selectedPathId) {
      setErrorMessage("Please choose both a career field and technology path.");
      return;
    }

    setIsStarting(true);
    try {
      const created = await startAssessment({
        career_field_id: Number(selectedFieldId),
        technology_path_id: Number(selectedPathId),
        question_count: Number(questionCount),
        force_new: forceNew,
      });
      navigate(`/assessments/${created.id}`);
    } catch (error) {
      if (error?.response?.status === 409) {
        const matchingInProgress = pastAssessments.find(
          (item) =>
            item.status === "in_progress" &&
            item.career_field_id === Number(selectedFieldId) &&
            item.technology_path_id === Number(selectedPathId)
        );
        setInProgressConflict(
          matchingInProgress || { id: null }
        );
      } else {
        setErrorMessage(
          getApiErrorMessage(error, "Failed to start assessment.")
        );
      }
    } finally {
      setIsStarting(false);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    await launchAssessment(false);
  };

  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="assessment-start-heading">
        <h1 id="assessment-start-heading">Skill Assessment</h1>
        <p className="subtitle">
          Each skill gets three new questions, the fewest that can show a level.
          A longer assessment covers more skills. You can take another one for the
          rest.
        </p>

        {isLoading && <p role="status">Loading assessment options...</p>}

        {!isLoading && errorMessage && (
          <p className="banner banner-error" role="alert">
            {errorMessage}
          </p>
        )}

        {inProgressConflict && (
          <div className="banner banner-info" role="alert">
            <p>
              You already have an assessment in progress for this career field
              and technology path.
            </p>
            <div className="button-row">
              {inProgressConflict.id && (
                <Link
                  to={`/assessments/${inProgressConflict.id}`}
                  className="btn-primary inline-link"
                >
                  Resume In-Progress Assessment
                </Link>
              )}
              <button
                type="button"
                className="btn-secondary"
                disabled={isStarting}
                onClick={() => launchAssessment(true)}
              >
                Abandon & Start Fresh
              </button>
            </div>
          </div>
        )}

        {!isLoading && (
          <form onSubmit={handleSubmit} className="stack-form">
            <div className="form-field">
              <label htmlFor="assessment-career-field">Career Field</label>
              <select
                id="assessment-career-field"
                name="career_field_id"
                value={selectedFieldId}
                onChange={handleFieldChange}
                required
              >
                <option value="">Select career field</option>
                {careerFields.map((field) => (
                  <option key={field.id} value={field.id}>
                    {field.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-field">
              <label htmlFor="assessment-tech-path">Technology Path</label>
              <select
                id="assessment-tech-path"
                name="technology_path_id"
                value={selectedPathId}
                onChange={handlePathChange}
                disabled={!selectedFieldId}
                required
              >
                <option value="">Select technology path</option>
                {techPaths.map((path) => (
                  <option key={path.id} value={path.id}>
                    {path.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-field">
              <label htmlFor="assessment-question-count">Assessment Length</label>
              <select
                id="assessment-question-count"
                name="question_count"
                value={questionCount}
                onChange={(e) => setQuestionCount(e.target.value)}
              >
                <option value="6">6 questions (2 skills)</option>
                <option value="12">12 questions (4 skills)</option>
                <option value="18">18 questions (6 skills)</option>
                <option value="30">30 questions (up to 10 skills)</option>
              </select>
            </div>

            {pathSkills && (
              <div className="skills-preview">
                <h2>Targeted Skills</h2>
                <div className="skills-grid">
                  <div>
                    <h3>Common Fundamentals</h3>
                    <ul>
                      {pathSkills.common_skills.map((skill) => (
                        <li key={skill.id}>{skill.name}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <h3>Path-Specific Skills</h3>
                    <ul>
                      {pathSkills.path_specific_skills.map((skill) => (
                        <li key={skill.id}>{skill.name}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>
            )}

            {previewKey && (
              <div className="banner banner-info" role="status">
                {isPreviewLoading && <p>Checking for new questions...</p>}
                {!isPreviewLoading && !preview && (
                  <p>
                    Could not check for repeated questions. Any repeats will be
                    marked in the assessment.
                  </p>
                )}
                {preview && <p>{describeRepeats(preview)}</p>}
                {preview && preview.total_questions < Number(questionCount) && (
                  <p>
                    Only {preview.total_questions} questions are available for
                    this track.
                  </p>
                )}
                {preview && preview.skills_measured.length > 0 && (
                  <p>
                    Answer every question to get a level for{" "}
                    {preview.skills_measured.length} of{" "}
                    {preview.targeted_skills_count} skills:{" "}
                    {preview.skills_measured.join(", ")}.
                  </p>
                )}
                {preview && preview.skills_with_too_few_questions.length > 0 && (
                  <p>
                    Growwise has too few questions to show a level for{" "}
                    {preview.skills_with_too_few_questions.join(", ")}.
                  </p>
                )}
                {preview &&
                  preview.skills_not_covered.length > 0 &&
                  preview.repeated_questions_count < preview.total_questions && (
                    <p>
                      Not in this assessment:{" "}
                      {preview.skills_not_covered.join(", ")}.
                    </p>
                  )}
              </div>
            )}

            <button
              type="submit"
              className="btn-primary"
              disabled={
                isStarting ||
                isPreviewLoading ||
                !selectedFieldId ||
                !selectedPathId
              }
            >
              {isStarting ? "Generating assessment..." : "Start Assessment"}
            </button>
          </form>
        )}
      </section>

      {!isLoading && pastAssessments.length > 0 && (
        <section
          className="card history-card"
          aria-labelledby="assessment-history-heading"
        >
          <h2 id="assessment-history-heading">Your Assessment History</h2>
          <ul className="assessment-history-list">
            {pastAssessments.map((item) => (
              <li key={item.id} className="history-item">
                <div>
                  <strong>
                    {describeAssessment(item)}
                  </strong>
                  <p className="field-hint">
                    Attempt #{item.attempt_number} ·{" "}
                    Status: {item.status}
                    {item.score_percentage !== null
                      ? ` · Score: ${item.score_percentage}%`
                      : ""}
                  </p>
                </div>
                {item.status === "in_progress" ? (
                  <Link
                    to={`/assessments/${item.id}`}
                    className="btn-primary inline-link"
                  >
                    Resume
                  </Link>
                ) : item.status === "submitted" ? (
                  <Link
                    to={`/assessments/${item.id}/results`}
                    className="btn-secondary inline-link"
                  >
                    View Report
                  </Link>
                ) : null}
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}
