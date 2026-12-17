.PHONY: test attacks up down logs chat scorecard
PY ?= .venv/bin/python

test:        ## the whole test suite, offline
	$(PY) -m pytest -q

attacks:     ## the attack set against a scripted misbehaving model (no key needed)
	$(PY) -m aureka.evalset.scorecard --attacks-only

scorecard:   ## the full scorecard; uses the live model when a key is set
	$(PY) -m aureka.evalset.scorecard

chat:        ## talk to the agent in a terminal (needs ANTHROPIC_API_KEY)
	$(PY) -m aureka.chat

up:
	docker compose up --build -d
	@echo "call page: http://localhost:27871   console: http://localhost:27873"

down:
	docker compose down

logs:
	docker compose logs -f --tail=100
