"use client";

import { useState } from "react";
import { useAuth } from "@/lib/auth-context";

const ROLE_BADGE: Record<string, string> = {
  admin:    "bg-red-50 text-red-700 border-red-200",
  reviewer: "bg-amber-50 text-amber-700 border-amber-200",
  user:     "bg-gray-50 text-gray-500 border-gray-200",
};

export default function NavBar() {
  const { user, signOut } = useAuth();
  const [showSignOutModal, setShowSignOutModal] = useState(false);
  const canBrowseControls = user?.role === "admin" || user?.role === "reviewer";

  return (
    <>
      <header className="sticky top-0 z-50 bg-white/80 backdrop-blur-md border-b border-gray-200/70 shadow-sm">
      <div className="max-w-[1600px] mx-auto px-6 h-14 flex items-center gap-4">

        {/* Brand */}
        <a href="/" className="flex items-center gap-2.5 group flex-shrink-0">
          <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-indigo-600 to-violet-600 flex items-center justify-center shadow-sm group-hover:shadow-indigo-300 transition-shadow">
            <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M9 12.75L11.25 15 15 9.75m-3-7.036A11.959 11.959 0 013.598 6 11.99 11.99 0 003 9.749c0 5.592 3.824 10.29 9 11.623 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.571-.598-3.751h-.152c-3.196 0-6.1-1.248-8.25-3.285z" />
            </svg>
          </div>
          <span className="text-[15px] font-bold text-gray-900 tracking-tight group-hover:text-indigo-700 transition-colors">
            ethiksa<span className="text-indigo-600">-cer</span>
          </span>
        </a>

        <div className="h-5 w-px bg-gray-200 flex-shrink-0" />

        <span className="hidden sm:inline-flex items-center gap-2 text-xs text-gray-400 font-medium tracking-wide">
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-indigo-50 border border-indigo-100 text-indigo-500 text-[11px] font-semibold">
            AIGAP
          </span>
          Code Ethics Reviewer
        </span>

        {/* Right nav */}
        <nav className="flex items-center gap-1 ml-auto">
          <a href="/history" className="inline-flex items-center gap-1.5 px-4 py-1.5 text-sm font-medium text-gray-600 hover:text-indigo-700 hover:bg-indigo-50 rounded-lg transition-colors">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            History
          </a>
          <a href="/info" target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 px-4 py-1.5 text-sm font-medium text-gray-600 hover:text-indigo-700 hover:bg-indigo-50 rounded-lg transition-colors">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M11.25 11.25l.041-.02a.75.75 0 011.063.852l-.708 2.836a.75.75 0 001.063.853l.041-.021M21 12a9 9 0 11-18 0 9 9 0 0118 0zm-9-3.75h.008v.008H12V8.25z" />
            </svg>
            Info
          </a>
          <a href="/intake" className="inline-flex items-center gap-1.5 px-4 py-1.5 text-sm font-medium text-gray-600 hover:text-indigo-700 hover:bg-indigo-50 rounded-lg transition-colors">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
            </svg>
            New Review
          </a>
          {canBrowseControls && (
            <a href="/controls" className="inline-flex items-center gap-1.5 px-4 py-1.5 text-sm font-medium text-gray-600 hover:text-indigo-700 hover:bg-indigo-50 rounded-lg transition-colors">
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M8.25 6.75h12M8.25 12h12m-12 5.25h12M3.75 6.75h.007v.008H3.75V6.75zm.375 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zM3.75 12h.007v.008H3.75V12zm.375 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm-.375 5.25h.007v.008H3.75v-.008zm.375 0a.375.375 0 11-.75 0 .375.375 0 01.75 0z" />
              </svg>
              Controls
            </a>
          )}

          {/* Admin panel — only for admins */}
          {user?.role === "admin" && (
            <a href="/admin" className="inline-flex items-center gap-1.5 px-4 py-1.5 text-sm font-medium text-red-600 hover:text-red-700 hover:bg-red-50 rounded-lg transition-colors">
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
              </svg>
              Admin
            </a>
          )}

          {/* User identity + sign-out */}
          {user && (
            <>
              <div className="h-5 w-px bg-gray-200 mx-1 flex-shrink-0" />
              <div className="flex items-center gap-2 flex-shrink-0">
                <span className="hidden sm:block text-xs text-gray-600 font-medium max-w-[120px] truncate">
                  {user.name}
                </span>
                <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border capitalize ${ROLE_BADGE[user.role] ?? ROLE_BADGE.user}`}>
                  {user.role}
                </span>
                <button
                  onClick={() => setShowSignOutModal(true)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium text-gray-500 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                >
                  Sign out
                </button>
              </div>
            </>
          )}
        </nav>
      </div>

      </header>
      {showSignOutModal && (
        <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/40 backdrop-blur-sm px-4">
          <div className="w-full max-w-md rounded-2xl border border-gray-200 bg-white p-6 shadow-xl">
            <h2 className="text-base font-semibold text-gray-900">Sign out?</h2>
            <p className="mt-2 text-sm text-gray-600">Are you sure you want to sign out of your account?</p>
            <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
              <button type="button" onClick={() => setShowSignOutModal(false)} className="px-4 py-2.5 text-sm font-semibold text-gray-700 rounded-xl border border-gray-200 bg-white hover:bg-gray-50 transition-colors">No, stay here</button>
              <button type="button" onClick={signOut} className="px-4 py-2.5 text-sm font-semibold text-white rounded-xl bg-red-600 hover:bg-red-700 transition-colors">Yes, sign out</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
