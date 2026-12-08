from celery import Celery

from app.config import settings

celery = Celery("helpdesk", broker=f"{settings.redis_url.rstrip('/')}/0", include=["app.notifications.tasks"])
celery.conf.update(
    accept_content=["json"],
    task_serializer="json",
    task_ignore_result=True,
    task_reject_on_worker_lost=True,
    broker_connection_retry_on_startup=True,
    broker_connection_timeout=2,
    broker_transport_options={"socket_connect_timeout": 2, "socket_timeout": 2},
    timezone="UTC",
    beat_schedule={
        "recover-pending-notifications": {
            "task": "app.notifications.tasks.recover_pending_notifications",
            "schedule": 20.0,
        },
    },
)
