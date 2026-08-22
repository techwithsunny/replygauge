import { createServer } from "node:http";

const port = Number.parseInt(process.env.RESOLVELAB_E2E_EMAIL_SINK_PORT ?? "8200", 10);
const expectedToken = "synthetic-e2e-email-token";
const deliveredCodes = new Map();

const server = createServer((request, response) => {
  const url = new URL(request.url ?? "/", `http://127.0.0.1:${port}`);

  if (request.method === "GET" && url.pathname === "/health") {
    response.writeHead(204).end();
    return;
  }

  if (request.method === "GET" && url.pathname === "/otp") {
    const email = url.searchParams.get("email") ?? "";
    const otp = deliveredCodes.get(email);
    response.writeHead(otp ? 200 : 404, { "content-type": "application/json" });
    response.end(JSON.stringify(otp ? { otp } : { error: "not_delivered" }));
    return;
  }

  if (request.method !== "POST" || url.pathname !== "/emails") {
    response.writeHead(404).end();
    return;
  }
  if (request.headers.authorization !== `Bearer ${expectedToken}`) {
    response.writeHead(401).end();
    return;
  }

  let body = "";
  request.setEncoding("utf8");
  request.on("data", (chunk) => {
    body += chunk;
    if (body.length > 16_384) request.destroy();
  });
  request.on("end", () => {
    try {
      const message = JSON.parse(body);
      const recipient = Array.isArray(message.to) ? message.to[0] : "";
      const match = typeof message.text === "string" ? message.text.match(/\b(\d{6})\b/u) : null;
      if (typeof recipient !== "string" || !recipient.endsWith("@example.test") || !match?.[1]) {
        response.writeHead(400).end();
        return;
      }
      deliveredCodes.set(recipient, match[1]);
      response.writeHead(200, { "content-type": "application/json" });
      response.end(JSON.stringify({ id: "synthetic-email-delivery" }));
    } catch {
      response.writeHead(400).end();
    }
  });
});

server.listen(port, "127.0.0.1");

function close() {
  server.close(() => process.exit(0));
}

process.on("SIGINT", close);
process.on("SIGTERM", close);
