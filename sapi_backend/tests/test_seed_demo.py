import pytest
from sqlalchemy.orm import Session

from app.db.models.user import User
from app.db.models.document import Document, DocumentType
from app.db.models.extracted_data import ExtractedData
from scripts.seed_demo import seed_demo


def test_seed_demo_creates_entities_and_is_idempotent(db_session: Session):
    # 1. Primera ejecución: base de datos limpia
    stats_first = seed_demo(db_session, create_files=False)

    assert stats_first["users_created"] >= 3
    assert stats_first["documents_created"] == 7

    # Verificar usuarios creados
    admin = db_session.query(User).filter(User.username == "admin").first()
    assert admin is not None
    assert admin.role == "admin"
    assert admin.is_superuser is True

    reviewer = db_session.query(User).filter(User.username == "reviewer").first()
    assert reviewer is not None
    assert reviewer.role == "document_reviewer"

    user1 = db_session.query(User).filter(User.username == "user1").first()
    assert user1 is not None
    assert user1.role == "user"

    # Verificar tipos de documentos
    doc_types = db_session.query(DocumentType).all()
    type_names = {dt.name for dt in doc_types}
    assert "Factura de Proveedor" in type_names
    assert "Contrato Simple" in type_names

    # Verificar documentos y estados
    documents = db_session.query(Document).all()
    assert len(documents) == 7

    statuses = [doc.status for doc in documents]
    assert statuses.count("PROCESSED") == 5
    assert statuses.count("REVIEW_NEEDED") == 1
    assert statuses.count("ERROR") == 1

    # Verificar documento HIL (REVIEW_NEEDED)
    doc_hil = db_session.query(Document).filter(Document.status == "REVIEW_NEEDED").first()
    assert doc_hil is not None
    assert doc_hil.original_filename == "factura_proveedor_escaneada_dudosa.pdf"
    assert doc_hil.classification_confidence == "0.65"

    nif_field = db_session.query(ExtractedData).filter(
        ExtractedData.document_id == doc_hil.id,
        ExtractedData.field_name == "nif_cif_proveedor"
    ).first()
    assert nif_field is not None
    assert nif_field.ai_confidence == "0.58"
    assert nif_field.is_corrected is False

    # Verificar documento ERROR
    doc_err = db_session.query(Document).filter(Document.status == "ERROR").first()
    assert doc_err is not None
    assert "Timeout" in doc_err.processing_error
    err_fields = db_session.query(ExtractedData).filter(ExtractedData.document_id == doc_err.id).all()
    assert len(err_fields) == 0

    # 2. Segunda ejecución: debe ser 100% IDEMPOTENTE
    stats_second = seed_demo(db_session, create_files=False)

    assert stats_second["users_created"] == 0
    assert stats_second["documents_created"] == 0
    assert stats_second["documents_existing"] == 7

    # Total de registros debe mantenerse constante
    assert db_session.query(Document).count() == 7
    assert db_session.query(User).count() >= 3
