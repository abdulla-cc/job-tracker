/**
 * AppLayout: the shell around every signed-in page (account menu, bottom nav),
 * behind ProtectedRoute. Replaces six copies of the same markup in App.jsx.
 */

import ProtectedRoute from "./ProtectedRoute";
import AccountMenu from "./AccountMenu";
import BottomNav from "./BottomNav";

export default function AppLayout({ children }) {
  return (
    <ProtectedRoute>
      <div className="app-layout">
        <AccountMenu />
        <main className="app-main">{children}</main>
        <BottomNav />
      </div>
    </ProtectedRoute>
  );
}
