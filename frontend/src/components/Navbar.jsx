import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/useAuth";
import { getApiErrorMessage } from "../utils/errorMessages";

export default function Navbar() {
  const { user, isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();
  const [logoutError, setLogoutError] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);

  const closeMenu = () => setMenuOpen(false);

  const handleLogout = async () => {
    setLogoutError("");
    closeMenu();
    try {
      await logout();
      navigate("/login", { replace: true });
    } catch (error) {
      setLogoutError(
        `You are still logged in. ${getApiErrorMessage(error, "Please try again.")}`
      );
    }
  };

  return (
    <header className="site-header">
      <div className="header-inner">
        <div className="header-bar">
          <Link
            to={isAuthenticated ? "/dashboard" : "/login"}
            className="brand"
            onClick={closeMenu}
          >
            Growwise
          </Link>
          <button
            type="button"
            className="btn-secondary nav-toggle"
            aria-expanded={menuOpen}
            aria-controls="main-nav"
            onClick={() => setMenuOpen((prev) => !prev)}
          >
            {menuOpen ? "Close" : "Menu"}
          </button>
        </div>

        <nav
          id="main-nav"
          aria-label="Main navigation"
          className={menuOpen ? "nav-links nav-open" : "nav-links"}
        >
          {isAuthenticated ? (
            <>
              <NavLink to="/dashboard" onClick={closeMenu}>
                Dashboard
              </NavLink>
              <NavLink to="/opportunities" onClick={closeMenu}>
                Opportunities
              </NavLink>
              <NavLink to="/workspace" onClick={closeMenu}>
                AI Workspace
              </NavLink>
              <NavLink to="/resume" onClick={closeMenu}>
                Resume Check
              </NavLink>
              <NavLink to="/assessments/new" onClick={closeMenu}>
                Assessments
              </NavLink>
              <NavLink to="/progress" onClick={closeMenu}>
                Progress
              </NavLink>
              <NavLink to="/profile" onClick={closeMenu}>
                Student Profile
              </NavLink>
              <span className="nav-user" title={user?.name || ""}>
                {user?.name}
              </span>
              <button
                type="button"
                className="btn-secondary nav-logout"
                onClick={handleLogout}
              >
                Log out
              </button>
            </>
          ) : (
            <>
              <NavLink to="/login" onClick={closeMenu}>
                Log in
              </NavLink>
              <NavLink to="/register" onClick={closeMenu}>
                Register
              </NavLink>
            </>
          )}
        </nav>
      </div>
      {logoutError && (
        <p role="alert" className="banner banner-error">
          {logoutError}
        </p>
      )}
    </header>
  );
}
