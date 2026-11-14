"""
Tests unitarios para app.tasks.maintenance_tasks.

Cobertura:
  - reconcile_stuck_documents_task: sin atascados, con atascados, rollback en error
  - cleanup_orphan_temp_files_task: skip en S3, skip sin directorio, eliminación de huérfanos
"""

import os
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch, PropertyMock

import pytest


# ─── Helpers ───────────────────────────────────────────────────────────────────

def _make_doc(
    status: str = "PROCESSING",
    minutes_ago: int = 20,
    filename: str = "factura.pdf",
    storage_path: str = "uploads/factura.pdf",
) -> MagicMock:
    """Crea un mock de Document con los atributos necesarios."""
    doc = MagicMock()
    doc.id = uuid.uuid4()
    doc.original_filename = filename
    doc.storage_path = storage_path
    doc.status = status
    doc.processing_error = None
    doc.processing_completed_at = None
    doc.processing_started_at = datetime.utcnow() - timedelta(minutes=minutes_ago)
    return doc


# ─── reconcile_stuck_documents_task ───────────────────────────────────────────

class TestReconcileStuckDocuments:
    """Tests para reconcile_stuck_documents_task."""

    def test_no_stuck_documents_returns_empty(self):
        """Si no hay documentos atascados, devuelve count=0."""
        mock_db = MagicMock()
        mock_query = mock_db.query.return_value.filter.return_value.all
        mock_query.return_value = []

        with patch(
            "app.tasks.maintenance_tasks.SessionLocal", return_value=mock_db
        ):
            from app.tasks.maintenance_tasks import reconcile_stuck_documents_task

            result = reconcile_stuck_documents_task()

        assert result["count"] == 0
        assert result["reconciled"] == []
        mock_db.commit.assert_not_called()

    def test_stuck_documents_are_marked_error(self):
        """Documentos atascados reciben status=ERROR y processing_error."""
        doc1 = _make_doc(minutes_ago=20)
        doc2 = _make_doc(minutes_ago=60, filename="contrato.pdf")

        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = [
            doc1,
            doc2,
        ]

        with patch(
            "app.tasks.maintenance_tasks.SessionLocal", return_value=mock_db
        ):
            from app.tasks.maintenance_tasks import (
                reconcile_stuck_documents_task,
                STUCK_ERROR_MESSAGE,
            )

            result = reconcile_stuck_documents_task()

        assert result["count"] == 2
        assert str(doc1.id) in result["reconciled"]
        assert str(doc2.id) in result["reconciled"]

        assert doc1.status == "ERROR"
        assert doc1.processing_error == STUCK_ERROR_MESSAGE
        assert doc1.processing_completed_at is not None

        assert doc2.status == "ERROR"
        assert doc2.processing_error == STUCK_ERROR_MESSAGE

        mock_db.commit.assert_called_once()

    def test_db_error_triggers_rollback(self):
        """Si la BD lanza excepción, se hace rollback y se relanza."""
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.side_effect = RuntimeError(
            "db failure"
        )

        with patch(
            "app.tasks.maintenance_tasks.SessionLocal", return_value=mock_db
        ):
            from app.tasks.maintenance_tasks import reconcile_stuck_documents_task

            with pytest.raises(RuntimeError, match="db failure"):
                reconcile_stuck_documents_task()

        mock_db.rollback.assert_called_once()
        mock_db.close.assert_called_once()

    def test_db_session_always_closed(self):
        """La sesión de BD se cierra incluso en el camino feliz."""
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = []

        with patch(
            "app.tasks.maintenance_tasks.SessionLocal", return_value=mock_db
        ):
            from app.tasks.maintenance_tasks import reconcile_stuck_documents_task

            reconcile_stuck_documents_task()

        mock_db.close.assert_called_once()


# ─── cleanup_orphan_temp_files_task ───────────────────────────────────────────

class TestCleanupOrphanTempFiles:
    """Tests para cleanup_orphan_temp_files_task."""

    def test_skips_when_provider_is_s3(self):
        """No hace nada si OBJECT_STORAGE_PROVIDER no es LOCAL."""
        mock_settings = MagicMock()
        mock_settings.OBJECT_STORAGE_PROVIDER = "AWS_S3"

        with patch("app.tasks.maintenance_tasks.SessionLocal"), patch(
            "app.tasks.maintenance_tasks.settings", mock_settings
        ):
            from app.tasks.maintenance_tasks import cleanup_orphan_temp_files_task

            result = cleanup_orphan_temp_files_task()

        assert result["skipped"] is True
        assert "non-local" in result["reason"]

    def test_skips_when_upload_dir_missing(self, tmp_path):
        """Si el directorio de uploads no existe, devuelve skipped."""
        mock_settings = MagicMock()
        mock_settings.OBJECT_STORAGE_PROVIDER = "LOCAL"
        mock_settings.LOCAL_STORAGE_PATH = str(tmp_path / "nonexistent")

        with patch("app.tasks.maintenance_tasks.SessionLocal"), patch(
            "app.tasks.maintenance_tasks.settings", mock_settings
        ):
            from app.tasks.maintenance_tasks import cleanup_orphan_temp_files_task

            result = cleanup_orphan_temp_files_task()

        assert result["skipped"] is True
        assert "not found" in result["reason"]

    def test_deletes_orphan_files(self, tmp_path):
        """Archivos sin referencia en BD son eliminados."""
        # Crear archivo referenciado y archivo huérfano
        referenced = tmp_path / "doc_referenced.pdf"
        orphan = tmp_path / "orphan_temp.pdf"
        referenced.write_bytes(b"referenced content")
        orphan.write_bytes(b"orphan content")

        mock_settings = MagicMock()
        mock_settings.OBJECT_STORAGE_PROVIDER = "LOCAL"
        mock_settings.LOCAL_STORAGE_PATH = str(tmp_path)

        # La BD "conoce" únicamente el archivo referenciado
        mock_db = MagicMock()
        row = MagicMock()
        row.storage_path = str(referenced)
        mock_db.query.return_value.all.return_value = [row]

        with patch(
            "app.tasks.maintenance_tasks.SessionLocal", return_value=mock_db
        ), patch("app.tasks.maintenance_tasks.settings", mock_settings):
            from app.tasks.maintenance_tasks import cleanup_orphan_temp_files_task

            result = cleanup_orphan_temp_files_task()

        assert len(result["deleted"]) == 1
        assert str(orphan) in result["deleted"]
        assert not orphan.exists(), "El archivo huérfano debería haber sido eliminado"
        assert referenced.exists(), "El archivo referenciado NO debe eliminarse"

    def test_keeps_all_referenced_files(self, tmp_path):
        """Si todos los archivos están en BD, no se elimina ninguno."""
        doc1 = tmp_path / "doc1.pdf"
        doc2 = tmp_path / "doc2.pdf"
        doc1.write_bytes(b"content1")
        doc2.write_bytes(b"content2")

        mock_settings = MagicMock()
        mock_settings.OBJECT_STORAGE_PROVIDER = "LOCAL"
        mock_settings.LOCAL_STORAGE_PATH = str(tmp_path)

        mock_db = MagicMock()
        row1, row2 = MagicMock(), MagicMock()
        row1.storage_path = str(doc1)
        row2.storage_path = str(doc2)
        mock_db.query.return_value.all.return_value = [row1, row2]

        with patch(
            "app.tasks.maintenance_tasks.SessionLocal", return_value=mock_db
        ), patch("app.tasks.maintenance_tasks.settings", mock_settings):
            from app.tasks.maintenance_tasks import cleanup_orphan_temp_files_task

            result = cleanup_orphan_temp_files_task()

        assert result["count"] == 0
        assert result["deleted"] == []
        assert doc1.exists()
        assert doc2.exists()

    def test_db_session_always_closed_on_cleanup(self, tmp_path):
        """La sesión se cierra correctamente incluso si no hay nada que borrar."""
        mock_settings = MagicMock()
        mock_settings.OBJECT_STORAGE_PROVIDER = "LOCAL"
        mock_settings.LOCAL_STORAGE_PATH = str(tmp_path)

        mock_db = MagicMock()
        mock_db.query.return_value.all.return_value = []

        with patch(
            "app.tasks.maintenance_tasks.SessionLocal", return_value=mock_db
        ), patch("app.tasks.maintenance_tasks.settings", mock_settings):
            from app.tasks.maintenance_tasks import cleanup_orphan_temp_files_task

            cleanup_orphan_temp_files_task()

        mock_db.close.assert_called_once()
