import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

/**
 * Renders children only when a user is logged in.
 * Redirects to /signin otherwise.
 */
export default function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="min-h-screen pt-[58px]" style={{ background: 'var(--bg)', color: 'var(--text)' }}>
        <div className="mx-auto max-w-3xl px-6 py-12 text-sm" style={{ color: 'var(--text2)' }}>
          Loading dashboard...
        </div>
      </div>
    );
  }

  return user ? children : <Navigate to="/signin" replace state={{ from: location }} />;
}
