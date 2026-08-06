import React from "react";
import Header from "./Header";

/**
 * TopBar component – renders the site header and any future top navigation elements.
 * Currently it simply forwards to the existing Header component, which already
 * includes the dark‑mode toggle and user avatar controls.
 */
export default function TopBar() {
  return (
    <header className="topbar">
      <Header />
    </header>
  );
}
