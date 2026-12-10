import { wrapFocus } from "./focus";
import { useEffect, useRef, useState } from "react";
import {
  type Dataset,
  type Page,
  type Run,
  Icon,
  labelModel,
  useData,
} from "./shared";

type Destination = {
  title: string;
  detail: string;
  runId?: string;
  href: string;
  icon: Parameters<typeof Icon>[0]["name"];
};
const pages: Destination[] = [
  {
    title: "Run explorer",
    detail: "Browse and filter training runs",
    href: "#/runs",
    icon: "telescope",
  },
  {
    title: "Compare runs",
    detail: "Choose a baseline and a candidate",
    href: "#/compare",
    icon: "compare",
  },
  {
    title: "Dataset library",
    detail: "Find a saved snapshot",
    href: "#/datasets",
    icon: "data",
  },
  {
    title: "Experiments",
    detail: "Browse experiment groups",
    href: "#/experiments",
    icon: "layers",
  },
  {
    title: "Help center",
    detail: "Guides and definitions",
    href: "#/help",
    icon: "book",
  },
  {
    title: "Workspace Intelligence",
    detail: "Workspace Q&A and evidence search",
    href: "#/qa",
    icon: "chat",
  },
];

export function CommandPalette({ close }: { close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [text, setText] = useState(""),
    [query, setQuery] = useState(""),
    [active, setActive] = useState(0);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const el = dialog.current!;
    const previous = document.activeElement;
    el.showModal();
    input.current?.focus();
    return () => {
      el.close();
      if (previous instanceof HTMLElement)
        previous.focus({ preventScroll: true });
    };
  }, []);
  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), 120);
    return () => clearTimeout(timer);
  }, [text]);
  const params = "?" + new URLSearchParams({ q: query, limit: "4" });
  const runs = useData<Page<Run>>("/runs" + params, revision);
  const datasets = useData<Page<Dataset>>(
    "/dataset-versions" + params,
    revision,
  );
  const experiments = useData<
    Page<{ id: string; name: string; run_count: number }>
  >("/experiments" + params, revision);
  const pending = text.trim() !== query;
  const options = pages.filter((item) =>
    (item.title + " " + item.detail)
      .toLowerCase()
      .includes(text.trim().toLowerCase()),
  );
  if (!pending) {
    for (const r of runs.data?.items ?? [])
      options.push({
        title: labelModel(r),
        runId: r.id,
        detail:
          r.experiment_name + " · " + (r.display_label ?? r.id.slice(0, 8)),
        href: "#/runs/" + encodeURIComponent(r.id),
        icon: "flask",
      });
    for (const d of datasets.data?.items ?? [])
      options.push({
        title: d.dataset_name,
        detail: d.source_name + " · Snapshot " + d.id.slice(0, 8),
        href: "#/datasets?version=" + encodeURIComponent(d.id),
        icon: "data",
      });
    for (const e of experiments.data?.items ?? [])
      options.push({
        title: e.name,
        detail: "Experiment · " + e.run_count + " runs",
        href: "#/runs?experiment_id=" + encodeURIComponent(e.id),
        icon: "layers",
      });
  }
  const index = Math.min(active, options.length - 1);
  const error = runs.error || datasets.error || experiments.error;
  const loading =
    pending || [runs, datasets, experiments].some((s) => !s.data && !s.error);
  useEffect(() => {
    document
      .getElementById("jump-option-" + index)
      ?.scrollIntoView({ block: "nearest" });
  }, [index]);
  function go(item?: Destination) {
    if (item) {
      close();
      location.hash = item.href;
    }
  }
  return (
    <dialog
      ref={dialog}
      className="jump-dialog"
      aria-label="Search workspace"
      onCancel={close}
      onKeyDown={wrapFocus}
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          const box = e.currentTarget.getBoundingClientRect();
          if (
            e.clientX < box.left ||
            e.clientX > box.right ||
            e.clientY < box.top ||
            e.clientY > box.bottom
          )
            close();
        }
      }}
    >
      <div className="jump-input">
        <Icon name="search" />
        <input
          ref={input}
          role="combobox"
          aria-label="Search workspace"
          aria-expanded="true"
          aria-controls="jump-list"
          aria-autocomplete="list"
          aria-activedescendant={
            index >= 0 ? "jump-option-" + index : undefined
          }
          placeholder="Search runs, datasets or pages…"
          value={text}
          maxLength={200}
          onChange={(e) => {
            setText(e.target.value);
            setActive(0);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              go(options[index]);
            }
            if (
              options.length &&
              (e.key === "ArrowDown" || e.key === "ArrowUp")
            ) {
              e.preventDefault();
              setActive(
                (index + (e.key === "ArrowDown" ? 1 : -1) + options.length) %
                  options.length,
              );
            }
          }}
        />
        <button
          className="icon-button"
          aria-label="Close search"
          onClick={close}
        >
          <Icon name="x" size={17} />
        </button>
      </div>
      <div className="jump-body" tabIndex={-1}>
        <div className="jump-label">
          {text.trim() ? "Search results" : "Pages and recent records"}
        </div>
        <div id="jump-list" role="listbox" aria-label="Destinations">
          {options.map((item, i) => (
            <div
              role="option"
              aria-label={
                item.runId
                  ? `${item.title} · ${item.detail} · ${item.runId}`
                  : undefined
              }
              aria-selected={index === i}
              id={"jump-option-" + i}
              key={item.href}
              onMouseDown={(e) => e.preventDefault()}
              onMouseMove={() => setActive(i)}
              onClick={() => go(item)}
            >
              <span className="jump-icon">
                <Icon name={item.icon} size={17} />
              </span>
              <div>
                <strong>{item.title}</strong>
                <small>{item.detail}</small>
              </div>
            </div>
          ))}
        </div>
        {loading && <p role="status">Searching local records…</p>}
        {error && (
          <p role="status">
            Some records could not be loaded.{" "}
            <button
              className="button"
              onClick={() => setRevision((n) => n + 1)}
            >
              Try again
            </button>
          </p>
        )}
        {!loading && !error && !options.length && (
          <div className="jump-empty">
            <strong>No matching results</strong>
            <p>Try a run ID, dataset name or page name.</p>
            <button
              className="button"
              onClick={() => {
                setText("");
                setActive(0);
                input.current?.focus();
              }}
            >
              Clear search
            </button>
          </div>
        )}
      </div>
      <div className="jump-foot">
        <span>
          <kbd>↑</kbd> <kbd>↓</kbd> Move
        </span>
        <span>
          <kbd>Enter</kbd> Open
        </span>
        <span>
          <kbd>Esc</kbd> Close
        </span>
      </div>
    </dialog>
  );
}
