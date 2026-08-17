import { readFileSync } from "node:fs";

const fixtureRoot = new URL("../../../fixtures/contracts/v1/", import.meta.url);

export interface ContractCase {
  readonly name: string;
  readonly contract: string;
  readonly expect: "valid" | "invalid";
  readonly path: string;
}

export interface TransitionFixture {
  readonly valid: readonly (readonly [string, string])[];
  readonly invalid: readonly (readonly [string, string])[];
}

export function readFixture(relativePath: string): unknown {
  return JSON.parse(readFileSync(new URL(relativePath, fixtureRoot), "utf8")) as unknown;
}

export function readContractCases(): readonly ContractCase[] {
  const manifest = readFixture("manifest.json") as {
    readonly contract_version: string;
    readonly cases: readonly ContractCase[];
  };
  return manifest.cases;
}

export function readTransitionFixture(): TransitionFixture {
  return readFixture("run-state-transitions.json") as TransitionFixture;
}
