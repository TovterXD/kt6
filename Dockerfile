FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system helpdesk \
    && useradd --system --gid helpdesk --no-create-home helpdesk \
    && install -d -o helpdesk -g helpdesk /var/lib/helpdesk

COPY app app
COPY alembic alembic
COPY alembic.ini .
COPY deploy/render-start.sh deploy/render-start.sh
USER helpdesk
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
