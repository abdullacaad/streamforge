# StreamForge on Kubernetes

This guide deploys the API, worker, and (for local development only) a single-node Redpanda broker.

## Prerequisites

- Docker, `kind`, `kubectl`, and Kustomize (or a kubectl build with Kustomize support).
- Helm 3 if using the chart.
- Published images at `ghcr.io/abdullacaad/streamforge-api` and `ghcr.io/abdullacaad/streamforge-worker`, with tags matching the selected overlay/values. The `dev` and `1.0.0` tags in these examples must exist before deployment.

## Bootstrap a local kind cluster

```bash
kind create cluster --name streamforge
kubectl cluster-info --context kind-streamforge
```

If the GHCR images are private, authenticate and configure image pull credentials separately; no registry secret is included here.

## Deploy with Kustomize

Development:

```bash
kubectl apply -k k8s/overlays/dev
kubectl -n streamforge get pods,svc
```

Production-shaped configuration (not a production-ready broker topology):

```bash
kubectl apply -k k8s/overlays/prod
```

The prod overlay scales API to three replicas and worker to two, raises their resource settings, and pins image tags to `1.0.0`. It still includes the base single-node Redpanda StatefulSet; replace that broker with a managed/HA Kafka-compatible service before production use.

## Deploy with Helm

```bash
helm upgrade --install streamforge charts/streamforge \
  --namespace streamforge --create-namespace

helm upgrade --install streamforge charts/streamforge \
  --namespace streamforge --create-namespace \
  -f charts/streamforge/values-prod.yaml
```

The production values disable the bundled Redpanda and set a placeholder external bootstrap address. Replace `REPLACE_WITH_EXTERNAL_BROKER:9092` with the actual broker endpoint before deploying. Ensure topic creation and required broker ACLs are handled in that environment.

## Verify

```bash
kubectl -n streamforge get deployments,statefulsets,pods,services
kubectl -n streamforge rollout status deployment/streamforge-api
kubectl -n streamforge rollout status deployment/streamforge-worker
kubectl -n streamforge logs deployment/streamforge-api
kubectl -n streamforge logs deployment/streamforge-worker
kubectl -n streamforge port-forward service/streamforge-api 8000:8000
```

Then check `http://127.0.0.1:8000/health`. Worker readiness/liveness uses a TCP check on port 9101; it verifies that the metrics listener accepts connections, not that Kafka consumption is healthy.

## Roll back

For Kustomize-managed Deployments, re-apply the previous known-good overlay/image tags or use rollout history:

```bash
kubectl -n streamforge rollout history deployment/streamforge-api
kubectl -n streamforge rollout undo deployment/streamforge-api
kubectl -n streamforge rollout undo deployment/streamforge-worker
```

For Helm:

```bash
helm -n streamforge history streamforge
helm -n streamforge rollback streamforge <REVISION>
```

## Limits and operational notes

- The bundled Redpanda configuration is a **single-node dev-container setup for local kind development only**. It is not a resilient production broker, and the sample StatefulSet does not configure durable PVC-backed storage.
- The prod Kustomize overlay intentionally retains the base Redpanda resource. The Helm production values disable bundled Redpanda, but require a real external broker address.
- No Kubernetes Secrets, credentials, TLS, network policies, PodDisruptionBudgets, autoscaling, backup/restore, or production storage policies are created. Do not put credentials in ConfigMaps.
- API/worker image tags are examples; image publication, architecture compatibility, and GHCR access were not verified.
- The worker TCP probe assumes the metrics exporter listens on `0.0.0.0:9101`. It does not prove the worker can connect to Redpanda or process events.
- Resource values are starting points; profile under representative load and adjust for your cluster.
- The API probe assumes `/health` is a lightweight readiness/liveness endpoint.
- Kustomize and Helm templates are provided as source. They have not been applied to a live cluster in this environment.
