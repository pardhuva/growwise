import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/useAuth";
import { getMyProfile } from "../services/profileService";
import { getApiErrorMessage } from "../utils/errorMessages";

export default function DashboardPage() {
  const { user } = useAuth();
  const [profile, setProfile] = useState(null);
  const [profileMissing, setProfileMissing] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    let isMounted = true;

    const loadProfileSummary = async () => {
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
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    loadProfileSummary();

    return () => {
      isMounted = false;
    };
  }, []);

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
      </section>
    </main>
  );
}
