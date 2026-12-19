/**
 * AccountMenu: the signed-in user's email and "Sign out", top right.
 *
 * Sign out used to be a tab in the bottom nav, next to everyday actions, so
 * one mis-tap ended the session. Big apps keep it behind an account menu.
 */

import { useNavigate } from "react-router-dom";
import { CircleUserRound } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import CardMenu from "./CardMenu";
import "./AccountMenu.css";

export default function AccountMenu() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const name = user?.is_demo ? "Demo account" : user?.email;

  return (
    <div className="account-menu">
      <CardMenu
        label="Account menu"
        buttonClassName="account-menu-btn"
        trigger={
          <>
            <CircleUserRound aria-hidden="true" size={18} />
            <span className="account-menu-name">{name}</span>
          </>
        }
        items={[
          {
            key: "logout",
            label: "Sign out",
            onSelect: async () => {
              await logout();
              navigate("/login");
            },
          },
        ]}
      />
    </div>
  );
}
