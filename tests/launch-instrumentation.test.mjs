import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const root = new URL("../", import.meta.url);
const read = (path) => readFile(new URL(path, root), "utf8");

test("every roadmap launch event is wired to a product boundary", async () => {
  const sources = await Promise.all([
    read("services/api/src/resolvelab_api/main.py"),
    read("apps/web/src/components/upload-wizard.tsx"),
    read("apps/web/src/components/evaluation-dashboard.tsx"),
    read("apps/web/src/components/export-workbench.tsx"),
    read("apps/web/src/components/usefulness-rating.tsx"),
  ]);
  const implementation = sources.join("\n");

  for (const eventName of [
    "sample_started",
    "sample_completed",
    "upload_flow_started",
    "upload_flow_completed",
    "run_completed",
    "run_failed",
    "brief_exported",
    "n8n_exported",
    "delete_requested",
    "delete_completed",
    "usefulness_rated",
  ]) {
    assert.ok(implementation.includes(`"${eventName}"`), eventName);
  }
});

test("launch collection remains exact, bounded, and aggregate-only", async () => {
  const [route, contract, service, privacy] = await Promise.all([
    read("apps/web/src/app/api/events/route.ts"),
    read("packages/contracts/src/contracts.ts"),
    read("services/api/src/resolvelab_api/launch_events.py"),
    read("apps/web/src/app/privacy/page.tsx"),
  ]);

  assert.match(route, /MAXIMUM_EVENT_BYTES = 256/);
  assert.match(route, /isTrustedMutationRequest/);
  assert.match(route, /isLaunchEventContract/);
  assert.match(contract, /usefulnessRatings = \["yes", "partly", "not_yet"\]/);
  assert.match(service, /action="launch_event"/);
  assert.match(service, /sha256/);
  assert.match(privacy, /no user, account, workspace, dataset/);
  assert.doesNotMatch(service, /INSERT|event_payload|raw_client/i);
});
