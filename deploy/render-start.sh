#!/usr/bin/env bash
set -euo pipefail

case "${DATABASE_URL:?Render Postgres connection URL is required}" in
  postgres://*) export DATABASE_URL="postgresql+psycopg://${DATABASE_URL#postgres://}" ;;
  postgresql://*) export DATABASE_URL="postgresql+psycopg://${DATABASE_URL#postgresql://}" ;;
esac
export PUBLIC_ORIGIN="${RENDER_EXTERNAL_URL:?Render service URL is required}"

alembic upgrade head

pids=()
cleanup() {
  if ((${#pids[@]})); then
    kill -TERM "${pids[@]}" 2>/dev/null || true
    wait "${pids[@]}" || true
  fi
}
trap cleanup EXIT
trap 'exit 0' TERM INT

celery -A app.celery_app:celery worker --loglevel=INFO --pool=solo --concurrency=1 &
pids+=("$!")
celery -A app.celery_app:celery beat --loglevel=INFO --schedule=/var/lib/helpdesk/celerybeat-schedule &
pids+=("$!")
uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}" &
pids+=("$!")

wait -n "${pids[@]}" || exit $?
echo 'A HelpDesk process stopped unexpectedly' >&2
exit 1
