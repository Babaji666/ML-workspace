export function quantity(count: number, item: string) {
  return `${count} ${item}${count === 1 ? "" : "s"}`;
}

export function blankColumns(count: number) {
  return `${quantity(count, "column")} ${count === 1 ? "is" : "are"} entirely blank.`;
}

export function constantColumns(count: number) {
  return `${quantity(count, "column")} ${count === 1 ? "has" : "have"} one distinct nonblank value.`;
}

export function missingCells(cells: number, columns: number) {
  return `${quantity(cells, "blank cell")} across ${quantity(columns, "column")}`;
}

export function nonFiniteCells(count: number) {
  return `${quantity(count, "cell")} ${count === 1 ? "contains" : "contain"} NaN or infinity.`;
}
