import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/useAuth";
import { listMyAssessments } from "../services/assessmentService";
import { getMyProfile } from "../services/profileService";
import { getApiErrorMessage } from "../utils/errorMessages";

export default function DashboardPage() {
  const { user } = useAuth();
  const [profile, setProfile] = useState(null);
  const [profileMissing, setProfileMissing] = useState(false);
  const [assessments, setAssessments] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    let isMounted = true;

    const loadDashboard = async () => {
      try {
        const data = await getMyProfile();
        if (isMounted) {
          setProfile(data);
          setProfileMissing(false);
        }
      } catch (error) {
        if (!isMounted) return;
        if (error?.response?.status === 404) {
          setProfile(null);
          setProfileMissing(true);
        } else {
          setErrorMessage(
            getApiErrorMessage(error, "Could not check your profile status.")
          );
        }
      }

      try {
        const assessmentList = await listMyAssessments();
        if (isMounted) setAssessments(assessmentList);
      } catch {
        // Non-blocking if assessments haven't been loaded
      }

      if (isMounted) {
        setIsLoading(false);
      }
    };

    loadDashboard();

    return () => {
      isMounted = false;
    };
  }, []);

  const latestAssessment = assessments[0] || null;

  return (
    <main className="page-container">
      <section className="card" aria-labelledby="dashboard-heading">
        <h1 id="dashboard-heading">Welcome, {user?.name}</h1>
        <p className="subtitle">Signed in as {user?.email}</p>

        {isLoading && <p role="status">Loading your dashboard...</p>}

        {!isLoading && errorMessage && (
          <p className="banner banner-error" role="alert">
            {errorMessage}
          </p>
        )}

        {!isLoading && !errorMessage && profileMissing && (
          <div className="banner banner-info">
            <p>
              Your student profile is incomplete. Add your education and career
              goals to personalize your preparation.
            </p>
            <Link to="/profile" className="btn-primary inline-link">
              Complete Student Profile
            </Link>
          </div>
        )}

        {!isLoading && !errorMessage && profile && (
          <div className="dashboard-summary">
            <h2>Profile Overview</h2>
            <dl className="profile-list">
              <div>
                <dt>Career Goal</dt>
                <dd>{profile.career_goal || "Not specified"}</dd>
              </div>
              <div>
                <dt>Experience Level</dt>
                <dd>{profile.experience_level || "Not specified"}</dd>
              </div>
              <div>
                <dt>College</dt>
                <dd>{profile.college || "Not specified"}</dd>
              </div>
            </dl>
            <Link to="/profile" className="btn-secondary inline-link">
              View or Edit Profile
            </Link>
          </div>
        )}

        {!isLoading && (
          <div className="dashboard-summary" style={{ marginTop: "1.5rem" }}>
            <h2>Initial Skill Assessment</h2>
            {latestAssessment ? (
              <div className="banner banner-info">
                <p>
                  Latest: <strong>
                    {latestAssessment.focus_label ??
                      latestAssessment.technology_path_name}
                  </strong>{" "}
                  (Attempt #{latestAssessment.attempt_number},{" "}
                  {latestAssessment.status}
                  {latestAssessment.score_percentage !== null
                    ? ` · ${latestAssessment.score_percentage}%`
                    : ""}
                  )
                </p>
                <div className="button-row">
                  {latestAssessment.status === "in_progress" ? (
                    <Link
                      to={`/assessments/${latestAssessment.id}`}
                      className="btn-primary inline-link"
                    >
                      Resume Assessment
                    </Link>
                  ) : latestAssessment.status === "submitted" ? (
                    <Link
                      to={`/assessments/${latestAssessment.id}/results`}
                      className="btn-primary inline-link"
                    >
                      View Skill Gap Report
                    </Link>
                  ) : null}
                  <Link
                    to="/assessments/new"
                    className="btn-secondary inline-link"
                  >
                    New Assessment
                  </Link>
                  <Link to="/progress" className="btn-secondary inline-link">
                    Skill Progress
                  </Link>
                </div>
              </div>
            ) : (
              <div>
                <p className="subtitle">
                  Measure your baseline across common backend concepts and your
                  chosen technology stack.
                </p>
                <Link to="/assessments/new" className="btn-primary inline-link">
                  Start Initial Assessment
                </Link>
              </div>
            )}
          </div>
        )}
      </section>
    </main>
  );
}
