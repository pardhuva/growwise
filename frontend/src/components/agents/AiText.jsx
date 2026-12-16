/** Text a language model wrote, always marked as such. */
export default function AiText({ model, children }) {
  return (
    <div className="ai-text">
      <span className="badge badge-muted">
        Written by AI ({model}), may be wrong
      </span>
      <div className="long-text">{children}</div>
    </div>
  );
}
