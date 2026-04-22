.PHONY: up down logs test-low test-medium test-high test-near-sat test-burst test-step-up

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=200

test-low:
	bash scripts/run_scenario.sh low_load

test-medium:
	bash scripts/run_scenario.sh medium_load

test-high:
	bash scripts/run_scenario.sh high_load

test-near-sat:
	bash scripts/run_scenario.sh near_saturation

test-burst:
	bash scripts/run_scenario.sh burst

test-step-up:
	bash scripts/run_scenario.sh step_up
