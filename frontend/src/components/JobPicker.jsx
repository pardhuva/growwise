import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { listOpportunities } from "../services/opportunityService";
import { getApiErrorMessage } from "../utils/errorMessages";

const MAX_JOBS = 100;

/** Lets the student choose a job, and opens `path` for it. */
export default function JobPicker({ id, path }) {
  const navigate = useNavigate();
  const [jobs, setJobs] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    let isCurrent = true;
    listOpportunities({ limit: MAX_JOBS, offset: 0 }).then(
      (page) => isCurrent && setJobs(page.items),
      (error) =>
        isCurrent &&
        setErrorMessage(getApiErrorMessage(error, "Could not load your jobs."))
    );
    return () => {
      isCurrent = false;
    };
  }, []);

  if (errorMessage) {
    return (
      <p className="banner banner-error" role="alert">
        {errorMessage}
      </p>
    );
  }
  if (!jobs) return <p>Loading your jobs...</p>;
  if (jobs.length === 0) {
    return (
      <p>
        You have no jobs yet. <Link to="/opportunities/new">Add one first</Link>, with
        its requirements.
      </p>
    );
  }
  return (
    <div className="form-field">
      <label htmlFor="job-picker">Job</label>
      <select
        id="job-picker"
        value={id ?? ""}
        onChange={(event) => navigate(`${path}/${event.target.value}`)}
      >
        <option value="" disabled>
          Choose a job
        </option>
        {jobs.map((job) => (
          <option key={job.id} value={job.id}>
            {job.title} at {job.company_name}
          </option>
        ))}
      </select>
    </div>
  );
}
