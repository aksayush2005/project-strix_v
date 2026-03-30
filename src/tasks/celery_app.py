from src.core.config import settings

try:
    from celery import Celery

    celery_app = Celery(
        "aegisguard",
        broker=settings.celery_broker_url,
        backend=settings.celery_result_backend,
    )
    celery_app.conf.task_default_queue = "aegisguard"
    celery_app.autodiscover_tasks(["src.tasks"])
except Exception:  # pragma: no cover
    class _LocalTaskWrapper:
        def __init__(self, fn):
            self.fn = fn

        def __call__(self, *args, **kwargs):
            return self.fn(*args, **kwargs)

        def delay(self, *args, **kwargs):
            return self.fn(*args, **kwargs)

    class _LocalCelery:
        def task(self, *args, **kwargs):
            def decorator(fn):
                return _LocalTaskWrapper(fn)

            return decorator

    celery_app = _LocalCelery()
