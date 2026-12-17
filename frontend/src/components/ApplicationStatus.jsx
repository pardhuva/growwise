import { useState } from "react";
import { setApplicationStatus } from "../services/opportunityService";
import { getApiErrorMessage } from "../utils/errorMessages";
import { APPLICATION_STATUS_LABELS } from "../utils/opportunities";

/** Where the application stands. Saved as soon as it is changed. */
export default function ApplicationStatus({ opportunityId, initialStatus }) {
  const [status, setStatus] = useState(initialStatus);
  const [isSaving, setIsSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");

  const handleChange = async (event) => {
    const previous = status;
    const next = event.target.value;
    setStatus(next);
    setIsSaving(true);
    setMessage("");
    setErrorMessage("");
    try {
      await setApplicationStatus(opportunityId, next);
      setMessage("Saved.");
    } catch (error) {
      setStatus(previous);
      setErrorMessage(getApiErrorMessage(error, "Could not save the status."));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="form-field application-status">
      <label htmlFor="application-status">Application Status</label>
      <select
        id="application-status"
        value={status}
        disabled={isSaving}
        onChange={handleChange}
      >
        {Object.entries(APPLICATION_STATUS_LABELS).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </select>
      <span className="field-hint" role="status">
        {message}
      </span>
      {errorMessage && (
        <p className="banner banner-error" role="alert">
          {errorMessage}
        </p>
      )}
    </div>
  );
}
