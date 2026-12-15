export function formatBand(band) {
  return band ? band.replace(/_/g, " ") : "";
}

/**
 * Describe proficiency for display. The API sends a null score when there is
 * too little evidence for a percentage, so show the raw count instead.
 */
export function formatProficiency({
  score,
  correct,
  total,
  band,
  isProvisional,
}) {
  const label = `${formatBand(band)}${isProvisional ? " (provisional)" : ""}`;
  const count = total > 0 ? `${correct} of ${total} correct` : "";
  if (score !== null) {
    return `${score}% (${count}) — ${label}`;
  }
  return count ? `${count} — ${label}` : label;
}
