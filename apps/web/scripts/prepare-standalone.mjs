import { cpSync, existsSync, readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const appRoot = join(import.meta.dirname, "..");
const standaloneApp = join(appRoot, ".next", "standalone", "apps", "web");
const contract = JSON.parse(readFileSync(join(appRoot, "design-contract.json"), "utf8"));
const contractComment = `<!--
THESIS: ${contract.thesis}
OWN-WORLD: ${contract.ownWorld}
STORY: ${contract.story}
FIRST VIEWPORT: ${contract.firstViewport}
FORM: ${contract.form}
FINISH: ${contract.finish}
-->`;

function injectContract(directory) {
  if (!existsSync(directory)) return;

  for (const entry of readdirSync(directory)) {
    const path = join(directory, entry);
    if (statSync(path).isDirectory()) {
      injectContract(path);
      continue;
    }

    if (!entry.endsWith(".html")) continue;

    const html = readFileSync(path, "utf8");
    if (html.includes(contract.seed)) continue;

    writeFileSync(path, html.replace(/(<body[^>]*>)/, `$1${contractComment}`));
  }
}

cpSync(join(appRoot, ".next", "static"), join(standaloneApp, ".next", "static"), {
  recursive: true,
});
cpSync(join(appRoot, "public"), join(standaloneApp, "public"), { recursive: true });

injectContract(join(appRoot, ".next", "server", "app"));
injectContract(join(standaloneApp, ".next", "server", "app"));
