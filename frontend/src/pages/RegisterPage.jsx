import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/useAuth";
import { getApiErrorMessage } from "../utils/errorMessages";

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setErrorMessage("");

    const trimmedName = name.trim();
    const trimmedEmail = email.trim();

    if (!trimmedName) {
      setErrorMessage("Please enter your full name.");
      return;
    }

    if (password.length < 8) {
      setErrorMessage("Password must be at least 8 characters long.");
      return;
    }

    setIsSubmitting(true);
    try {
      await register({
        name: trimmedName,
        email: trimmedEmail,
        password,
      });
      navigate("/login", {
        replace: true,
        state: {
          registeredMessage: "Account created successfully. Please log in.",
        },
      });
    } catch (error) {
      setErrorMessage(
        getApiErrorMessage(error, "Unable to create your account.")
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <main className="page-container">
      <section className="card auth-card" aria-labelledby="register-heading">
        <h1 id="register-heading">Create your Growwise account</h1>
        <p className="subtitle">
          Start preparing for software engineering roles with a tailored plan.
        </p>

        {errorMessage && (
          <p className="banner banner-error" role="alert">
            {errorMessage}
          </p>
        )}

        <form onSubmit={handleSubmit} className="stack-form">
          <div className="form-field">
            <label htmlFor="register-name">
              Full name <span aria-hidden="true">*</span>
            </label>
            <input
              id="register-name"
              name="name"
              type="text"
              autoComplete="name"
              maxLength={100}
              value={name}
              onChange={(event) => {
                setName(event.target.value);
                if (errorMessage) setErrorMessage("");
              }}
              required
            />
          </div>

          <div className="form-field">
            <label htmlFor="register-email">
              Email <span aria-hidden="true">*</span>
            </label>
            <input
              id="register-email"
              name="email"
              type="email"
              autoComplete="username"
              spellCheck={false}
              value={email}
              onChange={(event) => {
                setEmail(event.target.value);
                if (errorMessage) setErrorMessage("");
              }}
              required
            />
          </div>

          <div className="form-field">
            <label htmlFor="register-password">
              Password <span aria-hidden="true">*</span>
            </label>
            <div className="password-row">
              <input
                id="register-password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                minLength={8}
                maxLength={128}
                aria-describedby="register-password-help"
                value={password}
                onChange={(event) => {
                  setPassword(event.target.value);
                  if (errorMessage) setErrorMessage("");
                }}
                required
              />
              <button
                type="button"
                className="btn-secondary"
                aria-pressed={showPassword}
                onClick={() => setShowPassword((prev) => !prev)}
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
            <span id="register-password-help" className="field-hint">
              Minimum 8 characters.
            </span>
          </div>

          <button
            type="submit"
            className="btn-primary"
            disabled={isSubmitting}
          >
            {isSubmitting ? "Creating account..." : "Create account"}
          </button>
        </form>

        <p className="form-footer">
          Already have an account? <Link to="/login">Log in</Link>
        </p>
      </section>
    </main>
  );
}
