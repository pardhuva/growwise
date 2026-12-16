import { useNavigate } from "react-router-dom";
import OpportunityForm from "../components/OpportunityForm";
import { createOpportunity } from "../services/opportunityService";

export default function OpportunityCreatePage() {
  const navigate = useNavigate();

  const handleSave = async (payload) => {
    const created = await createOpportunity(payload);
    // Replaced so "back" does not reopen the form and add a duplicate.
    navigate(`/opportunities/${created.id}`, { replace: true });
  };

  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="opportunity-form-heading">
        <h1 id="opportunity-form-heading">Add Opportunity</h1>
        <p className="subtitle">
          Save a job you want to prepare for. Only you can see it.
        </p>
        <OpportunityForm
          submitLabel="Save Opportunity"
          cancelTo="/opportunities"
          onSave={handleSave}
        />
      </section>
    </main>
  );
}
