import { useParams } from "react-router-dom";
import AgentWorkspace from "../components/agents/AgentWorkspace";
import JobPicker from "../components/JobPicker";

export default function WorkspacePage() {
  const { id } = useParams();
  return (
    <main className="page-container wide-container">
      <section className="card" aria-labelledby="workspace-heading">
        <h1 id="workspace-heading">AI Preparation Workspace</h1>
        <p className="subtitle">
          Choose a job, and let four AI agents help you prepare for it.
        </p>
        <JobPicker id={id} path="/workspace" />
      </section>
      {id && <AgentWorkspace key={id} opportunityId={id} />}
    </main>
  );
}
