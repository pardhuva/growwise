/** Show text with `backticked` parts as code. Never interprets HTML. */
export default function CodeText({ text }) {
  const parts = text.split("`");
  // An unmatched backtick means it is not code markup, so show the text as is.
  if (parts.length % 2 === 0) return text;
  return parts.map((part, index) =>
    index % 2 ? <code key={index}>{part}</code> : part
  );
}
