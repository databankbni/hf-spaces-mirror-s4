import { Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import Navbar from './components/Navbar';
import Cursor from './components/Cursor';

// Pages
import Home       from './pages/Home';
import Blog       from './pages/Blog';
import Article    from './pages/Article';
import Projects   from './pages/Projects';
import About      from './pages/About';
import Experience from './pages/Experience';
import Now        from './pages/Now';
import Contact    from './pages/Contact';
import SignIn     from './pages/SignIn';
import SignUp     from './pages/SignUp';
import Dashboard  from './pages/Dashboard';
import NotFound   from './pages/NotFound';

function RequireAdmin({ children }) {
  const { user, isAdmin } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to="/signin" state={{ from: location }} replace />;
  if (!isAdmin) return <Navigate to="/" replace />;
  return children;
}

function AppInner() {
  return (
    <>
      <Cursor />
      <Navbar />
      <Routes>
        <Route path="/"            element={<Home />} />
        <Route path="/blog"        element={<Blog />} />
        <Route path="/blog/:slug"  element={<Article />} />
        <Route path="/projects"    element={<Projects />} />
        <Route path="/about"       element={<About />} />
        <Route path="/experience"  element={<Experience />} />
        <Route path="/now"         element={<Now />} />
        <Route path="/contact"     element={<Contact />} />
        <Route path="/signin"      element={<SignIn />} />
        <Route path="/signup"      element={<SignUp />} />
        <Route
          path="/dashboard/*"
          element={
            <RequireAdmin>
              <Dashboard />
            </RequireAdmin>
          }
        />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppInner />
    </AuthProvider>
  );
}
