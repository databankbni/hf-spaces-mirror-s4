import React from 'react';
import { NavLink } from 'react-router-dom';

const Sidebar = () => (
  <nav className="sidebar">
    <div className="logo">
      <div className="logo-mark">BL</div>
      <div className="logo-name">Brian Lupao</div>
      <div className="logo-sub">Software Engineer</div>
    </div>
    
    <div className="nav">
      <NavLink to="/" className={({ isActive }) => isActive ? "nav-item active" : "nav-item"}>
        <div className="nav-dot"></div> Home
      </NavLink>
      <NavLink to="/projects" className={({ isActive }) => isActive ? "nav-item active" : "nav-item"}>
        <div className="nav-dot"></div> Projects
      </NavLink>
      <NavLink to="/about" className={({ isActive }) => isActive ? "nav-item active" : "nav-item"}>
        <div className="nav-dot"></div> About
      </NavLink>
      <NavLink to="/experience" className={({ isActive }) => isActive ? "nav-item active" : "nav-item"}>
        <div className="nav-dot"></div> Experience
      </NavLink>
      <NavLink to="/blog" className={({ isActive }) => isActive ? "nav-item active" : "nav-item"}>
        <div className="nav-dot"></div> Blog <span className="nav-live">New</span>
      </NavLink>
      <NavLink to="/now" className={({ isActive }) => isActive ? "nav-item active" : "nav-item"}>
        <div className="nav-dot"></div> Now
      </NavLink>
      <NavLink to="/contact" className={({ isActive }) => isActive ? "nav-item active" : "nav-item"}>
        <div className="nav-dot"></div> Contact
      </NavLink>
      <NavLink to="/admin/dashboard" className={({ isActive }) => isActive ? "nav-item active" : "nav-item"} style={{ marginTop: "24px", border: "1px solid var(--border)" }}>
        <div className="nav-dot" style={{ color: "var(--jade)" }}></div> Admin
      </NavLink>
    </div>
    
    <div className="sidebar-footer">
      <div className="avatar-row">
        <div className="avatar">BL</div>
        <div className="avatar-info">
          <div className="avatar-name">System Active</div>
          <div className="avatar-role" style={{ color: "var(--jade)" }}>● All systems operational</div>
        </div>
      </div>
    </div>
  </nav>
);

export default Sidebar;
