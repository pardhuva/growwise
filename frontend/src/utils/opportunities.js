const DAY_MS = 24 * 60 * 60 * 1000;

const dateFormat = { day: "numeric", month: "short", year: "numeric" };

/** Format a date-only value ("2027-01-31") without shifting it by timezone. */
export function formatDateOnly(value) {
  return new Date(`${value}T00:00:00Z`).toLocaleDateString("en-GB", {
    ...dateFormat,
    timeZone: "UTC",
  });
}

/** Format a timestamp in the student's own timezone. */
export function formatTimestamp(value) {
  return new Date(value).toLocaleDateString("en-GB", dateFormat);
}

/** Describe a deadline relative to the student's current calendar day. */
export function describeDeadline(deadline, now = new Date()) {
  if (!deadline) return { label: "No deadline", isPast: false };

  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  const days = Math.round((Date.parse(`${deadline}T00:00:00Z`) - today) / DAY_MS);

  if (days < 0) return { label: "Deadline passed", isPast: true };
  if (days === 0) return { label: "Due today", isPast: false };
  if (days === 1) return { label: "Due tomorrow", isPast: false };
  return { label: `${days} days left`, isPast: false };
}

export const KIND_LABELS = {
  skill: "Skill",
  responsibility: "Responsibility",
  qualification: "Qualification",
};
