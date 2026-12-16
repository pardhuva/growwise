import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import AgentWorkspace from "../components/agents/AgentWorkspace";
import { listOpportunities } from "../services/opportunityService";
import { getApiErrorMessage } from "../utils/errorMessages";

const MAX_JOBS = 100;

export default function WorkspacePage() {
  const { id } = useParams();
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

  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="workspace-heading">
        <h1 id="workspace-heading">AI Preparation Workspace</h1>
        <p className="subtitle">
          Choose a job, and let four AI agents help you prepare for it.
        </p>
        {errorMessage && (
          <p className="banner banner-error" role="alert">
            {errorMessage}
          </p>
        )}
        {!jobs && !errorMessage && <p>Loading your jobs...</p>}
        {jobs?.length === 0 && (
          <p>
            You have no jobs yet. <Link to="/opportunities/new">Add one first</Link>,
            with its requirements.
          </p>
        )}
        {jobs?.length > 0 && (
          <div className="form-field">
            <label htmlFor="workspace-job">Job</label>
            <select
              id="workspace-job"
              value={id ?? ""}
              onChange={(event) => navigate(`/workspace/${event.target.value}`)}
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
        )}
      </section>
      {id && <AgentWorkspace key={id} opportunityId={id} />}
    </main>
  );
}
