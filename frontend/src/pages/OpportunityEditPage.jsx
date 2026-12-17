import { useNavigate, useParams } from "react-router-dom";
import OpportunityForm from "../components/OpportunityForm";
import OpportunityLoadState from "../components/OpportunityLoadState";
import { useOpportunity } from "../hooks/useOpportunity";
import { updateOpportunity } from "../services/opportunityService";

export default function OpportunityEditPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { opportunity, retry, ...loadState } = useOpportunity(id);

  if (!opportunity) {
    return <OpportunityLoadState {...loadState} onRetry={retry} />;
  }

  const handleSave = async (payload) => {
    await updateOpportunity(id, payload);
    navigate(`/opportunities/${id}`, { replace: true });
  };

  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="opportunity-form-heading">
        <h1 id="opportunity-form-heading">Edit Opportunity</h1>
        <p className="subtitle">
          {opportunity.title} at {opportunity.company_name}
        </p>
        <OpportunityForm
          key={opportunity.id}
          opportunity={opportunity}
          submitLabel="Save Changes"
          cancelTo={`/opportunities/${id}`}
          onSave={handleSave}
        />
      </section>
    </main>
  );
}
