# Build candidates only. Both inputs must be reviewed linux/amd64 immutable digests.
ARG KUBECTL_IMAGE
ARG PYTHON_IMAGE
FROM ${KUBECTL_IMAGE} AS kubectl
FROM ${PYTHON_IMAGE}
COPY --from=kubectl /bin/kubectl /usr/local/bin/kubectl
WORKDIR /opt/guard
COPY scripts/load/phase7-rollout-guard.py scripts/load/phase7-trace-preservation-source.py scripts/load/preserve-phase7-traces.py scripts/load/phase7-trace-stream.py scripts/load/phase7-trace-retention.py scripts/load/collect-phase7-traces.py scripts/load/phase7-tracing-observer.py scripts/load/phase7-diagnostics.py scripts/load/phase7-collector-counters.py ./
ENV PYTHONDONTWRITEBYTECODE=1 KUBECONFIG=/dev/null HOME=/tmp
USER 65532:65532
ENTRYPOINT ["python3", "/opt/guard/phase7-rollout-guard.py"]
