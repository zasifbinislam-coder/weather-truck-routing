#!/usr/bin/env bash
set -euo pipefail
pip install -r backend/requirements.txt
(cd frontend && npm ci && npm run build)
(cd backend && python manage.py collectstatic --noinput)
