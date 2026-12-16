import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/useAuth";

export default function Navbar() {
  const { user, isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login", { replace: true });
  };

  return (
    <header className="site-header">
      <div className="header-inner">
        <Link to={isAuthenticated ? "/dashboard" : "/login"} className="brand">
          Growwise
        </Link>

        <nav aria-label="Main navigation" className="nav-links">
          {isAuthenticated ? (
            <>
              <NavLink to="/dashboard">Dashboard</NavLink>
              <NavLink to="/opportunities">Opportunities</NavLink>
              <NavLink to="/assessments/new">Assessments</NavLink>
              <NavLink to="/progress">Progress</NavLink>
              <NavLink to="/profile">Student Profile</NavLink>
              <span className="nav-user">{user?.name}</span>
              <button
                type="button"
                className="btn-secondary"
                onClick={handleLogout}
              >
                Log out
              </button>
            </>
          ) : (
            <>
              <NavLink to="/login">Log in</NavLink>
              <NavLink to="/register">Register</NavLink>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
