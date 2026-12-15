import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../context/useAuth";
import {
  createMyProfile,
  getMyProfile,
  updateMyProfile,
} from "../services/profileService";
import { getApiErrorMessage } from "../utils/errorMessages";

const EMPTY_FORM = {
  college: "",
  degree: "",
  branch: "",
  graduation_year: "",
  career_goal: "",
  experience_level: "",
};

function profileToFormState(profile) {
  return {
    college: profile?.college ?? "",
    degree: profile?.degree ?? "",
    branch: profile?.branch ?? "",
    graduation_year:
      profile?.graduation_year !== null && profile?.graduation_year !== undefined
        ? String(profile.graduation_year)
        : "",
    career_goal: profile?.career_goal ?? "",
    experience_level: profile?.experience_level ?? "",
  };
}

export default function ProfilePage() {
  const { user } = useAuth();

  const [profile, setProfile] = useState(null);
  const [formData, setFormData] = useState(EMPTY_FORM);
  const [isEditing, setIsEditing] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [formError, setFormError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  const fetchAndApplyProfile = useCallback(async () => {
    const data = await getMyProfile();
    setProfile(data);
    setFormData(profileToFormState(data));
    setIsEditing(false);
  }, []);

  const handleRetry = async () => {
    setIsLoading(true);
    setLoadError("");
    try {
      await fetchAndApplyProfile();
    } catch (error) {
      if (error?.response?.status === 404) {
        setProfile(null);
        setFormData(EMPTY_FORM);
        setIsEditing(true);
      } else {
        setLoadError(
          getApiErrorMessage(error, "Failed to load your student profile.")
        );
      }
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    let isMounted = true;

    const loadInitialProfile = async () => {
      try {
        const data = await getMyProfile();
        if (!isMounted) return;
        setProfile(data);
        setFormData(profileToFormState(data));
        setIsEditing(false);
      } catch (error) {
        if (!isMounted) return;
        if (error?.response?.status === 404) {
          setProfile(null);
          setFormData(EMPTY_FORM);
          setIsEditing(true);
        } else {
          setLoadError(
            getApiErrorMessage(error, "Failed to load your student profile.")
          );
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    loadInitialProfile();

    return () => {
      isMounted = false;
    };
  }, []);

  const handleFieldChange = (event) => {
    const { name, value } = event.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
    if (formError) setFormError("");
    if (successMessage) setSuccessMessage("");
  };

  const buildPayload = () => {
    const trimmedYear = formData.graduation_year.trim();
    let parsedYear = null;

    if (trimmedYear !== "") {
      if (!/^\d{4}$/.test(trimmedYear)) {
        return { error: "Graduation year must be a 4-digit year (1950–2100)." };
      }
      parsedYear = Number(trimmedYear);
      if (parsedYear < 1950 || parsedYear > 2100) {
        return { error: "Graduation year must be between 1950 and 2100." };
      }
    }

    return {
      payload: {
        college: formData.college.trim() || null,
        degree: formData.degree.trim() || null,
        branch: formData.branch.trim() || null,
        graduation_year: parsedYear,
        career_goal: formData.career_goal.trim() || null,
        experience_level: formData.experience_level.trim() || null,
      },
    };
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setFormError("");
    setSuccessMessage("");

    const { payload, error: validationError } = buildPayload();
    if (validationError) {
      setFormError(validationError);
      return;
    }

    setIsSaving(true);
    try {
      const savedProfile = profile
        ? await updateMyProfile(payload)
        : await createMyProfile(payload);

      setProfile(savedProfile);
      setFormData(profileToFormState(savedProfile));
      setIsEditing(false);
      setSuccessMessage(
        profile
          ? "Student profile updated successfully."
          : "Student profile created successfully."
      );
    } catch (error) {
      setFormError(
        getApiErrorMessage(error, "Failed to save your student profile.")
      );
    } finally {
      setIsSaving(false);
    }
  };

  const handleCancelEdit = () => {
    setFormData(profileToFormState(profile));
    setFormError("");
    setIsEditing(false);
  };

  return (
    <main className="page-container">
      <section className="card" aria-labelledby="profile-heading">
        <h1 id="profile-heading">Student Profile</h1>
        <p className="subtitle">
          Account: {user?.name} ({user?.email})
        </p>

        {isLoading && <p role="status">Loading profile...</p>}

        {!isLoading && loadError && (
          <div className="banner banner-error" role="alert">
            <p>{loadError}</p>
            <button
              type="button"
              className="btn-secondary"
              onClick={handleRetry}
            >
              Retry
            </button>
          </div>
        )}

        {!isLoading && !loadError && successMessage && (
          <p className="banner banner-success" role="status">
            {successMessage}
          </p>
        )}

        {!isLoading && !loadError && !profile && (
          <p className="banner banner-info">
            Complete your student profile below to personalize your Growwise
            learning track.
          </p>
        )}

        {!isLoading && !loadError && profile && !isEditing && (
          <div className="profile-view">
            <dl className="profile-list">
              <div>
                <dt>College</dt>
                <dd>{profile.college || "Not provided"}</dd>
              </div>
              <div>
                <dt>Degree</dt>
                <dd>{profile.degree || "Not provided"}</dd>
              </div>
              <div>
                <dt>Branch</dt>
                <dd>{profile.branch || "Not provided"}</dd>
              </div>
              <div>
                <dt>Graduation Year</dt>
                <dd>{profile.graduation_year ?? "Not provided"}</dd>
              </div>
              <div>
                <dt>Career Goal</dt>
                <dd>{profile.career_goal || "Not provided"}</dd>
              </div>
              <div>
                <dt>Experience Level</dt>
                <dd>{profile.experience_level || "Not provided"}</dd>
              </div>
            </dl>

            <button
              type="button"
              className="btn-primary"
              onClick={() => {
                setSuccessMessage("");
                setIsEditing(true);
              }}
            >
              Edit Profile
            </button>
          </div>
        )}

        {!isLoading && !loadError && isEditing && (
          <form onSubmit={handleSubmit} className="stack-form">
            {formError && (
              <p className="banner banner-error" role="alert">
                {formError}
              </p>
            )}

            <div className="form-field">
              <label htmlFor="profile-college">College</label>
              <input
                id="profile-college"
                name="college"
                type="text"
                maxLength={255}
                placeholder="e.g. NIT Surathkal"
                value={formData.college}
                onChange={handleFieldChange}
              />
            </div>

            <div className="form-field">
              <label htmlFor="profile-degree">Degree</label>
              <input
                id="profile-degree"
                name="degree"
                type="text"
                maxLength={100}
                placeholder="e.g. B.Tech"
                value={formData.degree}
                onChange={handleFieldChange}
              />
            </div>

            <div className="form-field">
              <label htmlFor="profile-branch">Branch</label>
              <input
                id="profile-branch"
                name="branch"
                type="text"
                maxLength={100}
                placeholder="e.g. Computer Science"
                value={formData.branch}
                onChange={handleFieldChange}
              />
            </div>

            <div className="form-field">
              <label htmlFor="profile-graduation-year">Graduation Year</label>
              <input
                id="profile-graduation-year"
                name="graduation_year"
                type="text"
                inputMode="numeric"
                maxLength={4}
                placeholder="e.g. 2027"
                value={formData.graduation_year}
                onChange={handleFieldChange}
              />
            </div>

            <div className="form-field">
              <label htmlFor="profile-career-goal">Career Goal</label>
              <input
                id="profile-career-goal"
                name="career_goal"
                type="text"
                maxLength={100}
                placeholder="e.g. Backend Engineer"
                value={formData.career_goal}
                onChange={handleFieldChange}
              />
            </div>

            <div className="form-field">
              <label htmlFor="profile-experience-level">Experience Level</label>
              <select
                id="profile-experience-level"
                name="experience_level"
                value={formData.experience_level}
                onChange={handleFieldChange}
              >
                <option value="">Select experience level</option>
                <option value="Beginner">Beginner</option>
                <option value="Intermediate">Intermediate</option>
                <option value="Advanced">Advanced</option>
              </select>
            </div>

            <div className="button-row">
              <button
                type="submit"
                className="btn-primary"
                disabled={isSaving}
              >
                {isSaving
                  ? "Saving..."
                  : profile
                  ? "Save Profile Changes"
                  : "Create Profile"}
              </button>

              {profile && (
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={handleCancelEdit}
                  disabled={isSaving}
                >
                  Cancel
                </button>
              )}
            </div>
          </form>
        )}
      </section>
    </main>
  );
}
