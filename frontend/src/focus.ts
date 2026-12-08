import type { KeyboardEvent } from "react";

export function wrapFocus(event: KeyboardEvent<HTMLElement>) {
  if (event.key !== "Tab" || event.defaultPrevented) return;
  const controls = Array.from(
    event.currentTarget.querySelectorAll<HTMLElement>(
      "button:enabled, input:enabled, a[href], summary",
    ),
  ).filter((control) => {
    const closedDisclosure = control.closest("details:not([open])");
    return (
      control.getClientRects().length > 0 &&
      (!closedDisclosure ||
        control === closedDisclosure.querySelector("summary"))
    );
  });
  const first = controls[0];
  const last = controls[controls.length - 1];
  const boundary = event.shiftKey ? first : last;

  // Include dialogs that place initial focus on a non-interactive heading.
  if (
    !boundary ||
    event.target === boundary ||
    event.target === event.currentTarget.querySelector("h2")
  ) {
    event.preventDefault();
    (event.shiftKey ? last : first)?.focus();
  }
}
