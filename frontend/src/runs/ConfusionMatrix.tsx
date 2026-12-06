import { memo, useRef, type KeyboardEvent } from "react";

export const ConfusionMatrix = memo(function ConfusionMatrix({
  labels,
  matrix,
  selection,
  select,
}: {
  labels: number[];
  matrix: number[][];
  selection: [number, number] | null;
  select: (selection: [number, number]) => void;
}) {
  const active = useRef<HTMLButtonElement | null>(null);
  function move(event: KeyboardEvent<HTMLTableElement>) {
    const current = event.target;
    if (
      !(current instanceof HTMLButtonElement) ||
      current.dataset.row === undefined
    )
      return;
    let row = Number(current.dataset.row),
      column = Number(current.dataset.column);
    const last = labels.length - 1;
    switch (event.key) {
      case "ArrowUp":
        row = Math.max(0, row - 1);
        break;
      case "ArrowDown":
        row = Math.min(last, row + 1);
        break;
      case "ArrowLeft":
        column = Math.max(0, column - 1);
        break;
      case "ArrowRight":
        column = Math.min(last, column + 1);
        break;
      case "Home":
        column = 0;
        if (event.ctrlKey) row = 0;
        break;
      case "End":
        column = last;
        if (event.ctrlKey) row = last;
        break;
      default:
        return;
    }
    event.preventDefault();
    event.currentTarget.tBodies[0].rows[row].cells[column + 1]
      .querySelector("button")
      ?.focus();
  }
  return (
    <>
      <p className="rv-sub">
        ✓ Correct · × Incorrect. Use arrow keys to move and Enter to filter.
      </p>
      <div
        className="prediction-scroll"
        role="region"
        aria-label="Confusion matrix"
      >
        <table className="rv-table prediction-matrix" onKeyDown={move}>
          <caption>
            Actual classes in rows, predicted classes in columns
          </caption>
          <colgroup />
          <colgroup span={labels.length} />
          <thead>
            <tr>
              <th scope="col" rowSpan={2}>
                Actual class
              </th>
              <th scope="colgroup" colSpan={labels.length}>
                Predicted class
              </th>
            </tr>
            <tr>
              {labels.map((label) => (
                <th scope="col" key={label}>
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {labels.map((actual, i) => (
              <tr key={actual}>
                <th scope="row">{actual}</th>
                {labels.map((predicted, j) => {
                  const count = matrix[i][j],
                    correct = actual === predicted;
                  return (
                    <td key={predicted}>
                      <button
                        type="button"
                        className="rv-button prediction-cell"
                        tabIndex={i === 0 && j === 0 ? 0 : -1}
                        data-row={i}
                        data-column={j}
                        data-correct={correct}
                        data-empty={count === 0}
                        aria-label={`Actual ${actual}, predicted ${predicted}: ${count}, ${correct ? "correct" : "incorrect"}`}
                        aria-pressed={
                          selection?.[0] === actual &&
                          selection[1] === predicted
                        }
                        onFocus={(event) => {
                          if (active.current) active.current.tabIndex = -1;
                          else
                            event.currentTarget
                              .closest("table")
                              ?.querySelector("tbody button")
                              ?.setAttribute("tabindex", "-1");
                          active.current = event.currentTarget;
                          active.current.tabIndex = 0;
                        }}
                        onClick={() => select([actual, predicted])}
                      >
                        {count > 0 && (
                          <span aria-hidden="true">{correct ? "✓" : "×"}</span>
                        )}
                        {count}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
});
