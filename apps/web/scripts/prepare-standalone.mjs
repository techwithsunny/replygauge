import { cpSync } from "node:fs";
import { join } from "node:path";

const appRoot = join(import.meta.dirname, "..");
const standaloneApp = join(appRoot, ".next", "standalone", "apps", "web");

cpSync(join(appRoot, ".next", "static"), join(standaloneApp, ".next", "static"), {
  recursive: true,
});
cpSync(join(appRoot, "public"), join(standaloneApp, "public"), { recursive: true });
