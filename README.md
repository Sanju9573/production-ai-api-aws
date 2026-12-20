# Production AI API on AWS with CI/CD

A containerized FastAPI service for chat with uploaded-document context, deployed to AWS ECS Fargate through a GitHub Actions pipeline, with health checks, request metrics, and structured logs for CloudWatch.

```
git push -> GitHub Actions (pytest + coverage gate + docker build)
         -> Amazon ECR (image tagged with commit SHA)
         -> ECS Fargate (rolling deploy, waits for service stability)
         -> CloudWatch (JSON request logs, container health checks)
```

## Endpoints
| Endpoint | Purpose |
|---|---|
| `POST /chat` | Send a message; replies using recent history and uploaded documents |
| `POST /documents` | Upload a UTF-8 text file (max 1 MB) |
| `GET /history?session_id=` | Chat history for a session |
| `GET /health` | Liveness plus database check |
| `GET /metrics` | Request count, error rate, average and p95 latency |

## Stack
Python, FastAPI, SQLAlchemy (PostgreSQL in production, SQLite locally), Docker, Amazon ECR, ECS Fargate, GitHub Actions, CloudWatch, OpenAI API.

## Run locally
```bash
pip install -r requirements.txt
LLM_BACKEND=echo uvicorn app.main:app --reload       # no API key needed
# or with a real model:
OPENAI_API_KEY=sk-... uvicorn app.main:app --reload
pytest --cov=app
docker build -t ai-api . && docker run -p 8000:8000 ai-api
```

## Deploy to AWS (one-time setup)
1. Create an ECR repository `production-ai-api`, an ECS cluster and Fargate service (names in `.github/workflows/ci.yml`), and a PostgreSQL database (RDS).
2. Store `OPENAI_API_KEY` and `DATABASE_URL` in Secrets Manager; reference them in `infra/task-definition.json` (replace `<ACCOUNT_ID>`).
3. Create an IAM role GitHub can assume via OIDC and save its ARN as the repository secret `AWS_ROLE_ARN`. No long-lived AWS keys are stored.
4. Set the repository variable `DEPLOY_ENABLED` to `true` (Settings > Secrets and variables > Actions > Variables).
5. Push to `main`: tests run, the image is built and pushed, and the service is updated. Until `DEPLOY_ENABLED` is set, only the test job runs.

## Quality gates
- CI fails if test coverage drops below 80% (`--cov-fail-under=80`).
- Docker image runs as a non-root user with a built-in health check.
- Every request is logged as JSON (method, path, status, latency) for CloudWatch.

## Measured results
| Metric | Result | Conditions |
|---|---|---|
| Test coverage | [TBD] | `pytest --cov=app` |
| Average latency | [TBD] | [N] concurrent requests, [tool] |
| P95 latency | [TBD] | same test |
| Error rate | [TBD] | same test |
| CI/CD deploy time | [TBD] | from GitHub Actions run history |

Measure latency with a load test against the deployed service (for example `hey` or `locust`), then fill in the table with the real numbers.
