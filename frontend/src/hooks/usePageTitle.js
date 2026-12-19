import { useEffect } from "react";

/** Set the browser tab title for the current page ("Board · JobTracker"). */
export default function usePageTitle(title) {
  useEffect(() => {
    document.title = title ? `${title} · JobTracker` : "JobTracker";
  }, [title]);
}
