import path from "node:path";

import type { NextConfig } from "next";

interface SecurityHeader {
  readonly key: string;
  readonly value: string;
}

export function applicationSecurityHeaders(
  environment: string | undefined,
  configuredUploadOrigin?: string,
): SecurityHeader[] {
  const production = environment === "production";
  const scriptSources = ["'self'", "'unsafe-inline'"];
  if (!production) scriptSources.push("'unsafe-eval'");
  const connectSources = ["'self'"];
  if (configuredUploadOrigin) {
    try {
      const uploadUrl = new URL(configuredUploadOrigin);
      if (uploadUrl.protocol === "https:" || (!production && uploadUrl.protocol === "http:")) {
        connectSources.push(uploadUrl.origin);
      }
    } catch {
      // Invalid deployment configuration fails closed: direct uploads remain blocked by CSP.
    }
  }

  const contentSecurityPolicy = [
    "default-src 'self'",
    "base-uri 'self'",
    `connect-src ${connectSources.join(" ")}`,
    "font-src 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "img-src 'self' data:",
    "manifest-src 'self'",
    "object-src 'none'",
    `script-src ${scriptSources.join(" ")}`,
    "style-src 'self' 'unsafe-inline'",
    "worker-src 'self' blob:",
    ...(production ? ["upgrade-insecure-requests"] : []),
  ].join("; ");

  return [
    { key: "Content-Security-Policy", value: contentSecurityPolicy },
    { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
    {
      key: "Permissions-Policy",
      value: "camera=(), geolocation=(), microphone=(), payment=(), usb=()",
    },
    { key: "Referrer-Policy", value: "no-referrer" },
    { key: "X-Content-Type-Options", value: "nosniff" },
    { key: "X-Frame-Options", value: "DENY" },
    ...(production
      ? [
          {
            key: "Strict-Transport-Security",
            value: "max-age=63072000; includeSubDomains",
          },
        ]
      : []),
  ];
}

const nextConfig: NextConfig = {
  output: "standalone",
  // The repository keeps its own AGENTS.md; stop `next dev` from writing another one.
  agentRules: false,
  experimental: { agentUpgrade: false },
  outputFileTracingRoot: path.join(process.cwd(), "../.."),
  poweredByHeader: false,
  reactStrictMode: true,
  transpilePackages: ["@resolvelab/contracts"],
  async headers() {
    return [
      {
        headers: applicationSecurityHeaders(
          process.env.NODE_ENV,
          process.env.RESOLVELAB_BROWSER_UPLOAD_ORIGIN,
        ),
        source: "/:path*",
      },
    ];
  },
};

export default nextConfig;
