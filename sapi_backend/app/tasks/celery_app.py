from celery import Celery

from app.core.config import settings


celery_app = Celery(
    'sapi',
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        'app.tasks.document_processing_tasks',
        'app.tasks.notification_tasks',
        'app.tasks.maintenance_tasks',
    ]
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_time_limit=360,  # 6 min límite duro para evitar bloqueo de workers en scans complejos
    task_soft_time_limit=300,  # 5 min límite suave
    task_routes={
        'app.tasks.document_processing_tasks.*': {'queue': 'ai_processing'},
        'app.tasks.notification_tasks.*': {'queue': 'notifications'},
        'app.tasks.maintenance_tasks.*': {'queue': 'default'},
    },
    task_default_queue='default',
)

# ─── Programación periódica (Celery Beat) ─────────────────────────────────────
celery_app.conf.beat_schedule = {
    # Cada 30 minutos: marcar como ERROR documentos atascados en PROCESSING
    "reconcile-stuck-documents-every-30-min": {
        "task": "app.tasks.maintenance_tasks.reconcile_stuck_documents_task",
        "schedule": 30 * 60,  # segundos
    },
    # Cada 24 horas: eliminar archivos huérfanos en uploads/
    "cleanup-orphan-files-every-24h": {
        "task": "app.tasks.maintenance_tasks.cleanup_orphan_temp_files_task",
        "schedule": 24 * 60 * 60,  # segundos
    },
}

