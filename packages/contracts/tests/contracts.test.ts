import { describe, expect, it } from "vitest";

import { validateContract } from "../src";
import { readContractCases, readFixture } from "./fixtures";

describe("cross-language golden contract fixtures", () => {
  it.each(readContractCases())(
    "validates $name as $expect",
    ({ contract, expect: result, path }) => {
      expect(validateContract(contract, readFixture(path))).toBe(result === "valid");
    },
  );
});
