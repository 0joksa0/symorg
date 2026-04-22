# Experimental Microservices Performance Lab (LQN + Surrogate Ready)

Lokalni, reproducibilni, Docker Compose baziran sistem za performance eksperimente:
- `client -> gateway -> service_a -> service_b`
- svi pozivi su sinhroni HTTP
- fokus je merenje i kalibracija modela, ne produkcija

## 1) Arhitektura i repozitorijum

```text
.
├── docker-compose.yml
├── .env.example
├── Makefile
├── README.md
├── common/
│   └── common/
├── gateway/
├── service_a/
├── service_b/
├── prometheus/
│   └── prometheus.yml
├── grafana/
│   ├── provisioning/
│   └── dashboards/
├── loadtest/
│   └── locustfile.py
├── scripts/
│   ├── run_scenario.sh
│   ├── create_manifest.py
│   ├── export_aggregates.py
│   └── resource_summary.py
├── results/
│   ├── locust/
│   ├── traces/
│   ├── manifests/
│   └── aggregates/
└── model_eval/
```

## 2) Pokretanje sistema

1. (Opcionalno) kopiraj env defaulte:
```bash
cp .env.example .env
```
2. Podigni sve servise:
```bash
make up
```
3. Zaustavi:
```bash
make down
```
4. Logovi:
```bash
make logs
```

Portovi:
- Gateway: `8000`
- Service A: `8001`
- Service B: `8002`
- Prometheus: `9090`
- Grafana: `3000`
- Locust UI: `8089`

Ako je host port `8000` zauzet, koristi override:
```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.no-host-gateway.yml docker compose up -d --build
```
Tada je gateway na hostu `http://localhost:18000`, dok Locust i interni servisi i dalje koriste `http://gateway:8000`.
Za tačne manifest debug snapshot-e uz ovaj override postavi i:
```bash
export GATEWAY_HOST_PORT=18000
```

Eksperimentalni preset-i za bottleneck kontrast:
- `.env.scenario_a_upstream_bottleneck`: A/upstream bottleneck baseline
- `.env.scenario_b_downstream_bottleneck`: B/downstream bottleneck setup

Primer pokretanja B scenarija:
```bash
set -a
. ./.env.scenario_b_downstream_bottleneck
set +a
export COMPOSE_FILE=docker-compose.yml:docker-compose.no-host-gateway.yml
export GATEWAY_HOST_PORT=18000
docker compose up -d --build --force-recreate
bash scripts/run_scenario.sh medium_load
bash scripts/run_scenario.sh high_load
```

## 3) Health i debug provera

```bash
curl -s http://localhost:8000/healthz | jq
curl -s http://localhost:8001/healthz | jq
curl -s http://localhost:8002/healthz | jq

curl -s http://localhost:8000/debug/config | jq
curl -s http://localhost:8001/debug/config | jq
curl -s http://localhost:8002/debug/config | jq
```

## 4) Endpoints

- Gateway
  - `POST /api/process`
  - `GET /healthz`
  - `GET /debug/config`
  - `GET /metrics`
- Service A
  - `POST /internal/work`
  - `GET /healthz`
  - `GET /debug/config`
  - `GET /metrics`
- Service B
  - `POST /internal/work`
  - `GET /healthz`
  - `GET /debug/config`
  - `GET /metrics`

## 5) Sintetički rad i konkurentnost

Merenje je preko `time.perf_counter()`.

CPU-like rad: matematička petlja do ciljanog trajanja.
IO-like rad: `asyncio.sleep`.

Konfiguracija (primer):
- Gateway: `GATEWAY_LOCAL_PRE_CPU_MS`, `GATEWAY_LOCAL_PRE_IO_MS`, `GATEWAY_LOCAL_POST_CPU_MS`, `GATEWAY_LOCAL_POST_IO_MS`, `MAX_CONCURRENCY_GATEWAY`
- Service A: `A_LOCAL_PRE_CPU_MS`, `A_LOCAL_PRE_IO_MS`, `A_LOCAL_POST_CPU_MS`, `A_LOCAL_POST_IO_MS`, `MAX_CONCURRENCY_A`
- Service B: `SERVICE_B_CPU_MS`, `SERVICE_B_IO_MS`, `MAX_CONCURRENCY_B`

Queue wait se meri kao čekanje do `semaphore.acquire`.

## 6) Load test scenariji

Podržani preset-i:
- `low_load`
- `medium_load`
- `high_load`
- `near_saturation`
- `burst`
- `step_up`

Pokretanje:
```bash
make test-low
make test-medium
make test-high
make test-near-sat
make test-burst
make test-step-up
```

Svaki scenario radi headless Locust i snima:
- `results/locust/<scenario>/<timestamp>_stats.csv`
- `results/locust/<scenario>/<timestamp>_stats_history.csv`
- `results/locust/<scenario>/<timestamp>_failures.csv`

## 7) Eksperimentalni artefakti

Za svaki scenario se generišu:
- Trace export (opciono): `results/traces/<scenario>/<timestamp>.jsonl`
- Manifest: `results/manifests/<scenario>/<timestamp>.json`
- Aggregate KPI: `results/aggregates/<scenario>/<timestamp>.json`
- Resource summary: `results/aggregates/<scenario>/<timestamp>_resource_summary.json`

Manifest uključuje:
- `experiment_id`, `scenario_tag`, start/end vreme
- git hash (ako je dostupan)
- docker image listing
- env snapshot (performance relevant)
- service `/debug/config` snapshot
- locust parametre
- izlazne fajlove

## 8) Grafana

- URL: `http://localhost:3000`
- default: `admin / admin` (podesivo preko `.env`)
- Prometheus data source i dashboard su auto-provisioned.

Dashboard paneli pokrivaju:
1. Gateway average latency
2. Gateway p95 latency
3. Throughput po servisu
4. Queue wait po servisu
5. Local service time po servisu
6. Downstream call duration A->B
7. In-flight requests
8. Worker slot usage
9. Error count
10. Worker busy utilization proxy

## 9) Ključne metrike (LQN-ready)

- `http_requests_total`
- `http_request_duration_seconds`
- `in_flight_requests`
- `worker_slots_in_use`
- `request_queue_wait_seconds`
- `local_service_time_seconds`
- `end_to_end_handler_time_seconds`
- `worker_busy_seconds_total`
- `downstream_calls_total`
- `downstream_call_duration_seconds`
- `downstream_errors_total`
- `app_errors_total`
- `process_cpu_percent`
- `process_resident_memory_bytes`
- `process_virtual_memory_bytes`
- `process_num_threads`
- `process_open_fds`
- `process_uptime_seconds`

Napomena: `request_id` nije Prometheus label (samo log/trace).

## 10) PromQL helperi

Gateway throughput:
```promql
sum(rate(http_requests_total{service="gateway",route="/api/process",status_code=~"2.."}[1m]))
```

Gateway mean latency:
```promql
sum(rate(http_request_duration_seconds_sum{service="gateway",route="/api/process"}[1m]))
/
sum(rate(http_request_duration_seconds_count{service="gateway",route="/api/process"}[1m]))
```

Gateway p95 latency:
```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="gateway",route="/api/process"}[1m])
  )
)
```

Mean queue wait service_a:
```promql
sum(rate(request_queue_wait_seconds_sum{service="service_a"}[1m]))
/
sum(rate(request_queue_wait_seconds_count{service="service_a"}[1m]))
```

Mean local service time service_b:
```promql
sum(rate(local_service_time_seconds_sum{service="service_b"}[1m]))
/
sum(rate(local_service_time_seconds_count{service="service_b"}[1m]))
```

Mean downstream call A->B:
```promql
sum(rate(downstream_call_duration_seconds_sum{caller="service_a",callee="service_b"}[1m]))
/
sum(rate(downstream_call_duration_seconds_count{caller="service_a",callee="service_b"}[1m]))
```

Utilization proxy service_b:
```promql
rate(worker_busy_seconds_total{service="service_b"}[1m]) / MAX_CONCURRENCY_B
```

Resource helpers:
```promql
avg_over_time(process_cpu_percent{service="service_a"}[1m])
max_over_time(process_resident_memory_bytes{service="service_b"}[1m])
avg_over_time(process_num_threads{service="gateway"}[1m])
```

## 11) How the collected data maps to LQN calibration and surrogate evaluation

Service demand estimation:
- `local_service_time_seconds` (po servisu, bez queue/downstream)
- `downstream_call_duration_seconds` (A->B)

Visit ratio estimation:
- `throughput(service_b) / throughput(service_a)` iz `http_requests_total`

Validation metrics:
- gateway end-to-end latency (`http_request_duration_seconds` i `end_to_end_handler_time_seconds`)
- throughput i error rate
- queue wait po servisu

Interpretation-only metrics (real system behavior):
- process CPU/RSS/threads/open_fds
- worker slot usage

Model-layer benchmark metrics (u `model_eval/`):
- prediction time, batch throughput, CPU time, peak RSS, artifact size

## 12) Jasno razdvajanje metrika

A) System-under-test metrics:
- svi Prometheus signali iz `gateway/service_a/service_b` pod opterećenjem.

B) Model-evaluation metrics:
- svi benchmark rezultati iz `model_eval/scripts/benchmark_models.py`.

Ove dve grupe se ne mešaju u runtime servisima.

## 13) model_eval (offline harness)

Primer:
```bash
python3 model_eval/scripts/build_dataset.py
python3 model_eval/scripts/benchmark_models.py --dataset model_eval/data/processed/dataset.jsonl
python3 model_eval/scripts/summarize_results.py
```

## 14) Pretpostavke i namerne simplifikacije

Pretpostavke:
- dva sekvencijalna poziva A->B po request-u
- bez horizontalnog autoscaling-a
- lokalni Docker runtime

Namerne simplifikacije:
- bez baze
- bez cache-a
- bez message broker-a
- bez retry/circuit-breaker logike
- bez auth
- bez persistence layer-a
- bez kompleksnog business domena

Cilj je jasan performance experiment i laka kalibracija/izvoz podataka.
