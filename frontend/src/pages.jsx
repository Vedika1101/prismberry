import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { api, getToken, wsUrl } from "./api";
import { useAuth } from "./AuthContext";
import { EmptyState, ErrorBanner, Layout, StatusBadge } from "./components";

function parseJson(raw) {
  if (!raw) return null;

  try {
    return JSON.parse(raw);
  } catch {
    return { raw };
  }
}

/* ================================================
   AUTHENTICATED IMAGE
================================================ */

function AuthenticatedImage({ src, alt }) {
  const [imageUrl, setImageUrl] = useState("");
  const [error, setError] = useState(false);

  useEffect(() => {
    let objectUrl;
    let cancelled = false;

    async function loadImage() {
      try {
        const token = getToken();

        if (!token) {
          throw new Error("Authentication token missing");
        }

        const response = await fetch(src, {
          method: "GET",
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });

        if (!response.ok) {
          throw new Error("Unable to load customer evidence");
        }

        const blob = await response.blob();

        if (cancelled) return;

        objectUrl = URL.createObjectURL(blob);
        setImageUrl(objectUrl);
      } catch (err) {
        if (!cancelled) {
          console.error("Evidence image loading failed:", err);
          setError(true);
        }
      }
    }

    loadImage();

    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [src]);

  if (error) {
    return (
      <div className="rounded-xl bg-rose-50 p-4 text-sm text-rose-700">
        Unable to load customer evidence. Please refresh and try again.
      </div>
    );
  }

  if (!imageUrl) {
    return (
      <div className="rounded-xl bg-[#f5eee4] p-4 text-sm text-ink/50">
        Loading customer evidence...
      </div>
    );
  }

  return (
    <img
      src={imageUrl}
      alt={alt}
      className="max-h-80 w-full rounded-xl object-contain"
    />
  );
}

/* ================================================
   AI ASSESSMENT DISPLAY HELPERS
================================================ */

function formatLabel(value) {
  return String(value)
    .replace(/_/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function formatConfidence(value) {
  if (typeof value !== "number") return value || "—";

  return `${Math.round(value <= 1 ? value * 100 : value)}%`;
}

function formatAssessmentValue(value) {
  if (value === null || value === undefined || value === "") {
    return "—";
  }

  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }

  if (Array.isArray(value)) {
    return value.length ? value.join(", ") : "None";
  }

  if (typeof value === "object") {
    return JSON.stringify(value);
  }

  return String(value);
}

/* ================================================
   VISION FINDINGS
================================================ */

function VisionFindings({ vision }) {
  if (!vision) {
    return (
      <p className="mt-3 text-sm text-ink/55">
        No vision analysis available.
      </p>
    );
  }

  const findings = [
    {
      label: "Defect visible",
      value:
        typeof vision.defect_visible === "boolean"
          ? vision.defect_visible ? "Yes" : "No"
          : "Not specified",
      positive: vision.defect_visible === true,
    },
    {
      label: "Evidence usable",
      value:
        typeof vision.usable_as_evidence === "boolean"
          ? vision.usable_as_evidence ? "Yes" : "No"
          : "Not specified",
      positive: vision.usable_as_evidence === true,
    },
    {
      label: "Uncertainty detected",
      value:
        typeof vision.uncertain === "boolean"
          ? vision.uncertain ? "Yes" : "No"
          : "Not specified",
      positive: vision.uncertain === false,
    },
    {
      label: "Confidence",
      value: formatConfidence(vision.confidence),
    },
  ];

  return (
    <div className="mt-3 space-y-3">
      <div className="grid grid-cols-2 gap-3">
        {findings.map((item) => (
          <div
            key={item.label}
            className="rounded-xl border border-ink/10 bg-[#fdfaf5] p-3"
          >
            <p className="text-xs text-ink/55">{item.label}</p>

            <p
              className={`mt-1 text-sm font-semibold ${
                item.positive === true
                  ? "text-emerald-800"
                  : item.positive === false
                    ? "text-rose-700"
                    : "text-ink"
              }`}
            >
              {item.value}
            </p>
          </div>
        ))}
      </div>

      <div className="rounded-xl bg-[#f5eee4] p-3">
        <p className="text-xs font-semibold text-ink/65">
          Observed defects
        </p>

        <p className="mt-1 text-sm leading-6">
          {Array.isArray(vision.observed_defects)
            ? vision.observed_defects.length
              ? vision.observed_defects.join(", ")
              : "No visible defects identified."
            : formatAssessmentValue(vision.observed_defects)}
        </p>
      </div>

      {vision.quality_notes && (
        <div className="rounded-xl bg-[#f5eee4] p-3">
          <p className="text-xs font-semibold text-ink/65">
            Image quality notes
          </p>

          <p className="mt-1 text-sm leading-6">
            {vision.quality_notes}
          </p>
        </div>
      )}

      {vision.uncertainty_reason && (
        <div className="rounded-xl bg-amber-50 p-3">
          <p className="text-xs font-semibold text-amber-800">
            Uncertainty explanation
          </p>

          <p className="mt-1 text-sm leading-6 text-amber-900">
            {vision.uncertainty_reason}
          </p>
        </div>
      )}
    </div>
  );
}

/* ================================================
   POLICY EVALUATION
================================================ */

function PolicyEvaluation({ policy }) {
  if (!policy) {
    return (
      <p className="text-sm text-ink/55">
        No policy evaluation available.
      </p>
    );
  }

  const checks = Array.isArray(policy.checks) ? policy.checks : [];
  const passed = checks.filter((check) => check.passed === true).length;
  const failed = checks.filter((check) => check.passed === false).length;
  const unverified = checks.length - passed - failed;

  const summary = [
    ["Overall result", policy.passed],
    ["Eligible", policy.eligible],
    ["Decision", policy.decision],
  ].filter(([, value]) => value !== undefined && value !== null);

  return (
    <div className="mt-4 space-y-4">
      {summary.length > 0 && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {summary.map(([label, value]) => (
            <div key={label} className="rounded-xl border border-ink/10 bg-[#fdfaf5] p-3">
              <p className="text-xs text-ink/55">{label}</p>
              <p className="mt-1 break-words text-sm font-semibold">
                {typeof value === "boolean"
                  ? value ? "Passed" : "Not passed"
                  : formatAssessmentValue(value)}
              </p>
            </div>
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800">
          {passed} passed
        </span>
        <span className="rounded-full bg-rose-50 px-3 py-1 text-xs font-medium text-rose-700">
          {failed} failed
        </span>
        {unverified > 0 && (
          <span className="rounded-full bg-stone-100 px-3 py-1 text-xs font-medium text-stone-700">
            {unverified} not specified
          </span>
        )}
        <span className="text-xs text-ink/50">{checks.length} policy checks</span>
      </div>

      {checks.length > 0 ? (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {checks.map((check, index) => (
            <div
              key={`${check.rule || "check"}-${index}`}
              className="flex min-w-0 items-start gap-3 rounded-xl border border-ink/10 bg-[#fdfaf5] p-3"
            >
              <span
                className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                  check.passed === true
                    ? "bg-emerald-100 text-emerald-800"
                    : check.passed === false
                      ? "bg-rose-100 text-rose-700"
                      : "bg-stone-100 text-stone-600"
                }`}
              >
                {check.passed === true ? "✓" : check.passed === false ? "✕" : "—"}
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold leading-5">
                  {formatLabel(check.rule || `Check ${index + 1}`)}
                </p>
                {check.detail !== undefined && (
                  <p className="mt-1 break-words text-xs leading-5 text-ink/60">
                    {formatAssessmentValue(check.detail)}
                  </p>
                )}
                <p
                  className={`mt-1 text-xs font-medium ${
                    check.passed === true
                      ? "text-emerald-800"
                      : check.passed === false
                        ? "text-rose-700"
                        : "text-ink/50"
                  }`}
                >
                  {check.passed === true ? "Passed" : check.passed === false ? "Failed" : "Not specified"}
                </p>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-sm text-ink/55">No individual policy checks were returned.</p>
      )}

      {policy.reason && (
        <div className="rounded-xl bg-[#f5eee4] p-3">
          <p className="text-xs font-semibold text-ink/65">Evaluation reason</p>
          <p className="mt-1 text-sm leading-6">{policy.reason}</p>
        </div>
      )}
    </div>
  );
}

/* ================================================
   LOGIN PAGE
================================================ */

export function LoginPage() {
  const { login, user } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    email: "customer@demo.com",
    password: "Demo123!",
  });

  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) {
    return (
      <Navigate
        to={user.role === "agent" ? "/agent" : "/"}
        replace
      />
    );
  }

  async function onSubmit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);

    try {
      const next = await login(form.email, form.password);
      navigate(next.role === "agent" ? "/agent" : "/");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function selectDemo(role) {
    setForm(
      role === "customer"
        ? { email: "customer@demo.com", password: "Demo123!" }
        : { email: "agent@demo.com", password: "Agent123!" }
    );

    setError("");
  }

  return (
    <Layout>
      <div className="mx-auto grid w-full max-w-5xl overflow-hidden rounded-3xl border border-ink/10 bg-white shadow-sm lg:grid-cols-2">
        <section className="flex flex-col justify-between bg-[#ede1d2] p-6 sm:p-8 lg:p-9">
          <div>
            <p className="section-label text-berry">
              THE REFUND DESK
            </p>

            <h1 className="mt-5 max-w-sm font-display text-4xl font-semibold leading-tight">
              A simpler way to resolve your claims.
            </h1>

            <p className="mt-4 max-w-sm text-base leading-7 text-ink/65">
              Prismberry brings conversational AI, visual evidence analysis
              and human review together in one claims support workspace.
            </p>
          </div>

          <div className="mt-7 border-t border-ink/10 pt-4">
            <p className="font-display text-xl">Prismberry.</p>
            <p className="mt-1 text-xs text-ink/55">
              AI-powered refund and claims support
            </p>
          </div>
        </section>

        <section className="p-6 sm:p-8 lg:p-9">
          <p className="section-label">WELCOME BACK</p>

          <h2 className="mt-2 font-display text-4xl font-semibold">
            Sign in
          </h2>

          <p className="mt-2 text-sm leading-6 text-ink/60">
            Access your claims workspace using your account.
          </p>

          <div className="mt-5 grid grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => selectDemo("customer")}
              className={`rounded-xl border p-3 text-left transition ${
                form.email === "customer@demo.com"
                  ? "border-berry bg-[#f8eeee]"
                  : "border-ink/10 hover:border-berry/40"
              }`}
            >
              <span className="block text-sm font-semibold">Customer</span>
              <span className="mt-1 block text-xs text-ink/55">
                View claims
              </span>
            </button>

            <button
              type="button"
              onClick={() => selectDemo("agent")}
              className={`rounded-xl border p-3 text-left transition ${
                form.email === "agent@demo.com"
                  ? "border-berry bg-[#f8eeee]"
                  : "border-ink/10 hover:border-berry/40"
              }`}
            >
              <span className="block text-sm font-semibold">Agent</span>
              <span className="mt-1 block text-xs text-ink/55">
                Review claims
              </span>
            </button>
          </div>

          <ErrorBanner error={error} />

          <form onSubmit={onSubmit} className="mt-5 space-y-4">
            <div>
              <label className="mb-2 block text-sm font-medium">
                Email address
              </label>

              <input
                required
                type="email"
                autoComplete="username"
                className="input-field"
                placeholder="you@example.com"
                value={form.email}
                onChange={(e) =>
                  setForm({ ...form, email: e.target.value })
                }
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium">
                Password
              </label>

              <input
                required
                type="password"
                autoComplete="current-password"
                className="input-field"
                placeholder="Enter your password"
                value={form.password}
                onChange={(e) =>
                  setForm({ ...form, password: e.target.value })
                }
              />
            </div>

            <button
              disabled={busy}
              className="btn-primary w-full"
              type="submit"
            >
              {busy ? "Signing in..." : "Continue to Prismberry"}
            </button>
          </form>

          <p className="mt-5 text-sm text-ink/65">
            New customer?{" "}
            <Link
              className="font-semibold text-berry hover:underline"
              to="/register"
            >
              Create an account
            </Link>
          </p>

          <p className="mt-5 border-t border-ink/10 pt-4 text-xs leading-5 text-ink/45">
            Demo accounts are provided for project evaluation.
            Refunds and financial transactions are simulated.
          </p>
        </section>
      </div>
    </Layout>
  );
}

/* ================================================
   REGISTER PAGE
================================================ */

export function RegisterPage() {
  const { register, user } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
  });

  const [error, setError] = useState("");

  if (user) return <Navigate to="/" replace />;

  async function onSubmit(e) {
    e.preventDefault();
    setError("");

    try {
      await register(form);
      navigate("/");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <Layout>
      <div className="mx-auto max-w-md card p-8">
        <p className="section-label text-berry">GET STARTED</p>

        <h1 className="mt-2 font-display text-4xl">
          Create account
        </h1>

        <ErrorBanner error={error} />

        <form className="mt-6 space-y-4" onSubmit={onSubmit}>
          <input
            required
            placeholder="Full name"
            className="input-field"
            value={form.full_name}
            onChange={(e) =>
              setForm({ ...form, full_name: e.target.value })
            }
          />

          <input
            required
            type="email"
            placeholder="Email"
            className="input-field"
            value={form.email}
            onChange={(e) =>
              setForm({ ...form, email: e.target.value })
            }
          />

          <input
            required
            minLength={8}
            type="password"
            placeholder="Password (8+ chars)"
            className="input-field"
            value={form.password}
            onChange={(e) =>
              setForm({ ...form, password: e.target.value })
            }
          />

          <button className="btn-primary w-full" type="submit">
            Create account
          </button>
        </form>
      </div>
    </Layout>
  );
}

/* ================================================
   CUSTOMER DASHBOARD
================================================ */

export function CustomerHome() {
  const [claims, setClaims] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.claims()
      .then(setClaims)
      .catch((e) => setError(e.message));
  }, []);

  const stats = claims
    ? {
        total: claims.length,
        approved: claims.filter((c) => c.status === "approved").length,
        rejected: claims.filter((c) => c.status === "rejected").length,
        pending: claims.filter(
          (c) => !["approved", "rejected"].includes(c.status)
        ).length,
      }
    : null;

  const summaryCards = [
    {
      label: "Total claims",
      value: stats?.total ?? "—",
      description: "All submitted requests",
      color: "text-ink",
      dot: "bg-stone-500",
    },
    {
      label: "Approved",
      value: stats?.approved ?? "—",
      description: "Successfully resolved",
      color: "text-emerald-800",
      dot: "bg-emerald-500",
    },
    {
      label: "Rejected",
      value: stats?.rejected ?? "—",
      description: "Claims not approved",
      color: "text-rose-800",
      dot: "bg-rose-500",
    },
    {
      label: "In progress",
      value: stats?.pending ?? "—",
      description: "Awaiting a decision",
      color: "text-amber-800",
      dot: "bg-amber-500",
    },
  ];

  return (
    <Layout>
      <div className="space-y-7">
        <section className="flex flex-wrap items-center justify-between gap-5">
          <div>
            <p className="section-label text-berry">
              CUSTOMER WORKSPACE
            </p>

            <h1 className="mt-2 font-display text-4xl font-semibold tracking-tight sm:text-5xl">
              Your claims
            </h1>

            <p className="mt-2 text-sm text-ink/60 sm:text-base">
              Manage your requests and keep track of their progress.
            </p>
          </div>

          <Link
            to="/claims/new"
            className="btn-primary rounded-full px-6"
          >
            + Start a claim
          </Link>
        </section>

        <ErrorBanner error={error} />

        <section>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-display text-xl font-semibold">
              Overview
            </h2>

            <span className="section-label">LIVE SUMMARY</span>
          </div>

          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {summaryCards.map((item) => (
              <div key={item.label} className="card p-4 sm:p-5">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-sm text-ink/60">
                    {item.label}
                  </p>

                  <span className={`h-2.5 w-2.5 rounded-full ${item.dot}`} />
                </div>

                <p className={`mt-3 font-display text-3xl font-semibold sm:text-4xl ${item.color}`}>
                  {item.value}
                </p>

                <p className="mt-1 text-xs text-ink/50">
                  {item.description}
                </p>
              </div>
            ))}
          </div>
        </section>

        <section>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-2xl font-semibold">
                Recent claims
              </h2>

              <p className="mt-1 text-sm text-ink/55">
                Your submitted refund and replacement requests.
              </p>
            </div>

            {claims && (
              <span className="font-mono text-xs text-ink/50">
                {claims.length} RECORDS
              </span>
            )}
          </div>

          {!claims && (
            <div className="card p-8 text-center text-sm text-ink/55">
              Loading your claims...
            </div>
          )}

          {claims?.length === 0 && (
            <EmptyState
              title="No claims yet"
              body="Start your first claim and let Prismberry guide you through the process."
              action={
                <Link
                  to="/claims/new"
                  className="btn-primary mt-5"
                >
                  Start a claim
                </Link>
              }
            />
          )}

          {claims?.length > 0 && (
            <div className="space-y-3">
              {claims.map((c) => (
                <Link
                  key={c.id}
                  to={`/claims/${c.id}`}
                  className="card card-hover group flex flex-col justify-between gap-4 p-4 sm:flex-row sm:items-center sm:px-6 sm:py-5"
                >
                  <div className="flex min-w-0 items-center gap-4">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#f1e7da] font-display text-lg text-berry">
                      {c.product_name?.charAt(0) || "C"}
                    </div>

                    <div className="min-w-0">
                      <h3 className="truncate font-display text-lg font-semibold transition-colors group-hover:text-berry sm:text-xl">
                        {c.product_name || "Untitled claim"}
                      </h3>

                      <p className="mt-1 font-mono text-xs text-ink/55">
                        {c.order_id || "Order pending"}
                        <span className="mx-2">·</span>
                        Claim #{c.id}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center justify-between gap-4 sm:justify-end">
                    <StatusBadge status={c.status} />

                    <span className="text-lg text-ink/35 transition-transform group-hover:translate-x-1 group-hover:text-berry">
                      →
                    </span>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </section>
      </div>
    </Layout>
  );
}

/* ================================================
   NEW CLAIM PAGE
================================================ */

export function NewClaimPage() {
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;

    started.current = true;

    api.createClaim()
      .then((c) => navigate(`/claims/${c.id}`, { replace: true }))
      .catch((e) => setError(e.message));
  }, [navigate]);

  return (
    <Layout>
      <ErrorBanner error={error} />
      <p>Opening a new claim…</p>
    </Layout>
  );
}

/* ================================================
   CUSTOMER CLAIM CHAT
================================================ */

export function ClaimChatPage() {
  const { id } = useParams();

  const [claim, setClaim] = useState(null);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const scroller = useRef(null);

  async function refresh() {
    const data = await api.claim(id);
    setClaim(data);
  }

  useEffect(() => {
    refresh().catch((e) => setError(e.message));
  }, [id]);

  useEffect(() => {
    scroller.current?.scrollTo(0, scroller.current.scrollHeight);
  }, [claim]);

  useEffect(() => {
    const socket = new WebSocket(wsUrl(id));

    socket.onmessage = () => refresh().catch(() => {});

    return () => socket.close();
  }, [id]);

  async function send(e) {
    e.preventDefault();

    if (!text.trim()) return;

    setBusy(true);
    setError("");

    try {
      await api.sendMessage(id, text.trim());
      setText("");
      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function onFile(e) {
    const file = e.target.files?.[0];
    if (!file) return;

    setBusy(true);
    setError("");

    try {
      await api.uploadImage(id, file);
      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  }

  const closed =
    claim && ["approved", "rejected"].includes(claim.status);

  const vision = parseJson(claim?.vision_json);
  const policy = parseJson(claim?.policy_json);

  return (
    <Layout>
      <ErrorBanner error={error} />

      {!claim && <p>Loading claim…</p>}

      {claim && (
        <div className="space-y-5">
          {/* CLAIM HEADER */}
          <section className="card flex flex-wrap items-center justify-between gap-4 p-5 sm:p-6">
            <div className="min-w-0">
              <p className="section-label text-berry">CLAIM WORKSPACE</p>
              <h1 className="mt-1 break-words font-display text-3xl font-semibold">
                {claim.product_name || "New claim"}
              </h1>
              <p className="mt-2 font-mono text-xs text-ink/55">
                Claim #{claim.id}
                {claim.order_id ? ` · ${claim.order_id}` : ""}
              </p>
            </div>
            <StatusBadge status={claim.status} />
          </section>

          {/* FULL-WIDTH CONVERSATION */}
          <section className="card flex min-w-0 h-[62vh] min-h-[480px] flex-col overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ink/10 px-5 py-4">
              <div>
                <h2 className="font-display text-xl font-semibold">Customer conversation</h2>
                <p className="mt-1 text-sm text-ink/55">
                  Share claim details, respond to questions and upload supporting evidence.
                </p>
              </div>
              <span className="section-label">
                {claim.messages?.length || 0} MESSAGES
              </span>
            </div>

            <div
              ref={scroller}
              className="flex-1 space-y-4 overflow-y-auto bg-[#fdfaf5] p-5 sm:p-6"
            >
              {claim.messages.map((m) => (
                <div
                  key={m.id}
                  className={`max-w-[min(78%,760px)] rounded-2xl px-4 py-3 ${
                    m.role === "customer"
                      ? "ml-auto bg-ink text-paper"
                      : "bg-[#efe4d4]"
                  }`}
                >
                  <p className="font-mono text-[10px] uppercase tracking-wide opacity-60">
                    {m.role}
                  </p>
                  <p className="mt-1 whitespace-pre-wrap break-words leading-6">
                    {m.content}
                  </p>
                </div>
              ))}
            </div>

            <form
              onSubmit={send}
              className="flex flex-wrap items-center gap-2 border-t border-ink/10 bg-white p-3 sm:p-4"
            >
              <input
                disabled={closed || busy}
                className="input-field min-w-0 flex-1"
                placeholder={closed ? "This claim is closed" : "Describe the issue…"}
                value={text}
                onChange={(e) => setText(e.target.value)}
              />

              <label className="flex cursor-pointer items-center rounded-xl border border-ink/20 px-4 py-3 text-sm transition hover:bg-paper">
                Photo
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  hidden
                  onChange={onFile}
                  disabled={closed || busy}
                />
              </label>

              <button
                disabled={closed || busy || !text.trim()}
                className="btn-primary"
                type="submit"
              >
                {busy ? "Sending..." : "Send"}
              </button>
            </form>
          </section>

          {/* CLAIM INFORMATION GRID */}
          <section>
            <div className="mb-4">
              <h2 className="font-display text-2xl font-semibold">Claim information</h2>
              <p className="mt-1 text-sm text-ink/55">
                Extracted information, current decision and submitted evidence.
              </p>
            </div>

            <div className="grid items-stretch gap-5 md:grid-cols-2 xl:grid-cols-3">
              {/* EXTRACTED DETAILS */}
              <div className="card h-full min-w-0 p-5">
                <h3 className="font-display text-xl font-semibold">
                  Extracted details
                </h3>

                <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-4">
                  {[
                    ["Order ID", claim.order_id],
                    ["Purchase date", claim.purchase_date],
                    ["Product", claim.product_name],
                    ["Category", claim.category],
                    ["Requested resolution", claim.requested_resolution],
                    ["Extraction confidence", formatConfidence(claim.confidence)],
                  ].map(([label, value]) => (
                    <div key={label} className="min-w-0">
                      <dt className="section-label">{label}</dt>
                      <dd className="mt-1 break-words text-sm leading-5">
                        {value || "—"}
                      </dd>
                    </div>
                  ))}
                  <div className="col-span-2 border-t border-ink/10 pt-3">
                    <dt className="section-label">Reported defect</dt>
                    <dd className="mt-1 break-words text-sm leading-6">
                      {claim.defect_description || "Not provided"}
                    </dd>
                  </div>
                </dl>
              </div>

              {/* DECISION AND POLICY OUTCOME */}
              <div className="card h-full min-w-0 p-5">
                <h3 className="font-display text-xl font-semibold">
                  Decision & review
                </h3>

                <div className="mt-4">
                  <p className="section-label">Current status</p>
                  <div className="mt-2">
                    <StatusBadge status={claim.status} />
                  </div>
                </div>

                <div className="mt-4">
                  <p className="section-label">Decision reason</p>
                  <p className="mt-1 break-words text-sm leading-6 text-ink/75">
                    {claim.decision_reason || "Your claim is still being evaluated."}
                  </p>
                </div>

                {claim.agent_note && (
                  <div className="mt-4 rounded-xl bg-[#f5eee4] p-3">
                    <p className="section-label">Agent note</p>
                    <p className="mt-1 break-words text-sm leading-6">
                      {claim.agent_note}
                    </p>
                  </div>
                )}

                {policy && (
                  <div className="mt-4 rounded-xl bg-[#f5eee4] p-3">
                    <p className="section-label">Policy outcome</p>
                    <p className="mt-1 text-sm font-medium leading-6">
                      {policy.failed_rules?.length > 0
                        ? "One or more policy rules failed."
                        : policy.missing_fields?.length > 0
                          ? "Required claim information is missing."
                          : policy.missing_evidence?.length > 0
                            ? "Required evidence is missing."
                            : policy.escalate_reasons?.length > 0
                              ? "Further review is required."
                              : claim.status === "approved"
                                ? "All policy checks passed. Claim approved."
                                : claim.status === "rejected"
                                  ? "The claim did not satisfy the policy requirements."
                                  : claim.status === "escalated"
                                    ? "The claim requires further review."
                                    : "Policy evaluation is pending."}
                    </p>
                    {Array.isArray(policy.checks) && (
                      <p className="mt-2 text-xs text-ink/55">
                        {policy.checks.filter((item) => item.passed === true).length} of {policy.checks.length} policy checks passed
                      </p>
                    )}
                  </div>
                )}

                {vision && (
                  <div className="mt-4 border-t border-ink/10 pt-3">
                    <p className="section-label">Image assessment</p>
                    <p className="mt-1 text-sm leading-6 text-ink/70">
                      {vision.quality_notes || "Image assessment is available for this claim."}
                    </p>
                  </div>
                )}
              </div>

              {/* CUSTOMER EVIDENCE */}
              <div className="card h-full min-w-0 p-5">
                <h3 className="font-display text-xl font-semibold">
                  Evidence
                </h3>
                <p className="mt-1 text-sm text-ink/55">
                  Images submitted to support this claim.
                </p>

                {claim.images?.length > 0 ? (
                  <div className="mt-4 space-y-4">
                    {claim.images.map((img) => (
                      <div key={img.id} className="rounded-xl border border-ink/10 bg-[#fdfaf5] p-3">
                        <AuthenticatedImage
                          src={api.imageUrl(claim.id, img.id)}
                          alt={img.filename}
                        />
                        <p className="mt-2 break-all text-xs text-ink/55">
                          {img.filename}
                        </p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="mt-4 rounded-xl bg-[#f5eee4] p-4 text-sm leading-6 text-ink/60">
                    No evidence has been uploaded yet. You can attach a JPEG, PNG or WebP image using the conversation above.
                  </div>
                )}
              </div>
            </div>
          </section>
        </div>
      )}
    </Layout>
  );
}

/* ================================================
   AGENT DASHBOARD
================================================ */

export function AgentHome() {
  const [claims, setClaims] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.agentClaims()
      .then(setClaims)
      .catch((e) => setError(e.message));
  }, []);

  const stats = claims
    ? {
        total: claims.length,
        escalated: claims.filter((c) => c.status === "escalated").length,
        infoRequested: claims.filter((c) => c.status === "info_requested").length,
        withEvidence: claims.some((c) => Array.isArray(c.images))
          ? claims.filter((c) => c.images?.length > 0).length
          : null,
      }
    : null;

  const summaryCards = [
    { label: "Claims in queue", value: stats?.total ?? "—", description: "Claims returned for agent attention", color: "text-ink", dot: "bg-stone-500" },
    { label: "Escalated", value: stats?.escalated ?? "—", description: "Requiring manual review", color: "text-violet-800", dot: "bg-violet-500" },
    { label: "Info requested", value: stats?.infoRequested ?? "—", description: "Awaiting customer information", color: "text-amber-800", dot: "bg-amber-500" },
    { label: "With evidence", value: stats?.withEvidence ?? "—", description: "Claims with uploaded images, when available", color: "text-emerald-800", dot: "bg-emerald-500" },
  ];

  return (
    <Layout>
      <div className="space-y-7">
        <section>
          <p className="section-label text-berry">SUPPORT WORKSPACE</p>
          <h1 className="mt-2 font-display text-4xl font-semibold tracking-tight sm:text-5xl">
            Claims overview
          </h1>
          <p className="mt-2 text-sm text-ink/60 sm:text-base">
            Monitor escalations and review customer claim requests.
          </p>
        </section>

        <ErrorBanner error={error} />

        <section>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-display text-xl font-semibold">Overview</h2>
            <span className="section-label">QUEUE SUMMARY</span>
          </div>

          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {summaryCards.map((item) => (
              <div key={item.label} className="card p-4 sm:p-5">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-sm text-ink/60">{item.label}</p>
                  <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${item.dot}`} />
                </div>
                <p className={`mt-3 font-display text-3xl font-semibold sm:text-4xl ${item.color}`}>
                  {item.value}
                </p>
                <p className="mt-1 text-xs text-ink/50">{item.description}</p>
              </div>
            ))}
          </div>
          <p className="mt-2 text-xs text-ink/45">
            Counts reflect the claims currently returned by the agent queue.
          </p>
        </section>

        <section>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-2xl font-semibold">Claims requiring attention</h2>
              <p className="mt-1 text-sm text-ink/55">
                Open a claim to review its conversation, evidence and AI assessment.
              </p>
            </div>
            {claims && (
              <span className="font-mono text-xs text-ink/50">{claims.length} RECORDS</span>
            )}
          </div>

          {!claims && (
            <div className="card p-8 text-center text-sm text-ink/55">Loading claims...</div>
          )}

          {claims?.length === 0 && (
            <EmptyState
              title="Queue is clear"
              body="There are no escalated or information-requested claims requiring attention."
            />
          )}

          {claims?.length > 0 && (
            <div className="space-y-3">
              {claims.map((c) => (
                <Link
                  key={c.id}
                  to={`/agent/claims/${c.id}`}
                  className="card card-hover group flex flex-col justify-between gap-4 p-4 sm:flex-row sm:items-center sm:px-6 sm:py-5"
                >
                  <div className="flex min-w-0 items-center gap-4">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#f1e7da] font-display text-lg text-berry">
                      {c.product_name?.charAt(0) || "C"}
                    </div>
                    <div className="min-w-0">
                      <h3 className="truncate font-display text-lg font-semibold transition-colors group-hover:text-berry sm:text-xl">
                        {c.product_name || `Claim #${c.id}`}
                      </h3>
                      <p className="mt-1 font-mono text-xs text-ink/55">
                        {c.order_id || "Order unavailable"} <span className="mx-2">·</span> Claim #{c.id}
                      </p>
                      <p className="mt-1 text-xs text-ink/55">
                        Decision: {c.decision || "Pending review"}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center justify-between gap-4 sm:justify-end">
                    <StatusBadge status={c.status} />
                    <span className="text-lg text-ink/35 transition-transform group-hover:translate-x-1 group-hover:text-berry">→</span>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </section>
      </div>
    </Layout>
  );
}

/* ================================================
   AGENT CLAIM REVIEW
================================================ */

export function AgentClaimPage() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [claim, setClaim] = useState(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;

    async function refresh() {
      try {
        const updated = await api.agentClaim(id);

        if (active) {
          setClaim(updated);
        }
      } catch (e) {
        if (active) {
          setError(e.message);
        }
      }
    }

    refresh();

    const socket = new WebSocket(wsUrl(id));

    socket.onmessage = () => {
      refresh();
    };

    return () => {
      active = false;
      socket.close();
    };
  }, [id]);

  async function resolve(action) {
    setBusy(true);
    setError("");

    try {
      const updated = await api.resolve(id, { action, note });
      setClaim(updated);

      if (action !== "request_info") {
        navigate("/agent");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const policy = parseJson(claim?.policy_json);
  const vision = parseJson(claim?.vision_json);

  return (
    <Layout>
      <div className="space-y-6">
        <ErrorBanner error={error} />

        {!claim && <div className="card p-8 text-center text-sm text-ink/55">Loading claim...</div>}

        {claim && (
          <>
            {/* FULL-WIDTH CLAIM HEADER */}

            <section className="card flex flex-wrap items-center justify-between gap-4 p-5 sm:p-6">
              <div className="min-w-0">
                <p className="section-label text-berry">CLAIM REVIEW</p>
                <h1 className="mt-1 break-words font-display text-3xl font-semibold sm:text-4xl">
                  {claim.product_name || `Claim #${claim.id}`}
                </h1>
                <p className="mt-2 font-mono text-xs text-ink/55">
                  {claim.order_id || "Order unavailable"}
                  <span className="mx-2">·</span>
                  Claim #{claim.id}
                  <span className="mx-2">·</span>
                  Customer #{claim.customer_id}
                </p>
              </div>
              <StatusBadge status={claim.status} />
            </section>

            {/* CLAIM DETAILS + VISION ANALYSIS */}

            <section className="grid items-stretch gap-5 lg:grid-cols-2">
              <div className="card h-full min-w-0 p-5 sm:p-6">
                <div className="mb-4">
                  <h2 className="font-display text-xl font-semibold">Claim details</h2>
                  <p className="mt-1 text-sm text-ink/55">
                    Information extracted from the customer's claim.
                  </p>
                </div>

                <div className="grid grid-cols-1 gap-x-6 gap-y-4 sm:grid-cols-2">
                  {[
                    ["Order ID", claim.order_id],
                    ["Product", claim.product_name],
                    ["Purchase date", claim.purchase_date],
                    ["Category", claim.category],
                    ["Requested resolution", claim.requested_resolution],
                    ["Extraction confidence", formatConfidence(claim.confidence)],
                  ].map(([label, value]) => (
                    <div key={label} className="min-w-0">
                      <p className="section-label">{label}</p>
                      <p className="mt-1 break-words text-sm leading-5">{value || "—"}</p>
                    </div>
                  ))}

                  <div className="sm:col-span-2">
                    <p className="section-label">Reported defect</p>
                    <p className="mt-1 break-words text-sm leading-6">
                      {claim.defect_description || "Not provided"}
                    </p>
                  </div>

                  <div className="sm:col-span-2 rounded-xl bg-[#f5eee4] p-3">
                    <p className="section-label">Decision reason</p>
                    <p className="mt-1 text-sm leading-6">
                      {claim.decision_reason || "Pending evaluation"}
                    </p>
                  </div>
                </div>
              </div>

              <div className="card h-full min-w-0 p-5 sm:p-6">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="font-display text-xl font-semibold">AI vision assessment</h2>
                    <p className="mt-1 text-sm text-ink/55">
                      Visual evidence interpretation and image quality.
                    </p>
                  </div>
                  {vision?.confidence !== undefined && (
                    <span className="rounded-full bg-[#f1e7da] px-3 py-1 text-xs font-medium text-berry">
                      {formatConfidence(vision.confidence)} confidence
                    </span>
                  )}
                </div>
                <VisionFindings vision={vision} />
              </div>
            </section>

            {/* CONVERSATION + POLICY EVALUATION */}

            <section className="grid items-stretch gap-5 lg:grid-cols-2">
              <div className="card h-full min-w-0 p-5 sm:p-6">
                <div className="mb-4">
                  <h2 className="font-display text-xl font-semibold">Customer conversation</h2>
                  <p className="mt-1 text-sm text-ink/55">
                    Complete conversation history for this claim.
                  </p>
                </div>

                <div className="max-h-[620px] space-y-4 overflow-y-auto pr-1">
                  {claim.messages?.length ? (
                    claim.messages.map((m) => (
                      <div
                        key={m.id}
                        className={`max-w-[95%] rounded-xl p-3 sm:max-w-[90%] ${
                          m.role === "customer"
                            ? "ml-auto bg-ink text-paper"
                            : "bg-[#efe4d4]"
                        }`}
                      >
                        <p className="font-mono text-[10px] uppercase tracking-wide opacity-60">
                          {m.role}
                        </p>
                        <p className="mt-1 whitespace-pre-wrap break-words text-sm leading-6">
                          {m.content}
                        </p>
                      </div>
                    ))
                  ) : (
                    <p className="text-sm text-ink/55">No conversation messages available.</p>
                  )}
                </div>
              </div>

              <div className="card h-full min-w-0 p-5 sm:p-6">
                <div>
                  <h2 className="font-display text-xl font-semibold">Policy evaluation</h2>
                  <p className="mt-1 text-sm text-ink/55">
                    Rule-by-rule eligibility checks performed by the deterministic policy engine.
                  </p>
                </div>
                <PolicyEvaluation policy={policy} />
              </div>
            </section>

            {/* EVIDENCE + RESOLUTION */}

            <section className="grid items-stretch gap-5 lg:grid-cols-2">
              <div className="card h-full min-w-0 p-5 sm:p-6">
                <h2 className="font-display text-xl font-semibold">Customer evidence</h2>
                <p className="mt-1 text-sm text-ink/55">
                  Images uploaded by the customer for this claim.
                </p>

                {claim.images?.length > 0 ? (
                  <div className="mt-4 grid gap-4 sm:grid-cols-2">
                    {claim.images.map((img) => (
                      <div
                        key={img.id}
                        className="min-w-0 rounded-xl border border-ink/10 bg-[#fdfaf5] p-3"
                      >
                        <AuthenticatedImage
                          src={`/api/agent/claims/${claim.id}/images/${img.id}`}
                          alt={img.filename}
                        />
                        <p className="mt-3 break-all text-xs text-ink/55">{img.filename}</p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="mt-4 rounded-xl bg-[#f5eee4] p-5 text-sm text-ink/55">
                    No customer evidence has been uploaded for this claim.
                  </div>
                )}
              </div>

              <div className="card h-full min-w-0 p-5 sm:p-6">
                <h2 className="font-display text-xl font-semibold">Resolve claim</h2>
                <p className="mt-1 text-sm text-ink/60">
                  Record your assessment and choose the appropriate action.
                </p>

                {claim.agent_note && (
                  <div className="mt-4 rounded-xl bg-[#f5eee4] p-3">
                    <p className="text-xs font-semibold text-ink/65">Previous agent note</p>
                    <p className="mt-1 text-sm leading-6">{claim.agent_note}</p>
                  </div>
                )}

                <textarea
                  required
                  minLength={8}
                  className="input-field mt-4 resize-y"
                  rows={5}
                  placeholder="Explain your decision or what additional information is required (minimum 8 characters)."
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                />

                <div className="mt-4 flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={busy || note.trim().length < 8}
                    onClick={() => resolve("approve")}
                    className="rounded-xl bg-moss px-4 py-3 text-sm font-medium text-white transition hover:bg-[#2e4735]"
                  >
                    {busy ? "Processing..." : "Approve (simulated)"}
                  </button>

                  <button
                    type="button"
                    disabled={busy || note.trim().length < 8}
                    onClick={() => resolve("reject")}
                    className="btn-primary"
                  >
                    Reject
                  </button>

                  <button
                    type="button"
                    disabled={busy || note.trim().length < 8}
                    onClick={() => resolve("request_info")}
                    className="btn-secondary"
                  >
                    Request info
                  </button>
                </div>

                <p className="mt-4 text-xs leading-5 text-ink/50">
                  Refunds and financial transactions are simulated. Agent actions are recorded in the claim history.
                </p>
              </div>
            </section>
          </>
        )}
      </div>
    </Layout>
  );
}
