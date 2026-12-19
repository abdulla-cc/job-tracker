/**
 * BoardPage — the Kanban board: one column per application status.
 *
 * Cards move between columns by drag-and-drop (mouse, touch or keyboard) or
 * via each card's "⋯" menu. Moves and deletes are optimistic: the board
 * updates immediately, then rolls that one card back if the server rejects
 * the change, so a slow or sleeping API never makes the board feel stuck.
 */

import { useState, useEffect, useMemo, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { useReducedMotion } from "framer-motion";
import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  MouseSensor,
  TouchSensor,
  pointerWithin,
  rectIntersection,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { api, apiList } from "../api/client";
import ApplicationCard from "../components/ApplicationCard";
import EmptyPipelineHero from "../components/EmptyPipelineHero";
import { AnimatedGridPattern } from "@/components/ui/animated-grid-pattern";
import { STATUSES, STATUS_LABELS, STATUS_VALUES } from "@/lib/statuses";
import "./BoardPage.css";
import usePageTitle from "../hooks/usePageTitle";

// ---- Drag-and-drop configuration (module scope: stable across renders) ----

// Don't start a drag from the card's own buttons (menu, Tailor CV) or the
// menu itself, so clicking and keyboard-activating them still works.
const isInteractive = (target) =>
  target instanceof Element &&
  Boolean(target.closest("button, a, input, textarea, select, [role='menu']"));

const ignoringInteractive = (Sensor) =>
  class extends Sensor {
    static activators = Sensor.activators.map(({ eventName, handler }) => ({
      eventName,
      handler: (event, ...rest) =>
        !isInteractive(event.nativeEvent.target) && handler(event, ...rest),
    }));
  };

const CardMouseSensor = ignoringInteractive(MouseSensor);
const CardTouchSensor = ignoringInteractive(TouchSensor);
const CardKeyboardSensor = ignoringInteractive(KeyboardSensor);

// Keyboard dragging: Left/Right jump straight to the neighbouring column
// instead of nudging the card a few pixels per key press.
function columnKeyboardCoordinates(event, { context }) {
  const { active, over, droppableRects, collisionRect } = context;
  if (!["ArrowLeft", "ArrowRight"].includes(event.code) || !collisionRect) {
    return undefined;
  }
  event.preventDefault();

  const current = over?.id ?? active?.data.current?.status;
  const step = event.code === "ArrowRight" ? 1 : -1;
  const target = STATUS_VALUES[STATUS_VALUES.indexOf(current) + step];
  const rect = target && droppableRects.get(target);
  if (!rect) return undefined; // already at the first/last column

  return {
    x: rect.left + (rect.width - collisionRect.width) / 2,
    y: rect.top + 60,
  };
}

// Pointer: the column under the cursor. Keyboard: the column the card overlaps.
function collisionDetection(args) {
  const hits = pointerWithin(args);
  return hits.length ? hits : rectIntersection(args);
}

const cardName = (active) => active?.data.current?.title ?? "Application";

const accessibility = {
  screenReaderInstructions: {
    draggable:
      "To move this application, press Space or Enter to pick it up, use the Left and Right arrow keys to choose a column, " +
      "then press Space or Enter to drop it. Press Escape to cancel. The card's actions menu also has Move to options.",
  },
  announcements: {
    onDragStart: ({ active }) =>
      `Picked up ${cardName(active)}, currently in ${STATUS_LABELS[active.data.current.status]}.`,
    onDragOver: ({ active, over }) =>
      over
        ? `${cardName(active)} is over the ${STATUS_LABELS[over.id]} column.`
        : `${cardName(active)} is not over a column.`,
    onDragEnd: ({ active, over }) =>
      over
        ? `${cardName(active)} dropped in ${STATUS_LABELS[over.id]}.`
        : `${cardName(active)} dropped. It did not move.`,
    onDragCancel: ({ active }) => `Moving ${cardName(active)} was cancelled. It did not move.`,
  },
};

// ---- Components ----

function BoardColumn({ column, count, children }) {
  const { setNodeRef, isOver } = useDroppable({ id: column.value });
  return (
    <section
      ref={setNodeRef}
      className={`board-column${isOver ? " is-over" : ""}`}
      aria-label={`${column.label}, ${count} application${count === 1 ? "" : "s"}`}
    >
      <div className="column-header">
        <span className="column-dot" aria-hidden="true">{column.dot}</span>
        <span className="column-label">{column.label}</span>
        <span className="column-count" aria-hidden="true">{count}</span>
      </div>
      <div className="column-cards">{children}</div>
    </section>
  );
}

function DraggableCard({ application, actions, onOpen }) {
  const title = `${application.company}, ${application.role}`;
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({
    id: application.id,
    data: { status: application.status, title },
    // A group, not a button: the card contains its own buttons (menu, Tailor)
    attributes: { role: "group" },
  });

  return (
    <div
      ref={setNodeRef}
      className={`draggable-card${isDragging ? " is-dragging" : ""}`}
      {...attributes}
      {...listeners}
      aria-label={`${title}. ${STATUS_LABELS[application.status]}.`}
      // A click on the card body opens it, like Trello. Keyboard users get the
      // role link inside; dnd-kit only reports a click when there was no drag.
      onClick={(event) => !isInteractive(event.target) && onOpen(application)}
    >
      <ApplicationCard application={application} actions={actions} />
    </div>
  );
}

const BOARD_LIMIT = 500; // API maximum per request
const UNDO_MS = 6000;

export default function BoardPage() {
  usePageTitle("Board");
  const navigate = useNavigate();
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeId, setActiveId] = useState(null);
  const [query, setQuery] = useState("");
  const reduceMotion = useReducedMotion();
  // Total on the server; more than we loaded means the board is truncated
  const [serverTotal, setServerTotal] = useState(0);

  const sensors = useSensors(
    useSensor(CardMouseSensor, { activationConstraint: { distance: 6 } }),
    // Hold to drag on touch screens, so swiping still scrolls the page
    useSensor(CardTouchSensor, { activationConstraint: { delay: 250, tolerance: 5 } }),
    useSensor(CardKeyboardSensor, { coordinateGetter: columnKeyboardCoordinates })
  );

  useEffect(() => {
    const loadApplications = async () => {
      try {
        const { items, total } = await apiList(`/applications?limit=${BOARD_LIMIT}`);
        setApplications(items);
        setServerTotal(total);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };
    loadApplications();
  }, []);

  const replaceCard = (id, update) =>
    setApplications((apps) => apps.map((a) => (a.id === id ? update(a) : a)));

  /** Optimistic status change; rolls back only this card on failure. */
  const moveApplication = async (application, status) => {
    if (application.status === status) return;
    const previousStatus = application.status;
    setError(null);
    replaceCard(application.id, (a) => ({ ...a, status }));

    try {
      const saved = await api(`/applications/${application.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      replaceCard(application.id, () => saved); // server truth
    } catch (err) {
      replaceCard(application.id, (a) => ({ ...a, status: previousStatus }));
      setError(`Couldn't move ${application.company} to ${STATUS_LABELS[status]}: ${err.message}`);
    }
  };

  // Delete with undo, like Gmail and Trello: the card leaves the board at once
  // and the server delete happens after UNDO_MS unless "Undo" is pressed.
  const [pendingDelete, setPendingDelete] = useState(null); // { application, timer }
  const pendingRef = useRef(null);
  pendingRef.current = pendingDelete;

  const commitDelete = async (application) => {
    try {
      await api(`/applications/${application.id}`, { method: "DELETE", keepalive: true });
    } catch (err) {
      if (err.status === 404) return; // already gone on the server
      setApplications((apps) => [...apps, application].sort((a, b) => a.id - b.id));
      setError(`Couldn't delete ${application.company}: ${err.message}`);
    }
  };

  const flushPendingDelete = () => {
    const pending = pendingRef.current;
    if (!pending) return;
    clearTimeout(pending.timer);
    pendingRef.current = null;
    setPendingDelete(null);
    commitDelete(pending.application);
  };

  const deleteApplication = (application) => {
    flushPendingDelete(); // only one undo at a time; the previous delete goes ahead
    setError(null);
    setApplications((apps) => apps.filter((a) => a.id !== application.id));
    const timer = setTimeout(flushPendingDelete, UNDO_MS);
    const pending = { application, timer };
    pendingRef.current = pending;
    setPendingDelete(pending);
  };

  const undoDelete = () => {
    const pending = pendingRef.current;
    if (!pending) return;
    clearTimeout(pending.timer);
    pendingRef.current = null;
    setPendingDelete(null);
    setApplications((apps) => [...apps, pending.application].sort((a, b) => a.id - b.id));
  };

  // Leaving the page (or closing the tab) completes a pending delete
  useEffect(() => {
    window.addEventListener("pagehide", flushPendingDelete);
    return () => {
      window.removeEventListener("pagehide", flushPendingDelete);
      flushPendingDelete();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const actions = {
    onMove: moveApplication,
    onEdit: (application) => navigate(`/applications/${application.id}/edit`),
    onDelete: deleteApplication,
  };

  const handleDragEnd = ({ active, over }) => {
    setActiveId(null);
    if (!over) return;
    const application = applications.find((a) => a.id === active.id);
    if (application) moveApplication(application, over.id);
  };

  const activeApplication = applications.find((a) => a.id === activeId);

  const search = query.trim().toLowerCase();
  const visible = useMemo(
    () =>
      search
        ? applications.filter((a) => `${a.company} ${a.role}`.toLowerCase().includes(search))
        : applications,
    [applications, search]
  );

  if (loading) {
    return (
      <div className="board-page">
        <div className="board-loading" role="status">Loading applications...</div>
      </div>
    );
  }

  return (
    <div className="board-page">
      <AnimatedGridPattern
        numSquares={40}
        maxOpacity={0.25}
        duration={3.5}
        repeatDelay={1}
        className="[mask-image:radial-gradient(1000px_circle_at_center,white,transparent)] stroke-[#8B5E3C]/12 fill-[#8B5E3C]/15"
      />

      <div className="board-header">
        <div>
          <h1 className="board-title">My Pipeline</h1>
          <p className="board-subtitle">Manage and track your active job applications.</p>
        </div>
        {applications.length > 0 && (
          <div className="board-search">
            <label htmlFor="board-search-input" className="sr-only">
              Search by company or role
            </label>
            <input
              id="board-search-input"
              type="search"
              placeholder="Search company or role"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              maxLength={100}
            />
          </div>
        )}
      </div>

      {serverTotal > applications.length && (
        <p className="board-notice" role="status">
          Showing your {applications.length} most recent applications out of {serverTotal}.
        </p>
      )}

      {search && (
        <p className="sr-only" role="status">
          {visible.length} {visible.length === 1 ? "match" : "matches"}
        </p>
      )}

      {error && (
        <div className="board-error" role="alert">
          {error}
        </div>
      )}

      {applications.length === 0 ? (
        <EmptyPipelineHero />
      ) : (
        <DndContext
          sensors={sensors}
          collisionDetection={collisionDetection}
          accessibility={accessibility}
          onDragStart={({ active }) => setActiveId(active.id)}
          onDragEnd={handleDragEnd}
          onDragCancel={() => setActiveId(null)}
        >
          <div className="board-columns">
            {STATUSES.map((column) => {
              const cards = visible.filter((app) => app.status === column.value);
              return (
                <BoardColumn key={column.value} column={column} count={cards.length}>
                  {cards.length === 0 ? (
                    <div className="column-empty">{search ? "No matches" : "No applications"}</div>
                  ) : (
                    cards.map((app) => (
                      <DraggableCard key={app.id} application={app} actions={actions} onOpen={actions.onEdit} />
                    ))
                  )}
                </BoardColumn>
              );
            })}
          </div>

          <DragOverlay dropAnimation={reduceMotion ? null : undefined}>
            {activeApplication ? (
              <div className="drag-overlay-card">
                <ApplicationCard application={activeApplication} />
              </div>
            ) : null}
          </DragOverlay>
        </DndContext>
      )}

      <div className="undo-toast-region" role="status" aria-live="polite">
        {pendingDelete && (
          <div className="undo-toast">
            <span>
              Deleted {pendingDelete.application.company} – {pendingDelete.application.role}
            </span>
            <button type="button" onClick={undoDelete}>
              Undo
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
