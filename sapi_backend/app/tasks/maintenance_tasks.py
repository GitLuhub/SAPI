"""
Tareas periódicas de mantenimiento para Celery Beat.

Registradas en celery_app.conf.beat_schedule:
  - reconcile_stuck_documents: cada 30 minutos
  - cleanup_orphan_temp_files: cada 24 horas
"""

import logging
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models.document import Document
from app.db.session import SessionLocal
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)

# ─── Constantes ────────────────────────────────────────────────────────────────

STUCK_THRESHOLD_MINUTES: int = 15  # tiempo máximo en PROCESSING antes de marcar ERROR
STUCK_ERROR_MESSAGE: str = (
    "Tiempo límite de procesamiento excedido. Documento desbloqueado para reintento."
)


# ─── Tarea 1: Reconciliación de documentos atascados ──────────────────────────

@celery_app.task(name="app.tasks.maintenance_tasks.reconcile_stuck_documents_task")
def reconcile_stuck_documents_task() -> dict:
    """
    Busca documentos que llevan más de STUCK_THRESHOLD_MINUTES en estado
    PROCESSING y los transiciona a ERROR con mensaje descriptivo.

    Se ejecuta cada 30 minutos vía Celery Beat.
    """
    db: Session = SessionLocal()
    reconciled: list[str] = []

    try:
        cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(
            minutes=STUCK_THRESHOLD_MINUTES
        )

        stuck_docs = (
            db.query(Document)
            .filter(
                Document.status == "PROCESSING",
                Document.processing_started_at <= cutoff,
            )
            .all()
        )

        if not stuck_docs:
            logger.info("reconcile_stuck_documents: no hay documentos atascados.")
            return {"reconciled": [], "count": 0}

        for doc in stuck_docs:
            doc.status = "ERROR"
            doc.processing_error = STUCK_ERROR_MESSAGE
            doc.processing_completed_at = datetime.utcnow()
            reconciled.append(str(doc.id))
            logger.warning(
                f"reconcile_stuck_documents: documento {doc.id} "
                f"({doc.original_filename}) marcado como ERROR tras "
                f"{STUCK_THRESHOLD_MINUTES}+ min en PROCESSING."
            )

        db.commit()
        logger.info(
            f"reconcile_stuck_documents: {len(reconciled)} documento(s) reconciliados."
        )
        return {"reconciled": reconciled, "count": len(reconciled)}

    except Exception as exc:
        db.rollback()
        logger.error(f"reconcile_stuck_documents: error inesperado — {exc}")
        raise
    finally:
        db.close()


# ─── Tarea 2: Limpieza de archivos huérfanos en uploads/ ───────────────────────

@celery_app.task(name="app.tasks.maintenance_tasks.cleanup_orphan_temp_files_task")
def cleanup_orphan_temp_files_task() -> dict:
    """
    Recorre el directorio de uploads local y elimina archivos físicos que no
    tienen referencia activa en la tabla `documents` (storage_path).

    Solo actúa en modo LOCAL (no S3). Se ejecuta cada 24 horas vía Celery Beat.
    """
    if settings.OBJECT_STORAGE_PROVIDER != "LOCAL":
        logger.info(
            "cleanup_orphan_temp_files: proveedor no es LOCAL, omitiendo limpieza."
        )
        return {"skipped": True, "reason": "non-local storage provider"}

    upload_dir: str = settings.LOCAL_STORAGE_PATH
    if not os.path.isdir(upload_dir):
        logger.warning(
            f"cleanup_orphan_temp_files: directorio de uploads no existe: {upload_dir}"
        )
        return {"skipped": True, "reason": "upload dir not found"}

    db: Session = SessionLocal()
    deleted: list[str] = []
    errors: list[str] = []

    try:
        # Recopilar todos los storage_path referenciados en BD
        referenced_paths: set[str] = {
            str(row.storage_path)
            for row in db.query(Document.storage_path).all()
        }

        # Recorrer archivos físicos en disco
        for root, _dirs, files in os.walk(upload_dir):
            for filename in files:
                abs_path = os.path.join(root, filename)
                # Comprobar si algún storage_path en BD coincide con esta ruta
                is_referenced = any(
                    ref_path in abs_path or abs_path.endswith(ref_path)
                    for ref_path in referenced_paths
                )
                if not is_referenced:
                    try:
                        os.remove(abs_path)
                        deleted.append(abs_path)
                        logger.info(
                            f"cleanup_orphan_temp_files: archivo huérfano eliminado: {abs_path}"
                        )
                    except OSError as remove_err:
                        errors.append(abs_path)
                        logger.error(
                            f"cleanup_orphan_temp_files: no se pudo eliminar {abs_path} — {remove_err}"
                        )

        logger.info(
            f"cleanup_orphan_temp_files: {len(deleted)} archivo(s) eliminados, "
            f"{len(errors)} error(es)."
        )
        return {"deleted": deleted, "errors": errors, "count": len(deleted)}

    except Exception as exc:
        logger.error(f"cleanup_orphan_temp_files: error inesperado — {exc}")
        raise
    finally:
        db.close()
