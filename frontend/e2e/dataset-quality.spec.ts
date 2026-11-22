import { expect, test } from "@playwright/test";
import {
  blankColumns,
  constantColumns,
  missingCells,
  nonFiniteCells,
  quantity,
} from "../src/dataset-quality";

test("dataset quality messages agree with singular and plural counts", () => {
  expect(quantity(1, "column")).toBe("1 column");
  expect(quantity(2, "column")).toBe("2 columns");
  expect(quantity(1, "cell")).toBe("1 cell");
  expect(quantity(2, "cell")).toBe("2 cells");
  expect(blankColumns(1)).toBe("1 column is entirely blank.");
  expect(blankColumns(2)).toBe("2 columns are entirely blank.");
  expect(constantColumns(1)).toBe("1 column has one distinct nonblank value.");
  expect(constantColumns(2)).toBe(
    "2 columns have one distinct nonblank value.",
  );
  expect(missingCells(1, 1)).toBe("1 blank cell across 1 column");
  expect(missingCells(2, 2)).toBe("2 blank cells across 2 columns");
  expect(nonFiniteCells(1)).toBe("1 cell contains NaN or infinity.");
  expect(nonFiniteCells(2)).toBe("2 cells contain NaN or infinity.");
});
