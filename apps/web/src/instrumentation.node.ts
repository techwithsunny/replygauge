import { OTLPTraceExporter } from "@opentelemetry/exporter-trace-otlp-http";
import { NodeSDK } from "@opentelemetry/sdk-node";

import { isExportableServerSpan } from "./lib/telemetry";

class ReplyGaugeTraceExporter extends OTLPTraceExporter {
  override export(
    spans: Parameters<OTLPTraceExporter["export"]>[0],
    resultCallback: Parameters<OTLPTraceExporter["export"]>[1],
  ): void {
    super.export(
      spans.filter((span) =>
        isExportableServerSpan(span.instrumentationScope.name, span.attributes),
      ),
      resultCallback,
    );
  }
}

const endpoint = process.env.RESOLVELAB_OTEL_EXPORTER_OTLP_ENDPOINT;
const runtime = globalThis as typeof globalThis & { __resolvelabTelemetry?: NodeSDK };

if (endpoint && !runtime.__resolvelabTelemetry) {
  const exporterEndpoint = endpoint.includes("://") ? endpoint : `http://${endpoint}`;
  const sdk = new NodeSDK({
    autoDetectResources: false,
    serviceName: "resolvelab-web",
    traceExporter: new ReplyGaugeTraceExporter({
      url: `${exporterEndpoint.replace(/\/$/, "")}/v1/traces`,
    }),
  });
  sdk.start();
  runtime.__resolvelabTelemetry = sdk;
}
