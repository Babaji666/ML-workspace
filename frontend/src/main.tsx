import { sections } from "./navigation";
import { completedStudioPhases, useStudioJob } from "./studioJob";
import { BuildInformation, useBuildInformation } from "./BuildInformation";
import { wrapFocus } from "./focus";
import "@fontsource-variable/dm-sans/wght.css";
import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { createRoot } from "react-dom/client";
import { ModelRegistry } from "./ModelRegistry";
import { Catalog } from "./Catalog";
import { Explorer } from "./Explorer";
import { Comparison } from "./runs/Comparison";
import { runTab, shortId } from "./runs/presentation";
import { RunDetail } from "./runs/RunDetail";
import type { RunNavigationContext } from "./runs/types";
import WorkspaceActions from "./WorkspaceActions";
import { ErrorBox, Icon, Overview, useData } from "./shared";
import { PanelLeftClose, PanelLeftOpen, Moon, Sun } from "lucide-react";
import { CommandPalette } from "./CommandPalette";
import { useShellPreferences } from "./preferences";
import "./theme.css";
import "./style.css";
import "./workbench.css";
import "./intelligence.css";

const TrainingStudio = lazy(() =>
  import("./TrainingStudio").then(
    ({ TrainingStudio }) => ({
      default: TrainingStudio,
    }),
    () => ({
      default: () => (
        <ErrorBox
          message="Could not load Training Studio."
          onRetry={() => location.reload()}
        />
      ),
    }),
  ),
);
const LLMLaboratory = lazy(() =>
  import("./LLMLaboratory").then(
    ({ LLMLaboratory }) => ({ default: LLMLaboratory }),
    () => ({
      default: () => (
        <ErrorBox
          message="Could not load LLM Laboratory."
          onRetry={() => location.reload()}
        />
      ),
    }),
  ),
);

const Help = lazy(() =>
  import("./Help").then(({ Help }) => ({ default: Help })),
);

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
  const preferences = useShellPreferences();
  const [runContext, setRunContext] = useState<RunNavigationContext>();
  const [searchOpen, setSearchOpen] = useState(false);
  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => {
      if (
        (event.ctrlKey || event.metaKey) &&
        event.key.toLowerCase() === "k" &&
        !event.altKey &&
        !event.isComposing
      ) {
        if (document.querySelector("dialog[open]") && !searchOpen) return;
        event.preventDefault();
        setSearchOpen(!searchOpen);
      }
    };
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, [searchOpen]);
  const [hash, setHash] = useState(location.hash),
    [revision, setRevision] = useState(0),
    [mobile, setMobile] = useState(false);
  const main = useRef<HTMLElement>(null),
    navToggle = useRef<HTMLButtonElement>(null);
  const focusDestination = useRef(false);
  useEffect(() => {
    const change = (event: HashChangeEvent) => {
      setHash(location.hash);
      const artifactRun = (url: string) => {
        const [path, query] = new URL(url).hash.split("?");
        return /^#\/runs\/[^/]+$/.test(path) &&
          new URLSearchParams(query).get("tab") === "artifacts"
          ? path
          : null;
      };
      const route = (url: string) => {
        const [path, query] = new URL(url).hash.split("?");
        return [path, new URLSearchParams(query).get("tab")].join("?");
      };
      if (
        route(event.oldURL) === route(event.newURL) &&
        route(event.newURL).endsWith("?predictions")
      )
        return;
      const comparisonPair = (url: string) => {
        const [path, query] = new URL(url).hash.split("?");
        const keys = new URLSearchParams(query);
        return path === "#/compare"
          ? JSON.stringify([keys.get("left"), keys.get("right")])
          : null;
      };
      const oldPair = comparisonPair(event.oldURL);
      if (oldPair && oldPair === comparisonPair(event.newURL)) return;
      const oldModel = new URL(event.oldURL).hash.split("?")[0];
      if (
        oldModel.startsWith("#/models/") &&
        oldModel === new URL(event.newURL).hash.split("?")[0]
      )
        return;
      const oldRun = artifactRun(event.oldURL);
      if (oldRun && oldRun === artifactRun(event.newURL)) return;
      setMobile(false);
      setSearchOpen(false);
      focusDestination.current = true;
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useLayoutEffect(() => {
    if (!focusDestination.current) return;
    focusDestination.current = false;
    window.scrollTo(0, 0);
    main.current?.focus({ preventScroll: true });
  }, [hash]);
  useEffect(() => {
    if (!mobile) return;
    const activeNav =
      document.querySelector<HTMLElement>("#dashboard-nav a[aria-current]") ??
      document.querySelector<HTMLElement>("#dashboard-nav a");
    activeNav?.focus();
    const viewport = window.matchMedia("(min-width: 801px)");
    const wide = () => {
      if (viewport.matches) setMobile(false);
    };
    viewport.addEventListener("change", wide);
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !document.querySelector("dialog[open]")) {
        setMobile(false);
        const dismissedAt = location.hash;
        requestAnimationFrame(() => {
          if (location.hash === dismissedAt) navToggle.current?.focus();
        });
      }
    };
    window.addEventListener("keydown", close);
    return () => {
      window.removeEventListener("keydown", close);
      viewport.removeEventListener("change", wide);
    };
  }, [mobile]);
  const [path, qs = ""] = hash.replace(/^#\/?/, "").split("?"),
    [section = "runs", encodedId, encodedModel] = path
      .split("/")
      .filter(Boolean);
  const params = new URLSearchParams(qs);
  let id = encodedId;
  try {
    if (id) id = decodeURIComponent(id);
  } catch {
    /* Preserve invalid IDs for a readable API error. */
  }
  const selected =
    section === "runs" && runContext?.id === id ? runContext : undefined;
  const buildInformation = useBuildInformation(revision);
  const overview = useData<Overview>("/overview", revision),
    current = sections.find((item) => item.id === section);
  const title =
    section === "runs" && id
      ? "Run detail"
      : current?.label || "Page unavailable";
  useEffect(() => {
    document.title = title + " · ML Workspace";
  }, [title]);
  const refresh = useCallback(() => setRevision((n) => n + 1), []);
  const selectedStudioJob = section === "studio" ? params.get("job") : null;
  const [lastStudioJob, setLastStudioJob] = useState<string | null>(null);
  useEffect(() => {
    if (selectedStudioJob) setLastStudioJob(selectedStudioJob);
  }, [selectedStudioJob]);
  const studioJob = useStudioJob(selectedStudioJob ?? lastStudioJob);
  const refreshedStudioJob = useRef<string | null>(null);
  useEffect(() => {
    const job = studioJob.job;
    if (
      job &&
      completedStudioPhases.has(job.phase) &&
      refreshedStudioJob.current !== job.run_id
    ) {
      refreshedStudioJob.current = job.run_id;
      refresh();
    }
  }, [studioJob.job, refresh]);
  const nav = (item: (typeof sections)[number]) => (
    <a
      key={item.id}
      aria-label={item.label}
      title={item.label}
      aria-current={section === item.id ? "page" : undefined}
      className={"nav-link " + (section === item.id ? "active" : "")}
      href={"#/" + item.id}
      onClick={() => {
        setMobile(false);
        if (mobile && location.hash === "#/" + item.id)
          requestAnimationFrame(() => navToggle.current?.focus());
      }}
    >
      <Icon name={item.icon} size={18} />
      <span>{item.label}</span>
    </a>
  );
  return (
    <div
      className={
        "app-frame" + (preferences.collapsed ? " sidebar-collapsed" : "")
      }
    >
      <a
        className="skip-link"
        inert={mobile || undefined}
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
          tabIndex={-1}
          onClick={() => {
            setMobile(false);
            requestAnimationFrame(() => navToggle.current?.focus());
          }}
        />
      )}
      <aside
        aria-label="Workspace sidebar"
        className={"sidebar " + (mobile ? "mobile-open" : "")}
        id="dashboard-nav"
        onKeyDown={mobile ? wrapFocus : undefined}
      >
        <div className="sidebar-header">
          <a className="brand" href="#/runs" title="ML Workspace">
            <Brand />
            <div>
              ML Workspace
              <small className="brand-subtitle">
                Experiment console{" "}
                {buildInformation.data?.designation === "development" && (
                  <span className="build-designation">Development</span>
                )}
              </small>
            </div>
          </a>
          <button
            className="icon-button desktop-menu"
            aria-label={
              preferences.collapsed ? "Expand sidebar" : "Collapse sidebar"
            }
            title={
              preferences.collapsed ? "Expand sidebar" : "Collapse sidebar"
            }
            aria-controls="dashboard-nav"
            aria-expanded={!preferences.collapsed}
            onClick={preferences.toggleSidebar}
          >
            {preferences.collapsed ? (
              <PanelLeftOpen size={17} />
            ) : (
              <PanelLeftClose size={17} />
            )}
          </button>
        </div>
        {mobile && (
          <button
            className="mobile-nav-close"
            onClick={() => {
              setMobile(false);
              requestAnimationFrame(() => navToggle.current?.focus());
            }}
          >
            Close menu <Icon name="x" size={15} />
          </button>
        )}
        <nav aria-label="Main navigation">
          <div className="nav-group">Workspace</div>
          {sections.slice(0, 3).map(nav)}
          <div className="nav-group secondary-group">Model analysis</div>
          {sections.slice(3, 5).map(nav)}
          <div className="nav-group secondary-group">Experimentation</div>
          {sections.slice(5, 7).map(nav)}
          <div className="nav-group secondary-group">Resources</div>
          {sections.slice(7).map(nav)}
          {selected && (
            <details className="selected-run-nav">
              <summary>Selected run</summary>
              <strong>{selected.model}</strong>
              <small>
                {selected.experiment} · {shortId(selected.id)}
              </small>
              <div role="navigation" aria-label="Selected run analysis">
                {(selected.studioEndedWithoutResult
                  ? [
                      ["logs", "Run logs"],
                      ["configuration", "Configuration"],
                      ["lineage", "Model lineage"],
                      ["artifacts", "Artifacts"],
                    ]
                  : [
                      ["predictions", "Prediction Explorer"],
                      ["playground", "Model Playground"],
                      ["lineage", "Model lineage"],
                      ["artifacts", "Artifacts"],
                    ]
                ).map(([tab, label]) => (
                  <a
                    key={tab}
                    className="nav-link"
                    href={runTab(selected.id, tab)}
                    aria-current={
                      params.get("tab") === tab ? "location" : undefined
                    }
                  >
                    <span>{label}</span>
                    <Icon name="next" size={14} />
                  </a>
                ))}
              </div>
            </details>
          )}
        </nav>
        <div className="sidebar-foot">
          <span className="local-icon">
            <Icon name="monitor" size={18} />
          </span>
          <div>
            <b>Local workspace</b>
            <small>
              <i className={overview.data ? "online" : ""} />
              <span>
                {overview.data
                  ? "API connected"
                  : overview.error
                    ? "API unavailable"
                    : "Connecting…"}
              </span>
              {buildInformation.data?.installed_version && (
                <span>· {buildInformation.data.installed_version}</span>
              )}
            </small>
          </div>
        </div>
        <BuildInformation request={buildInformation} />
      </aside>
      <div className="main-shell" inert={mobile || undefined}>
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
            <div className="header-search">
              <button
                className="jump-launch"
                aria-label="Search workspace"
                aria-haspopup="dialog"
                aria-keyshortcuts="Control+K Meta+K"
                onClick={() => setSearchOpen(true)}
              >
                <Icon name="search" size={16} />
                <span>Search workspace</span>
              </button>
              <kbd aria-hidden="true">Ctrl+K</kbd>
            </div>
            <button
              className="icon-button"
              aria-label={
                "Switch to " +
                (preferences.theme === "light" ? "dark" : "light") +
                " theme"
              }
              title={
                "Switch to " +
                (preferences.theme === "light" ? "dark" : "light") +
                " theme"
              }
              onClick={preferences.toggleTheme}
            >
              {preferences.theme === "light" ? (
                <Moon size={16} />
              ) : (
                <Sun size={16} />
              )}
            </button>
            <button
              className="icon-button refresh-button"
              aria-label="Refresh workspace"
              title="Refresh workspace"
              onClick={refresh}
            >
              <Icon name="refresh" size={16} />
            </button>
            <WorkspaceActions
              onRefresh={refresh}
              primaryImport={
                (section === "runs" && !id) ||
                (section === "datasets" && !params.get("version"))
              }
            />
          </div>
        </header>
        <main id="main-content" ref={main} tabIndex={-1}>
          {overview.error && (
            <ErrorBox
              message={"Workspace overview: " + overview.error}
              onRetry={refresh}
            />
          )}
          {section === "runs" ? (
            id ? (
              <RunDetail
                key={id + "-" + revision}
                id={id}
                tab={params.get("tab")}
                context={params}
                onContext={setRunContext}
                artifactOffset={(() => {
                  const value = Number(params.get("artifact_offset"));
                  return Number.isSafeInteger(value) && value > 0
                    ? Math.floor(value / 50) * 50
                    : 0;
                })()}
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
                refresh={refresh}
                overviewError={overview.error}
                revision={revision}
                overview={overview.data}
                params={params}
              />
            )
          ) : section === "lab" ? (
            <Suspense fallback={<p role="status">Opening LLM Laboratory…</p>}>
              <LLMLaboratory />
            </Suspense>
          ) : section === "studio" ? (
            <Suspense fallback={<p role="status">Opening Training Studio…</p>}>
              <TrainingStudio params={params} request={studioJob} />
            </Suspense>
          ) : section === "models" ? (
            <ModelRegistry
              id={id}
              name={encodedModel}
              params={params}
              revision={revision}
            />
          ) : section === "compare" ? (
            <Comparison
              key={revision}
              context={params}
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
            <Suspense
              fallback={<p role="status">Opening workspace resources…</p>}
            >
              <Help
                key={section + qs}
                qa={section === "qa"}
                params={params}
                overview={overview.data}
                revision={revision}
              />
            </Suspense>
          ) : (
            <section className="panel empty-state">
              <h1>Page unavailable</h1>
              <a href="#/runs">Back to run explorer</a>
            </section>
          )}
        </main>
      </div>
      {searchOpen && <CommandPalette close={() => setSearchOpen(false)} />}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<Dashboard />);
