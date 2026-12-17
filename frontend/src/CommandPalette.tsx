import { sections } from "./navigation";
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
const normalize = (text: string) => text.trim().replace(/\s+/g, " ");
const pages: Destination[] = sections.map((item) => ({
  title: item.label,
  detail: "alias" in item ? item.alias : "Page",
  href: "#/" + item.id,
  icon: item.icon,
}));

export function CommandPalette({ close }: { close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [text, setText] = useState(""),
    [query, setQuery] = useState(""),
    [active, setActive] = useState<string>();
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
    const timer = setTimeout(() => setQuery(normalize(text)), 120);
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
  const term = normalize(text);
  const pending = term !== query;
  const key = term.toLowerCase();
  const exact = (item: Destination) =>
    [item.title, item.detail === "Page" ? "" : item.detail].some(
      (name) => name.toLowerCase() === key,
    );
  const options = pages
    .filter((item) =>
      (item.title + " " + item.detail).toLowerCase().includes(key),
    )
    .sort((a, b) => Number(exact(b)) - Number(exact(a)));
  const pageCount = options.length;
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
  const index = options.length
    ? Math.max(
        0,
        options.findIndex((item) => item.href === active),
      )
    : -1;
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
            setActive(undefined);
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
              const step = e.key === "ArrowDown" ? 1 : -1;
              setActive(
                options[(index + step + options.length) % options.length].href,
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
        <div id="jump-list" role="listbox" aria-label="Destinations">
          {(
            [
              ["Pages", 0, pageCount],
              ["Workspace records", pageCount, options.length],
            ] as const
          ).map(([label, start, end]) =>
            start === end ? null : (
              <div role="group" aria-label={label} key={label}>
                <div className="jump-label" aria-hidden="true">
                  {label}
                </div>
                {options
                  .slice(Number(start), Number(end))
                  .map((item, offset) => {
                    const i = start + offset;
                    return (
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
                        onMouseMove={() => setActive(item.href)}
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
                    );
                  })}
              </div>
            ),
          )}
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
                setActive(undefined);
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
