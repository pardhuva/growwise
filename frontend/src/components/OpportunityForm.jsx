import { useState } from "react";
import { Link } from "react-router-dom";
import { getApiErrorMessage } from "../utils/errorMessages";

// Same limits as the API, which makes the final decision.
const MAX_SHORT_TEXT = 200;
const MAX_URL = 2048;
const MAX_DESCRIPTION = 20000;

const FIELDS = [
  "title",
  "company_name",
  "application_deadline",
  "job_url",
  "job_description",
];

const fieldId = (name) => `opportunity-${name}`;

/** Count characters as the API does, so an emoji counts once. */
const countCharacters = (value) => Array.from(value).length;

function isWebLink(value) {
  try {
    return ["http:", "https:"].includes(new URL(value).protocol);
  } catch {
    return false;
  }
}

function validate(values) {
  const errors = {};
  if (!values.title) {
    errors.title = "Enter the job title.";
  }
  if (!values.company_name) {
    errors.company_name = "Enter the company name.";
  }
  if (!values.job_description.trim()) {
    errors.job_description = "Paste the job description.";
  } else if (!/\p{L}/u.test(values.job_description)) {
    errors.job_description =
      "Job description must include readable words, not only numbers or symbols.";
  } else if (countCharacters(values.job_description) > MAX_DESCRIPTION) {
    errors.job_description =
      "This description is too long. Shorten it to 20,000 characters or fewer.";
  }
  if (values.job_url && !isWebLink(values.job_url)) {
    errors.job_url = "Enter a full link starting with http:// or https://.";
  }
  return errors;
}

/** Form for adding or editing; `onSave` receives the API payload. */
export default function OpportunityForm({
  opportunity,
  submitLabel,
  cancelTo,
  onSave,
}) {
  const [values, setValues] = useState(() =>
    Object.fromEntries(FIELDS.map((name) => [name, opportunity?.[name] ?? ""]))
  );
  const [errors, setErrors] = useState({});
  const [saveError, setSaveError] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  const handleChange = ({ target: { name, value } }) => {
    setValues((previous) => ({ ...previous, [name]: value }));
    setErrors((previous) => ({ ...previous, [name]: undefined }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaveError("");

    const payload = {
      title: values.title.trim(),
      company_name: values.company_name.trim(),
      // Sent untrimmed: it is stored exactly as the student entered it.
      job_description: values.job_description,
      application_deadline: values.application_deadline || null,
      job_url: values.job_url.trim() || null,
    };
    const found = validate(payload);
    setErrors(found);
    const firstInvalid = FIELDS.find((name) => found[name]);
    if (firstInvalid) {
      document.getElementById(fieldId(firstInvalid))?.focus();
      return;
    }

    setIsSaving(true);
    try {
      await onSave(payload);
    } catch (error) {
      setSaveError(
        getApiErrorMessage(error, "Could not save this opportunity.")
      );
      setIsSaving(false);
    }
  };

  const fieldProps = (name) => ({
    id: fieldId(name),
    name,
    value: values[name],
    onChange: handleChange,
    "aria-invalid": errors[name] ? true : undefined,
    "aria-describedby": errors[name] ? `${fieldId(name)}-error` : undefined,
  });

  const errorFor = (name) =>
    errors[name] && (
      <span id={`${fieldId(name)}-error`} className="field-error">
        {errors[name]}
      </span>
    );

  const descriptionLength = countCharacters(values.job_description);

  return (
    // Our own messages cover every field, so the browser's are turned off.
    <form onSubmit={handleSubmit} className="stack-form" noValidate>
      <div className="form-row-two">
        <div className="form-field">
          <label htmlFor={fieldId("title")}>Job Title</label>
          <input
            {...fieldProps("title")}
            type="text"
            required
            maxLength={MAX_SHORT_TEXT}
            placeholder="e.g. Backend Engineer"
          />
          {errorFor("title")}
        </div>

        <div className="form-field">
          <label htmlFor={fieldId("company_name")}>Company</label>
          <input
            {...fieldProps("company_name")}
            type="text"
            required
            maxLength={MAX_SHORT_TEXT}
          />
          {errorFor("company_name")}
        </div>

        <div className="form-field">
          <label htmlFor={fieldId("application_deadline")}>
            Application Deadline (optional)
          </label>
          <input {...fieldProps("application_deadline")} type="date" />
        </div>

        <div className="form-field">
          <label htmlFor={fieldId("job_url")}>Job URL (optional)</label>
          <input
            {...fieldProps("job_url")}
            type="url"
            maxLength={MAX_URL}
            placeholder="https://"
          />
          {errorFor("job_url")}
        </div>
      </div>

      <div className="form-field">
        <label htmlFor={fieldId("job_description")}>Job Description</label>
        {/* No maxLength: the browser would silently cut a long paste. */}
        <textarea {...fieldProps("job_description")} rows={14} required />
        {errorFor("job_description")}
        {!errors.job_description &&
          values.job_description.trim().length > 0 &&
          countCharacters(values.job_description.trim()) < 40 && (
            <span className="field-hint">
              This description is very short. Pasting the full responsibilities
              and requirements helps Growwise match skills more accurately.
            </span>
          )}
        <span className="field-hint">
          {descriptionLength.toLocaleString("en-US")} /{" "}
          {MAX_DESCRIPTION.toLocaleString("en-US")} characters
        </span>
      </div>

      {saveError && (
        <p className="banner banner-error" role="alert">
          {saveError}
        </p>
      )}

      <div className="button-row">
        <button type="submit" className="btn-primary" disabled={isSaving}>
          {isSaving ? "Saving..." : submitLabel}
        </button>
        <Link to={cancelTo} className="btn-secondary button-link">
          Cancel
        </Link>
      </div>
    </form>
  );
}
