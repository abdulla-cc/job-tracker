/**
 * The application lifecycle: one entry per Kanban column, in board order.
 * Must match ApplicationStatus in backend/schemas.py.
 */
export const STATUSES = [
  { value: "applied", label: "Applied", dot: "🟤" },
  { value: "interviewing", label: "Interviewing", dot: "🟤" },
  { value: "offer", label: "Offer", dot: "🟢" },
  { value: "rejected", label: "Rejected", dot: "⚫" },
];

export const STATUS_VALUES = STATUSES.map((s) => s.value);

export const STATUS_LABELS = Object.fromEntries(
  STATUSES.map((s) => [s.value, s.label])
);
