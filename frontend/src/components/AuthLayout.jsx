import PageTopbar from "./PageTopbar";

// Centered card of the login, registration and password pages.
export default function AuthLayout({ variant = "reset", title, intro, children }) {
  return (
    <div className="auth-page">
      <PageTopbar />

      <main className="auth-content">
        <div className={`auth-card auth-card--${variant}`}>
          <h1>{title}</h1>
          {intro && <p>{intro}</p>}
          {children}
        </div>
      </main>
    </div>
  );
}
