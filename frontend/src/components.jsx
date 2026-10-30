
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "./AuthContext";

const STATUS = {
  collecting: "bg-amber-50 text-amber-800 ring-amber-200",
  escalated: "bg-violet-50 text-violet-800 ring-violet-200",
  info_requested: "bg-sky-50 text-sky-800 ring-sky-200",
  approved: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  rejected: "bg-rose-50 text-rose-800 ring-rose-200",
};

export function StatusBadge({ status }) {
  const label = status
    ? status.replaceAll("_", " ")
    : "Unknown";

  return (
    <span
      className={`inline-flex shrink-0 items-center rounded-full px-3 py-1.5 text-xs font-semibold uppercase tracking-wider ring-1 ring-inset ${
        STATUS[status] ||
        "bg-stone-50 text-stone-700 ring-stone-200"
      }`}
    >
      <span className="mr-2 h-1.5 w-1.5 rounded-full bg-current" />
      {label}
    </span>
  );
}

export function Layout({ children }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const navClass = ({ isActive }) =>
    `rounded-full px-3 py-2 text-sm font-medium transition-colors ${
      isActive
        ? "bg-[#f0e5d8] text-berry"
        : "text-ink/65 hover:bg-[#f5eee5] hover:text-berry"
    }`;

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <div className="flex min-h-screen flex-col bg-paper text-ink">

      {/* Header */}

      <header className="sticky top-0 z-30 shrink-0 border-b border-ink/10 bg-[#fbf7f0]/95 backdrop-blur-md">
        <div className="mx-auto flex min-h-[64px] max-w-7xl flex-wrap items-center justify-between gap-3 px-5 py-2 sm:px-6 lg:px-8">

          <Link
            to={user?.role === "agent" ? "/agent" : "/"}
            className="font-display text-2xl font-semibold tracking-tight text-ink"
          >
            Prismberry<span className="text-berry">.</span>
          </Link>

          {user && (
            <nav className="flex flex-wrap items-center justify-end gap-1 sm:gap-2">

              {user.role === "agent" ? (
                <NavLink
                  to="/agent"
                  end
                  className={navClass}
                >
                  Escalations
                </NavLink>
              ) : (
                <>
                  <NavLink
                    to="/"
                    end
                    className={navClass}
                  >
                    Claims
                  </NavLink>

                  <NavLink
                    to="/claims/new"
                    className={navClass}
                  >
                    New claim
                  </NavLink>
                </>
              )}

              <span className="hidden border-l border-ink/10 pl-3 font-mono text-xs text-ink/55 md:inline">
                {user.email}
              </span>

              <button
                type="button"
                onClick={handleLogout}
                className="ml-1 rounded-full border border-ink/15 px-4 py-2 text-sm transition-colors hover:border-berry hover:text-berry"
              >
                Log out
              </button>

            </nav>
          )}

        </div>
      </header>

      {/* Main content */}

      <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col justify-center px-5 py-4 sm:px-6 lg:px-8">
        {children}
      </main>

      {/* Footer */}

      <footer className="shrink-0 border-t border-ink/10 px-5 py-3 text-center text-xs text-ink/45">
        Prismberry · AI-powered refund and claims support
        <span className="mx-2">·</span>
        Refunds are simulated
      </footer>

    </div>
  );
}

export function EmptyState({ title, body, action }) {
  return (
    <div className="card flex min-h-[220px] flex-col items-center justify-center px-6 py-10 text-center">

      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-[#f2e8dc] text-2xl text-berry">
        ◇
      </div>

      <h2 className="font-display text-2xl font-semibold">
        {title}
      </h2>

      <p className="mt-2 max-w-md text-sm leading-6 text-ink/60">
        {body}
      </p>

      {action}

    </div>
  );
}

export function ErrorBanner({ error }) {
  if (!error) return null;

  return (
    <div
      role="alert"
      className="mb-5 flex items-start gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900"
    >
      <span className="font-bold">!</span>
      <span>{error}</span>
    </div>
  );
}
