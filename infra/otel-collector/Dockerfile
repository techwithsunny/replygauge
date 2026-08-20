FROM otel/opentelemetry-collector-contrib:0.159.0

COPY infra/otel-collector/config.production.yaml /etc/otelcol-contrib/config.yaml

EXPOSE 10000 13133
USER 10001:10001
CMD ["--config=/etc/otelcol-contrib/config.yaml"]
