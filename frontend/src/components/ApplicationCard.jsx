/**
 * ApplicationCard — one card in a kanban column.
 *
 * Shows company, role, date, status badge, and a "Tailor CV" button.
 * When `actions` is passed ({ onMove, onEdit, onDelete }), the "⋯" menu
 * offers Move to…, Edit and Delete. Preview cards (the new-application
 * form) pass no actions and get no menu.
 */

import { useNavigate } from "react-router-dom";
import { Button as MovingBorderCard } from "@/components/ui/moving-border";
import CardMenu from "./CardMenu";
import { STATUSES, STATUS_LABELS } from "@/lib/statuses";
import "./ApplicationCard.css";

const STATUS_BEAM_COLORS = {
  applied: "bg-[radial-gradient(#8B5E3C_45%,transparent_70%)]",
  interviewing: "bg-[radial-gradient(#8B5E3C_60%,transparent_70%)]",
  offer: "bg-[radial-gradient(#4CAF50_60%,transparent_70%)]",
  rejected: "bg-[radial-gradient(#999999_35%,transparent_70%)]",
};

export default function ApplicationCard({ application, isPreview = false, actions }) {
  const navigate = useNavigate();
  const { id, company, role, status, date_applied, analysis } = application;

  // date_applied is a plain date ("2026-12-17"). new Date() would parse it
  // as UTC midnight, showing the previous day in timezones behind UTC.
  const [year, month, day] = date_applied.split("-").map(Number);
  const formattedDate = new Date(year, month - 1, day).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });

  const menuItems = actions && [
    ...STATUSES.filter((s) => s.value !== status).map((s) => ({
      key: `move-${s.value}`,
      label: `Move to ${s.label}`,
      onSelect: () => actions.onMove(application, s.value),
    })),
    { key: "sep", separator: true },
    { key: "edit", label: "Edit", onSelect: () => actions.onEdit(application) },
    { key: "delete", label: "Delete", danger: true, onSelect: () => actions.onDelete(application) },
  ];

  return (
    <MovingBorderCard
      as="div"
      borderRadius="0.75rem"
      duration={3600}
      borderClassName={STATUS_BEAM_COLORS[status] || STATUS_BEAM_COLORS.applied}
      containerClassName="application-card-wrapper w-full"
      className="application-card"
    >
      <div className="card-header">
        <div>
          <div className="card-company">{company}</div>
          <div className="card-role">{role}</div>
        </div>
        {menuItems ? (
          <CardMenu label={`Actions for ${company}, ${role}`} items={menuItems} />
        ) : (
          <span className="card-menu-btn" aria-hidden="true">⋯</span>
        )}
      </div>

      <div className="card-meta">
        <span className="card-date">📅 {formattedDate}</span>
        {analysis && (
          <span className="card-fit" title={analysis.fit_reasoning}>
            Fit {analysis.fit_score}
          </span>
        )}
        <span className={`badge badge-${status}`}>
          {STATUS_LABELS[status] || status}
        </span>
      </div>

      <button
        type="button"
        className="card-tailor-btn"
        onClick={() => !isPreview && navigate(`/tailor/${id}`)}
        disabled={isPreview}
        style={isPreview ? { opacity: 0.8, cursor: "default" } : undefined}
      >
        ✨ Tailor CV
      </button>
    </MovingBorderCard>
  );
}
