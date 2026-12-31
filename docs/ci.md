# StreamForge CI

## Pipeline

`.github/workflows/ci.yml` runs on pushes, pull requests, and manual dispatches.

1. **Lint** — installs `requirements.txt` and `requirements-dev.txt`, then runs `ruff check .` and `ruff format --check .`.
2. **Test** — uses Python 3.12, pip dependency caching, and runs `python -m pytest -q`.
3. **YAML** — installs PyYAML and parses Kubernetes manifests, Helm chart metadata/values, observability YAML, and root `docker-compose*.yml` / `.yaml` files. Helm files under `charts/**/templates/` are excluded because Go-template syntax is not plain YAML before Helm rendering.
4. **Docker matrix** — independently builds the API and worker images using the repository root as context and their service Dockerfiles. Trivy scans each built image for CRITICAL vulnerabilities, ignoring unfixed findings. A CRITICAL finding that is not ignored fails the job.
5. **Summary** — writes the result of the lint, test, YAML, and Docker jobs to the GitHub Actions run summary.

## Image publishing

Only a push event targeting `refs/heads/main` logs in to GHCR and publishes:

- `ghcr.io/abdullacaad/streamforge-api`
- `ghcr.io/abdullacaad/streamforge-worker`

Each image receives a full commit-SHA tag and `latest`. Pull requests, other branches, and manual workflow dispatches build and scan but do not publish.

The workflow uses the repository-provided `GITHUB_TOKEN` with `packages: write` only in the Docker job. Confirm the repository/package settings permit publishing to these GHCR package names and that the repository owner matches `abdullacaad`.

## What to check in GitHub

- Open **Actions → StreamForge CI** and inspect each job.
- Confirm the YAML job discovers the expected files.
- Confirm both Docker matrix entries use the intended Dockerfiles and build contexts.
- On a successful push to `main`, confirm both GHCR packages contain the SHA and `latest` tags.
- Review Trivy output before treating an image as deployable.

## Honest limits

- This workflow file has not been executed on GitHub Actions in this package-generation environment.
- Docker builds, Trivy database downloads/scans, GHCR authentication, and publishing have not been run here.
- The workflow assumes both Dockerfiles exist at the specified paths and can build from repository-root context.
- The workflow assumes the dependencies in the existing requirements files install cleanly on Python 3.12.
- Helm Go-template files are intentionally not parsed as plain YAML. This job does not run `helm lint` or render charts.
- YAML parsing proves syntax only; it does not validate Kubernetes API schemas, Kustomize build output, Compose semantics, or deployment readiness.
- The Trivy gate covers CRITICAL vulnerabilities with `ignore-unfixed`; it does not replace runtime security review or image provenance/signature verification.
- The `.yamllint.yml` file is optional configuration; the workflow does not currently install or run yamllint.
