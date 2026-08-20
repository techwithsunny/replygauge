import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const configuration = JSON.parse(readFileSync(process.argv[2] ?? 0, "utf8"));
const runtime = ["caddy", "postgres", "temporal", "otel-collector", "api", "worker", "web"];

let cpu = 0;
let memory = 0;
for (const name of runtime) {
  const service = configuration.services?.[name];
  assert.ok(service, `missing runtime service: ${name}`);
  assert.ok(Number(service.cpus) > 0, `${name} must have a CPU limit`);
  assert.ok(Number(service.mem_limit) > 0, `${name} must have a memory limit`);
  cpu += Number(service.cpus);
  memory += Number(service.mem_limit);
}

assert.ok(cpu <= 2, `runtime CPU limits total ${cpu}, expected no more than 2`);
assert.ok(
  memory <= 5.5 * 1024 ** 3,
  `runtime memory limits total ${memory}, expected no more than 5.5 GiB`,
);
process.stdout.write(
  `Resource contract passed: ${cpu.toFixed(2)} vCPU, ${(memory / 1024 ** 3).toFixed(2)} GiB\n`,
);
