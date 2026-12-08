import { useId, useState } from "react";
import { label } from "./presentation";

const RESULT_LIMIT = 8;

export function FeatureJump({
  features,
  jump,
}: {
  features: readonly { name: string }[];
  jump: (index: number) => void;
}) {
  const id = useId();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const term = query.trim().toLocaleLowerCase();
  const choices = features.map(({ name }, index) => ({
    name,
    display: label(name),
    index,
  }));
  const matches = term
    ? choices.filter(
        ({ name, display }) =>
          name.toLocaleLowerCase().includes(term) ||
          display.toLocaleLowerCase().includes(term),
      )
    : choices;
  const exact = matches.find(({ name }) => name.toLocaleLowerCase() === term);
  const top = exact
    ? [exact, ...matches.filter((item) => item !== exact)]
    : matches;
  const visible = top.slice(0, RESULT_LIMIT);
  const current = open ? visible[active] : undefined;

  function choose(index: number) {
    setOpen(false);
    setQuery("");
    jump(index);
  }

  return (
    <div className="feature-jump" onBlur={() => setOpen(false)}>
      <label htmlFor={id}>Find and jump to a feature</label>
      <input
        id={id}
        type="search"
        role="combobox"
        autoComplete="off"
        value={query}
        placeholder="Search by feature name…"
        aria-autocomplete="list"
        aria-expanded={open}
        aria-controls={open ? id + "-results" : undefined}
        aria-activedescendant={
          current ? id + "-option-" + current.index : undefined
        }
        onFocus={() => setOpen(true)}
        onChange={(event) => {
          setQuery(event.target.value);
          setActive(0);
          setOpen(true);
        }}
        onKeyDown={(event) => {
          if (event.key === "Escape" && open) {
            event.preventDefault();
            setOpen(false);
          } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            const step = event.key === "ArrowDown" ? 1 : -1;
            setActive(
              open && visible.length
                ? (active + step + visible.length) % visible.length
                : 0,
            );
            setOpen(true);
          } else if (event.key === "Enter") {
            event.preventDefault();
            if (current) choose(current.index);
            else setOpen(true);
          }
        }}
      />
      {open && (
        <>
          <p role="status" className="rv-sub">
            {!matches.length
              ? "No matching features."
              : matches.length +
                (matches.length === 1 ? " feature" : " features") +
                (matches.length > RESULT_LIMIT
                  ? " · showing first " + RESULT_LIMIT
                  : "")}
          </p>
          <ul
            id={id + "-results"}
            role="listbox"
            aria-label="Matching features"
          >
            {visible.map(({ index, name, display }, position) => (
              <li
                id={id + "-option-" + index}
                key={index}
                role="option"
                aria-selected={active === position}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => choose(index)}
              >
                <span>{display}</span>{" "}
                <small>
                  {name} · {index + 1}
                </small>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
