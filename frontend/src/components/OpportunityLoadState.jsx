import { Link } from "react-router-dom";

/** Shown while a single opportunity is loading, missing or failed to load. */
export default function OpportunityLoadState({
  isLoading,
  isMissing,
  errorMessage,
  onRetry,
}) {
  return (
    <main className="page-container wide-container">
      <section className="card">
        {isLoading && <p role="status">Loading opportunity...</p>}

        {isMissing && (
          <>
            <h1>Opportunity not found</h1>
            <p className="subtitle">
              This opportunity does not exist or has been deleted.
            </p>
          </>
        )}

        {errorMessage && (
          <>
            <p className="banner banner-error" role="alert">
              {errorMessage}
            </p>
            <button type="button" className="btn-primary" onClick={onRetry}>
              Try again
            </button>
          </>
        )}

        {!isLoading && (
          <p className="form-footer">
            <Link to="/opportunities">Back to opportunities</Link>
          </p>
        )}
      </section>
    </main>
  );
}
