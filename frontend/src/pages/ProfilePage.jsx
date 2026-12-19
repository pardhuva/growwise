import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/useAuth";
import {
  getCareerFields,
  getTechnologyPaths,
} from "../services/catalogService";
import {
  createMyProfile,
  getMyProfile,
  updateMyProfile,
} from "../services/profileService";
import { getApiErrorMessage, isRequestCanceled } from "../utils/errorMessages";
import { formatStudyTime } from "../utils/opportunities";

const STUDY_TIMES = [30, 60, 90, 120, 180, 240, 300, 360];

const EMPTY_FORM = {
  college: "",
  degree: "",
  branch: "",
  graduation_year: "",
  career_goal: "",
  experience_level: "",
  career_field_id: "",
  technology_path_id: "",
  daily_study_minutes: "",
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
    career_field_id:
      profile?.career_field_id !== null && profile?.career_field_id !== undefined
        ? String(profile.career_field_id)
        : "",
    technology_path_id:
      profile?.technology_path_id !== null &&
      profile?.technology_path_id !== undefined
        ? String(profile.technology_path_id)
        : "",
    daily_study_minutes: String(profile?.daily_study_minutes ?? ""),
  };
}

export default function ProfilePage() {
  const { user } = useAuth();

  const [profile, setProfile] = useState(null);
  const [formData, setFormData] = useState(EMPTY_FORM);
  const [careerFields, setCareerFields] = useState([]);
  const [techPaths, setTechPaths] = useState([]);
  const [isEditing, setIsEditing] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [formError, setFormError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  const fetchAndApplyProfile = useCallback(async () => {
    const data = await getMyProfile({ allowMissing: true });
    if (!data) {
      setProfile(null);
      setFormData(EMPTY_FORM);
      setIsEditing(true);
      return;
    }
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
    const controller = new AbortController();
    let isMounted = true;

    const loadInitialProfile = async () => {
      try {
        const fieldsPromise = getCareerFields({ signal: controller.signal }).catch(
          (error) => {
            if (isRequestCanceled(error)) throw error;
            return [];
          }
        );
        const profilePromise = getMyProfile({
          allowMissing: true,
          signal: controller.signal,
        });
        const [loadedFields, data] = await Promise.all([
          fieldsPromise,
          profilePromise,
        ]);
        if (!isMounted) return;
        setCareerFields(loadedFields);
        if (!data) {
          setProfile(null);
          setFormData(EMPTY_FORM);
          setIsEditing(true);
        } else {
          setProfile(data);
          setFormData(profileToFormState(data));
          setIsEditing(false);

          if (data?.career_field_id) {
            try {
              const paths = await getTechnologyPaths(data.career_field_id, {
                signal: controller.signal,
              });
              if (isMounted) setTechPaths(paths);
            } catch (error) {
              if (!isRequestCanceled(error) && isMounted) setTechPaths([]);
            }
          }
        }
      } catch (error) {
        if (!isMounted || isRequestCanceled(error)) return;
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
        if (isMounted && !controller.signal.aborted) {
          setIsLoading(false);
        }
      }
    };

    loadInitialProfile();

    return () => {
      isMounted = false;
      controller.abort();
    };
  }, []);

  const handleCareerFieldChange = async (event) => {
    const newFieldId = event.target.value;
    setFormData((prev) => ({
      ...prev,
      career_field_id: newFieldId,
      technology_path_id: "",
    }));
    if (formError) setFormError("");
    if (successMessage) setSuccessMessage("");

    if (!newFieldId) {
      setTechPaths([]);
      return;
    }

    try {
      const paths = await getTechnologyPaths(Number(newFieldId));
      setTechPaths(paths);
    } catch {
      setTechPaths([]);
    }
  };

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
        career_field_id: formData.career_field_id
          ? Number(formData.career_field_id)
          : null,
        technology_path_id: formData.technology_path_id
          ? Number(formData.technology_path_id)
          : null,
        daily_study_minutes: formData.daily_study_minutes
          ? Number(formData.daily_study_minutes)
          : null,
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
            {successMessage}{" "}
            <Link to="/dashboard">See what to do next</Link>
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
              <div>
                <dt>Daily Study Time</dt>
                <dd>
                  {profile.daily_study_minutes
                    ? formatStudyTime(profile.daily_study_minutes)
                    : "Not provided"}
                </dd>
              </div>
              {careerFields.length > 0 && (
                <>
                  <div>
                    <dt>Career Field</dt>
                    <dd>
                      {careerFields.find(
                        (f) => f.id === profile.career_field_id
                      )?.name || "Not selected"}
                    </dd>
                  </div>
                  <div>
                    <dt>Technology Path</dt>
                    <dd>
                      {techPaths.find(
                        (p) => p.id === profile.technology_path_id
                      )?.name || "Not selected"}
                    </dd>
                  </div>
                </>
              )}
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

            {careerFields.length > 0 && (
              <>
                <div className="form-field">
                  <label htmlFor="profile-career-field">Career Field</label>
                  <select
                    id="profile-career-field"
                    name="career_field_id"
                    value={formData.career_field_id}
                    onChange={handleCareerFieldChange}
                  >
                    <option value="">Select career field (optional)</option>
                    {careerFields.map((field) => (
                      <option key={field.id} value={field.id}>
                        {field.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-field">
                  <label htmlFor="profile-technology-path">
                    Technology Path
                  </label>
                  <select
                    id="profile-technology-path"
                    name="technology_path_id"
                    value={formData.technology_path_id}
                    onChange={handleFieldChange}
                    disabled={!formData.career_field_id}
                  >
                    <option value="">Select technology path (optional)</option>
                    {techPaths.map((path) => (
                      <option key={path.id} value={path.id}>
                        {path.name}
                      </option>
                    ))}
                  </select>
                </div>
              </>
            )}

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

            <div className="form-field">
              <label htmlFor="profile-study-time">Daily Study Time</label>
              <select
                id="profile-study-time"
                name="daily_study_minutes"
                value={formData.daily_study_minutes}
                onChange={handleFieldChange}
              >
                <option value="">Select time (used for your plans)</option>
                {STUDY_TIMES.map((minutes) => (
                  <option key={minutes} value={minutes}>
                    {formatStudyTime(minutes)}
                  </option>
                ))}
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
