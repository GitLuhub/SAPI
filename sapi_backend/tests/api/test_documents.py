import uuid
import pytest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models.user import User
from app.db.models.document import Document, DocumentType
from app.db.models.extracted_data import ExtractedData
from app.core.security import get_password_hash, create_access_token
from datetime import timedelta


def create_test_token(user: User) -> str:
    return create_access_token(subject=str(user.id), expires_delta=timedelta(minutes=30))


def setup_user(db_session: Session, username="docuser", role="user") -> User:
    user = User(
        username=username,
        email=f"{username}@example.com",
        hashed_password=get_password_hash("password123"),
        role=role,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def make_doc(db_session: Session, user: User, status="UPLOADED", doc_id=None, filename="test.pdf") -> Document:
    doc_id = doc_id or uuid.uuid4()
    doc = Document(
        id=doc_id,
        original_filename=filename,
        storage_path=f"documents/{filename}",
        file_size="100",
        mime_type="application/pdf",
        status=status,
        upload_user_id=user.id,
    )
    db_session.add(doc)
    db_session.commit()
    db_session.refresh(doc)
    return doc


make_document = make_doc


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------

@patch("app.api.v1.endpoints.documents.notification_service")
@patch("app.api.v1.endpoints.documents.StorageService.upload_file", new_callable=AsyncMock)
@patch("app.api.v1.endpoints.documents.MessageBrokerService")
def test_upload_document(mock_broker, mock_upload, mock_notify, client: TestClient, db_session: Session):
    user = setup_user(db_session)
    token = create_test_token(user)
    response = client.post(
        "/api/v1/documents/",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("test.pdf", b"%PDF-1.4 test content", "application/pdf")},
    )
    assert response.status_code == 202


@patch("app.api.v1.endpoints.documents.StorageService.upload_file", new_callable=AsyncMock)
@patch("app.api.v1.endpoints.documents.MessageBrokerService")
def test_upload_invalid_extension(mock_broker, mock_upload, client: TestClient, db_session: Session):
    user = setup_user(db_session, username="docuser2")
    token = create_test_token(user)
    response = client.post(
        "/api/v1/documents/",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
    )
    assert response.status_code == 400


@patch("app.api.v1.endpoints.documents.StorageService.upload_file", new_callable=AsyncMock)
@patch("app.api.v1.endpoints.documents.MessageBrokerService")
def test_upload_empty_file(mock_broker, mock_upload, client: TestClient, db_session: Session):
    user = setup_user(db_session, username="docuser3")
    token = create_test_token(user)
    response = client.post(
        "/api/v1/documents/",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert response.status_code == 400


def test_upload_unauthenticated(client: TestClient):
    response = client.post(
        "/api/v1/documents/",
        files={"file": ("test.pdf", b"%PDF-1.4", "application/pdf")},
    )
    assert response.status_code == 401


@patch("app.api.v1.endpoints.documents.MessageBrokerService")
@patch("app.api.v1.endpoints.documents.StorageService.upload_file", new_callable=AsyncMock)
def test_upload_invalid_document_type_id(mock_upload, mock_broker, client: TestClient, db_session: Session):
    """Uploading with a non-existent document_type_id returns 422."""
    user = setup_user(db_session, username="docuser_dtype")
    token = create_test_token(user)
    fake_id = str(uuid.uuid4())
    response = client.post(
        f"/api/v1/documents/?document_type_id={fake_id}",
        files={"file": ("test.pdf", b"%PDF-1.4", "application/pdf")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

def test_list_documents(client: TestClient, db_session: Session):
    user = setup_user(db_session, username="docuser4")
    token = create_test_token(user)
    response = client.get("/api/v1/documents/", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


def test_list_documents_unauthenticated(client: TestClient):
    response = client.get("/api/v1/documents/")
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# Get document
# ---------------------------------------------------------------------------

def test_get_document(client: TestClient, db_session: Session):
    user = setup_user(db_session, username="docuser5")
    token = create_test_token(user)
    doc = make_doc(db_session, user)
    response = client.get(f"/api/v1/documents/{doc.id}", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["original_filename"] == "test.pdf"


def test_get_document_not_found(client: TestClient, db_session: Session):
    user = setup_user(db_session, username="docuser6")
    token = create_test_token(user)
    response = client.get(f"/api/v1/documents/{uuid.uuid4()}", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------

def test_get_document_status(client: TestClient, db_session: Session):
    user = setup_user(db_session, username="docuser7")
    token = create_test_token(user)
    doc = make_doc(db_session, user)
    response = client.get(f"/api/v1/documents/{doc.id}/status", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["status"] == "UPLOADED"


# ---------------------------------------------------------------------------
# Data (extracted fields)
# ---------------------------------------------------------------------------

def test_get_document_data(client: TestClient, db_session: Session):
    user = setup_user(db_session, username="docuser8")
    token = create_test_token(user)
    doc = make_doc(db_session, user)
    ed = ExtractedData(document_id=doc.id, field_name="field1", final_value="value1", is_corrected=False)
    db_session.add(ed)
    db_session.commit()
    response = client.get(f"/api/v1/documents/{doc.id}/data", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert len(response.json()["extracted_fields"]) == 1


def test_get_document_data_not_found(client: TestClient, db_session: Session):
    user = setup_user(db_session, username="docuser9")
    token = create_test_token(user)
    response = client.get(f"/api/v1/documents/{uuid.uuid4()}/data", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 404


def test_update_document_data(client: TestClient, db_session: Session):
    user = setup_user(db_session, username="docuser10", role="document_reviewer")
    token = create_test_token(user)
    doc = make_doc(db_session, user, status="REVIEW_NEEDED")
    ed = ExtractedData(document_id=doc.id, field_name="field1", final_value="old_val", is_corrected=False)
    db_session.add(ed)
    db_session.commit()
    response = client.put(
        f"/api/v1/documents/{doc.id}/data",
        headers={"Authorization": f"Bearer {token}"},
        json={"updates": [{"field_name": "field1", "new_value": "new_val"}]},
    )
    assert response.status_code == 200
    db_session.refresh(ed)
    assert ed.final_value == "new_val"
    assert ed.is_corrected is True


# ---------------------------------------------------------------------------
# Document types
# ---------------------------------------------------------------------------

def test_list_document_types(client: TestClient, db_session: Session):
    from app.services.cache_service import cache_service
    cache_service.delete("document_types:active")
    user = setup_user(db_session, username="docuser11")
    token = create_test_token(user)
    dt = DocumentType(name="Factura", description="Factura comercial", is_active=True)
    db_session.add(dt)
    db_session.commit()
    response = client.get("/api/v1/documents/types/", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    names = [t["name"] for t in response.json()]
    assert "Factura" in names


@patch("app.api.v1.endpoints.documents.cache_service.get")
def test_list_document_types_cache_hit(mock_cache_get, client: TestClient, db_session: Session):
    """When the cache has data, return it without querying the DB."""
    user = setup_user(db_session, username="docuser_cachehit")
    token = create_test_token(user)
    fake_id = str(uuid.uuid4())
    now = "2026-01-01T00:00:00"
    mock_cache_get.return_value = [
        {"id": fake_id, "name": "Cached Type", "description": None, "is_active": True,
         "created_at": now, "updated_at": now}
    ]

    response = client.get("/api/v1/documents/types/", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()[0]["name"] == "Cached Type"


def test_list_documents_multi_tenant_isolation(client: TestClient, db_session: Session):
    """Un usuario estándar solo ve sus propios documentos, no los de otros usuarios."""
    user1 = setup_user(db_session, username="tenant_user1")
    user2 = setup_user(db_session, username="tenant_user2")
    token1 = create_test_token(user1)
    token2 = create_test_token(user2)

    doc1 = make_document(db_session, user1, filename="user1_secret.pdf")
    doc2 = make_document(db_session, user2, filename="user2_secret.pdf")

    # user1 solo debe ver su doc1
    res1 = client.get("/api/v1/documents/", headers={"Authorization": f"Bearer {token1}"})
    assert res1.status_code == 200
    filenames1 = [d["original_filename"] for d in res1.json()["items"]]
    assert "user1_secret.pdf" in filenames1
    assert "user2_secret.pdf" not in filenames1
