import "@fontsource-variable/dm-sans/wght.css";
import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Catalog } from "./Catalog";
import { Explorer } from "./Explorer";
import { Help } from "./Help";
import { Comparison } from "./runs/Comparison";
import { RunDetail } from "./runs/RunDetail";
import WorkspaceActions from "./WorkspaceActions";
import { ErrorBox, Icon, Overview, useData } from "./shared";
import "./style.css";

const sections = [
  { id: "runs", label: "Run explorer", icon: "telescope" },
  { id: "experiments", label: "Experiments", icon: "layers" },
  { id: "datasets", label: "Datasets", icon: "data" },
  { id: "compare", label: "Compare runs", icon: "compare" },
  { id: "help", label: "Help center", icon: "book" },
  { id: "qa", label: "Workspace Q&A", icon: "chat" },
] as const;
function Brand() {
  return (
    <span className="brand-badge" aria-hidden="true">
      <i />
      <i />
      <i />
    </span>
  );
}
function Dashboard() {
  const [hash, setHash] = useState(location.hash),
    [revision, setRevision] = useState(0),
    [mobile, setMobile] = useState(false);
  const main = useRef<HTMLElement>(null),
    navToggle = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const change = () => {
      setHash(location.hash);
      setMobile(false);
      window.scrollTo(0, 0);
      main.current?.focus({ preventScroll: true });
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    if (!mobile) return;
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMobile(false);
        navToggle.current?.focus();
      }
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [mobile]);
  const [path, qs = ""] = hash.replace(/^#\/?/, "").split("?"),
    [section = "runs", encodedId] = path.split("/").filter(Boolean);
  const params = new URLSearchParams(qs);
  let id = encodedId;
  try {
    if (id) id = decodeURIComponent(id);
  } catch {
    /* Preserve invalid IDs for a readable API error. */
  }
  const overview = useData<Overview>("/overview", revision),
    current = sections.find((item) => item.id === section);
  const title =
    section === "runs" && id
      ? "Run detail"
      : current?.label || "Page unavailable";
  useEffect(() => {
    document.title = title + " · ML Workspace";
  }, [title]);
  const refresh = () => setRevision((n) => n + 1);
  const nav = (item: (typeof sections)[number]) => (
    <a
      key={item.id}
      aria-current={section === item.id ? "page" : undefined}
      className={"nav-link " + (section === item.id ? "active" : "")}
      href={"#/" + item.id}
      onClick={() => setMobile(false)}
    >
      <Icon name={item.icon} size={18} />
      <span>{item.label}</span>
    </a>
  );
  return (
    <div className="app-frame">
      <a
        className="skip-link"
        href="#main-content"
        onClick={(e) => {
          e.preventDefault();
          main.current?.focus();
        }}
      >
        Skip to content
      </a>
      {mobile && (
        <button
          className="scrim"
          aria-label="Close menu"
          onClick={() => setMobile(false)}
        />
      )}
      <aside
        className={"sidebar " + (mobile ? "mobile-open" : "")}
        id="dashboard-nav"
      >
        <a className="brand" href="#/runs">
          <Brand />
          <div>
            ML Workspace<small>Experiment console</small>
          </div>
        </a>
        <nav aria-label="Main navigation">
          <div className="nav-group">Workspace</div>
          {sections.slice(0, 4).map(nav)}
          <div className="nav-group secondary-group">Resources</div>
          {sections.slice(4).map(nav)}
        </nav>
        <div className="sidebar-foot">
          <span className="local-icon">
            <Icon name="monitor" size={18} />
          </span>
          <div>
            <b>Local workspace</b>
            <small>
              <i className={overview.data ? "online" : ""} />
              {overview.data
                ? "API connected"
                : overview.error
                  ? "API unavailable"
                  : "Connecting…"}
            </small>
          </div>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <div className="crumbs">
            <button
              ref={navToggle}
              className="mobile-menu icon-button"
              aria-label="Toggle navigation"
              aria-controls="dashboard-nav"
              aria-expanded={mobile}
              onClick={() => setMobile(!mobile)}
            >
              <Icon name="menu" />
            </button>
            <span className="crumb-root">
              <Icon name="grid" size={15} /> Workspace
            </span>
            <Icon name="next" size={13} />
            <strong>{title}</strong>
          </div>
          <div className="header-actions">
            <button
              className="icon-button refresh-button"
              aria-label="Refresh workspace"
              title="Refresh workspace"
              onClick={refresh}
            >
              <Icon name="refresh" size={16} />
            </button>
            <WorkspaceActions onRefresh={refresh} />
          </div>
        </header>
        <main id="main-content" ref={main} tabIndex={-1}>
          {overview.error && (
            <ErrorBox message={"Workspace overview: " + overview.error} />
          )}
          {section === "runs" ? (
            id ? (
              <RunDetail
                key={id + "-" + revision}
                id={id}
                tab={params.get("tab")}
                onCreated={(child) => {
                  if (location.hash === hash)
                    location.hash = "/runs/" + encodeURIComponent(child);
                  refresh();
                }}
                onCompare={(run) => {
                  location.hash = "/compare?left=" + encodeURIComponent(run);
                }}
              />
            ) : (
              <Explorer
                revision={revision}
                overview={overview.data}
                params={params}
              />
            )
          ) : section === "compare" ? (
            <Comparison
              key={revision}
              left={params.get("left") || ""}
              right={params.get("right") || ""}
            />
          ) : section === "datasets" || section === "experiments" ? (
            <Catalog
              key={section}
              kind={section}
              version={params.get("version")}
              revision={revision}
            />
          ) : section === "help" || section === "qa" ? (
            <Help
              key={section + qs}
              qa={section === "qa"}
              params={params}
              overview={overview.data}
              revision={revision}
            />
          ) : (
            <section className="panel empty-state">
              <h1>Page unavailable</h1>
              <a href="#/runs">Back to run explorer</a>
            </section>
          )}
        </main>
      </div>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<Dashboard />);
