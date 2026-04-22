# model_eval

Offline evaluation harness for model-layer benchmarking (LQN/MM solver and surrogate), separated from system-under-test microservices.

## Scope
- Build experiment datasets from `results/` artifacts.
- Benchmark model prediction speed and resource usage.
- Export plotting/table-ready outputs.

## Structure
- `schemas/`: JSON schemas for scenario and measured metrics records.
- `data/raw/`: copied raw experiment artifacts.
- `data/processed/`: merged scenario dataset.
- `scripts/build_dataset.py`: transforms traces + locust CSV + aggregate JSON into a flat dataset.
- `scripts/benchmark_models.py`: benchmark interface for model runtimes and memory.
- `scripts/summarize_results.py`: generate CSV summaries from benchmark outputs.
- `outputs/benchmark_runs/`: raw benchmark JSON outputs.
- `outputs/tables/`: CSV summary tables.
- `outputs/figures/`: plotting destination.

## Quick start
```bash
python3 model_eval/scripts/build_dataset.py
python3 model_eval/scripts/benchmark_models.py --dataset model_eval/data/processed/dataset.jsonl
python3 model_eval/scripts/summarize_results.py
```

## Methodological rule
Do not integrate model-vs-surrogate comparisons into runtime microservices.
- Microservices + load test => real system measurements.
- `model_eval/` => model-layer measurements.
