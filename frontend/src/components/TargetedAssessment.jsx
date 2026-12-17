import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useScrollToHash } from "../hooks/useScrollToHash";
import {
  listMyAssessments,
  startTargetedAssessment,
} from "../services/assessmentService";
import { getApiErrorMessage } from "../utils/errorMessages";

const REASONS = {
  already_met: "already met, so left out",
  no_new_questions: "no new questions left in the question bank",
  over_limit: "left for your next assessment",
};

/** Explain and start an assessment of the skills this job asks for. */
export default function TargetedAssessment({ opportunityId, preview }) {
  const navigate = useNavigate();
  const [isStarting, setIsStarting] = useState(false);
  const sectionRef = useScrollToHash("assessment", true);
  const [errorMessage, setErrorMessage] = useState("");
  const [unfinished, setUnfinished] = useState(null);

  const start = async (forceNew) => {
    setIsStarting(true);
    setErrorMessage("");
    try {
      const created = await startTargetedAssessment(opportunityId, {
        force_new: forceNew,
      });
      navigate(`/assessments/${created.id}`);
    } catch (error) {
      if (error?.response?.status === 409) {
        const mine = await listMyAssessments().catch(() => []);
        setUnfinished({
          id: mine.find(
            (item) =>
              item.opportunity_id === Number(opportunityId) &&
              item.status === "in_progress"
          )?.id,
        });
      } else {
        setErrorMessage(
          getApiErrorMessage(error, "Could not start this assessment.")
        );
      }
      setIsStarting(false);
    }
  };

  const included = preview.skills.filter((s) => s.decision === "included");
  const leftOut = preview.skills.filter((s) => s.decision !== "included");
  const retakes = included.filter((skill) => skill.status === "gap");
  const thin = included.filter((skill) => !skill.can_reach_level);

  return (
    <section
      ref={sectionRef}
      className="targeted-assessment"
      aria-labelledby="targeted-heading"
    >
      <h2 id="targeted-heading">Check Your Skills for This Job</h2>
      {preview.skills.length === 0 ? (
        <p>Add requirements with linked skills to get an assessment for this job.</p>
      ) : (
        <>
          {included.length > 0 ? (
            <p>
              {preview.total_questions} new questions on{" "}
              {included.map((skill) => skill.skill_name).join(", ")}. Results update
              your skill profile, so they count for every job you save.
            </p>
          ) : (
            <p>There is nothing new to assess for this job right now.</p>
          )}
          {retakes.length > 0 && (
            <p className="field-hint">
              Study first: each question counts only once.{" "}
              {retakes
                .map(
                  (skill) =>
                    `${skill.skill_name} has ${skill.new_questions_left} new ${
                      skill.new_questions_left === 1 ? "question" : "questions"
                    } left`
                )
                .join(", ")}
              .
            </p>
          )}
          {thin.length > 0 && (
            <p className="field-hint">
              Growwise has too few questions to show a level for{" "}
              {thin.map((skill) => skill.skill_name).join(", ")} yet.
            </p>
          )}
          {leftOut.length > 0 && (
            <ul className="field-hint">
              {leftOut.map((skill) => (
                <li key={skill.skill_id}>
                  {skill.skill_name}: {REASONS[skill.decision]}
                </li>
              ))}
            </ul>
          )}
        </>
      )}

      {errorMessage && (
        <p className="banner banner-error" role="alert">
          {errorMessage}
        </p>
      )}

      {unfinished ? (
        <div className="banner banner-info" role="alert">
          <p>You already have an unfinished assessment for this job.</p>
          <div className="button-row">
            {unfinished.id && (
              <Link
                to={`/assessments/${unfinished.id}`}
                className="btn-primary button-link"
              >
                Resume It
              </Link>
            )}
            <button
              type="button"
              className="btn-secondary"
              disabled={isStarting}
              onClick={() => start(true)}
            >
              Abandon & Start Fresh
            </button>
          </div>
        </div>
      ) : (
        included.length > 0 && (
          <button
            type="button"
            className="btn-primary"
            disabled={isStarting}
            onClick={() => start(false)}
          >
            {isStarting ? "Starting..." : "Start Assessment for This Job"}
          </button>
        )
      )}
    </section>
  );
}
