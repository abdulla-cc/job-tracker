/**
 * CardMenu — the "⋯" actions menu on an application card.
 *
 * Rendered in a portal so the card's overflow:hidden and the column's scroll
 * container can't clip it. Follows the WAI-ARIA menu button pattern:
 * Enter/Space/ArrowDown open it and focus the first item, arrow keys and
 * Home/End move between items, Escape closes it and returns focus.
 */

import { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import "./CardMenu.css";

export default function CardMenu({ label, items, trigger = "⋯", buttonClassName = "card-menu-btn" }) {
  const [position, setPosition] = useState(null); // null = closed
  const buttonRef = useRef(null);
  const menuRef = useRef(null);
  const menuId = useId();
  const open = position !== null;

  const openMenu = () => {
    const rect = buttonRef.current.getBoundingClientRect();
    setPosition({ top: rect.bottom + 4, right: window.innerWidth - rect.right });
  };

  const closeMenu = ({ returnFocus = true } = {}) => {
    setPosition(null);
    if (returnFocus) buttonRef.current?.focus();
  };

  useEffect(() => {
    if (!open) return undefined;

    menuRef.current?.querySelector('[role="menuitem"]')?.focus();

    // Close on outside click, or when the page scrolls/resizes (the menu is
    // fixed-positioned, so it would otherwise drift away from its button).
    const close = () => setPosition(null);
    const onPointerDown = (event) => {
      if (
        !menuRef.current?.contains(event.target) &&
        !buttonRef.current?.contains(event.target)
      ) {
        close();
      }
    };
    document.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("resize", close);
    window.addEventListener("scroll", close, true);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("resize", close);
      window.removeEventListener("scroll", close, true);
    };
  }, [open]);

  const onButtonKeyDown = (event) => {
    if (event.key === "ArrowDown" && !open) {
      event.preventDefault();
      openMenu();
    }
  };

  const onMenuKeyDown = (event) => {
    const menuItems = [...menuRef.current.querySelectorAll('[role="menuitem"]')];
    const index = menuItems.indexOf(document.activeElement);
    const focusAt = (i) => menuItems[(i + menuItems.length) % menuItems.length]?.focus();

    switch (event.key) {
      case "ArrowDown":
        event.preventDefault();
        focusAt(index + 1);
        break;
      case "ArrowUp":
        event.preventDefault();
        focusAt(index - 1);
        break;
      case "Home":
        event.preventDefault();
        focusAt(0);
        break;
      case "End":
        event.preventDefault();
        focusAt(menuItems.length - 1);
        break;
      case "Escape":
        event.preventDefault();
        closeMenu();
        break;
      case "Tab":
        closeMenu({ returnFocus: false });
        break;
      default:
    }
  };

  return (
    <>
      <button
        ref={buttonRef}
        type="button"
        className={buttonClassName}
        aria-label={label}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => (open ? closeMenu() : openMenu())}
        onKeyDown={onButtonKeyDown}
      >
        {trigger}
      </button>

      {open &&
        createPortal(
          <div
            ref={menuRef}
            id={menuId}
            role="menu"
            aria-label={label}
            className="card-menu"
            style={{ top: position.top, right: position.right }}
            onKeyDown={onMenuKeyDown}
          >
            {items.map((item) =>
              item.separator ? (
                <div key={item.key} role="separator" className="card-menu-separator" />
              ) : (
                <button
                  key={item.key}
                  type="button"
                  role="menuitem"
                  tabIndex={-1}
                  className={`card-menu-item${item.danger ? " danger" : ""}`}
                  onClick={() => {
                    closeMenu();
                    item.onSelect();
                  }}
                >
                  {item.label}
                </button>
              )
            )}
          </div>,
          document.body
        )}
    </>
  );
}
