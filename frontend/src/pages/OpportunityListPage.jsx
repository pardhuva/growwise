import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { listOpportunities } from "../services/opportunityService";
import { getApiErrorMessage } from "../utils/errorMessages";
import {
  APPLICATION_STATUS_LABELS,
  describeDeadline,
  formatDateOnly,
  formatTimestamp,
} from "../utils/opportunities";

const PAGE_SIZE = 20;

function parsePage(value) {
  return /^[1-9]\d{0,5}$/.test(value ?? "") ? Number(value) : 1;
}

export default function OpportunityListPage() {
  // Kept in the address so going back from an opportunity returns here.
  const [searchParams, setSearchParams] = useSearchParams();
  const page = parsePage(searchParams.get("page"));
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState(null);
  const requestKey = `${page}:${attempt}`;

  useEffect(() => {
    let isCurrent = true;

    listOpportunities({ limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE })
      .then((data) => {
        if (!isCurrent) return;
        const lastPage = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
        if (page > lastPage) {
          setSearchParams({ page: String(lastPage) }, { replace: true });
        } else {
          setResult({ requestKey, items: data.items, lastPage });
        }
      })
      .catch((error) => {
        if (!isCurrent) return;
        setResult({
          requestKey,
          errorMessage: getApiErrorMessage(
            error,
            "Could not load your opportunities."
          ),
        });
      });

    return () => {
      isCurrent = false;
    };
  }, [page, requestKey, setSearchParams]);

  const current = result?.requestKey === requestKey ? result : null;
  const goToPage = (target) => setSearchParams({ page: String(target) });

  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="opportunities-heading">
        <div className="page-heading-row">
          <h1 id="opportunities-heading">Opportunities</h1>
          <Link to="/opportunities/new" className="btn-primary button-link">
            Add Opportunity
          </Link>
        </div>
        <p className="subtitle">The jobs you are preparing for.</p>

        {!current && <p role="status">Loading opportunities...</p>}

        {current?.errorMessage && (
          <>
            <p className="banner banner-error" role="alert">
              {current.errorMessage}
            </p>
            <button
              type="button"
              className="btn-primary"
              onClick={() => setAttempt((value) => value + 1)}
            >
              Try again
            </button>
          </>
        )}

        {current?.items?.length === 0 && (
          <p className="banner banner-info">
            No opportunities yet. Add a job you want to prepare for.
          </p>
        )}

        {current?.items?.length > 0 && (
          <ul className="assessment-history-list">
            {current.items.map((item) => {
              const deadline = describeDeadline(item.application_deadline);
              return (
                <li key={item.id} className="history-item">
                  <div className="opportunity-summary">
                    <Link to={`/opportunities/${item.id}`}>
                      <strong>{item.title}</strong>
                    </Link>
                    <div>{item.company_name}</div>
                    <div className="field-hint">
                      Added {formatTimestamp(item.created_at)}
                      {item.application_deadline &&
                        ` · Apply by ${formatDateOnly(item.application_deadline)}`}
                    </div>
                  </div>
                  <div className="question-meta">
                    <span className="badge badge-muted">
                      {APPLICATION_STATUS_LABELS[item.application_status]}
                    </span>
                    <span
                      className={
                        item.application_deadline && !deadline.isPast
                          ? "badge"
                          : "badge badge-muted"
                      }
                    >
                      {deadline.label}
                    </span>
                  </div>
                </li>
              );
            })}
          </ul>
        )}

        {current?.lastPage > 1 && (
          <nav className="pagination" aria-label="Pages">
            <button
              type="button"
              className="btn-secondary"
              disabled={page === 1}
              onClick={() => goToPage(page - 1)}
            >
              Previous
            </button>
            <span>
              {`Page ${page} of ${current.lastPage}`}
            </span>
            <button
              type="button"
              className="btn-secondary"
              disabled={page === current.lastPage}
              onClick={() => goToPage(page + 1)}
            >
              Next
            </button>
          </nav>
        )}
      </section>
    </main>
  );
}
