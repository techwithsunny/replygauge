import { SpanStatusCode, trace, type Attributes } from "@opentelemetry/api";

const ALLOWED_ATTRIBUTES = new Set([
  "http.request.method",
  "http.response.status_code",
  "http.route",
  "resolvelab.result.class",
]);
const SAFE_VALUE = /^[a-zA-Z0-9_.:/{}-]{1,160}$/;

type SafeValue = string | boolean | number;

export function isExportableServerSpan(
  instrumentationScopeName: string,
  values: Readonly<Record<string, unknown>>,
): boolean {
  if (instrumentationScopeName !== "resolvelab-web") return false;
  try {
    safeTelemetryAttributes(values as Readonly<Record<string, SafeValue | undefined>>);
    return true;
  } catch {
    return false;
  }
}

export function safeTelemetryAttributes(
  values: Readonly<Record<string, SafeValue | undefined>>,
): Attributes {
  const attributes: Attributes = {};
  for (const [key, value] of Object.entries(values)) {
    if (!ALLOWED_ATTRIBUTES.has(key)) {
      throw new Error(`Telemetry attribute is not allowlisted: ${key}`);
    }
    if (value === undefined) continue;
    if (!["boolean", "number", "string"].includes(typeof value)) {
      throw new TypeError(`Telemetry attribute value has unsupported type: ${key}`);
    }
    if (typeof value === "number" && !Number.isFinite(value)) {
      throw new Error(`Telemetry attribute value is not finite: ${key}`);
    }
    if (typeof value === "string" && !SAFE_VALUE.test(value)) {
      throw new Error(`Telemetry attribute value is unsafe: ${key}`);
    }
    attributes[key] = value;
  }
  return attributes;
}

export async function withServerSpan<T>(
  name: string,
  values: Readonly<Record<string, SafeValue | undefined>>,
  operation: () => Promise<T>,
): Promise<T> {
  if (!SAFE_VALUE.test(name)) throw new Error("Telemetry span name is unsafe");
  const tracer = trace.getTracer("resolvelab-web", "0.1.0");
  return tracer.startActiveSpan(
    name,
    { attributes: safeTelemetryAttributes(values) },
    async (span) => {
      try {
        const result = await operation();
        span.setAttribute("resolvelab.result.class", "success");
        return result;
      } catch (error) {
        span.setStatus({ code: SpanStatusCode.ERROR });
        span.setAttribute("resolvelab.result.class", "error");
        throw error;
      } finally {
        span.end();
      }
    },
  );
}
