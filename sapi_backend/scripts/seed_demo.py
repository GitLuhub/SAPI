"""Script de Carga de Datos Demo (Seed) — Proyecto SAPI

Crea datos representativos para demostraciones en vivo, evaluaciones técnicas
y pruebas de usuario sin requerir carga manual de documentos.

Idempotente: Puede ejecutarse múltiples veces sin duplicar registros.
Usuarios creados:
  - admin@sapi.local / admin123 (Rol admin)
  - revisor@sapi.local / revisor123 (Rol document_reviewer)
  - usuario@sapi.local / user123 (Rol user)
Documentos precargados:
  - 3 Facturas procesadas (PROCESSED)
  - 2 Contratos simples procesados (PROCESSED)
  - 1 Factura con baja confianza (REVIEW_NEEDED) para demostración de Human-in-the-Loop
  - 1 Documento fallido (ERROR) para demostración de reintento manual
"""

import os
import sys
import uuid
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session

# Ajustar PYTHONPATH si se ejecuta de forma aislada
current_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.abspath(os.path.join(current_dir, ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.core.config import settings
from app.core.security import get_password_hash
from app.db.models.user import User
from app.db.models.document import Document, DocumentType
from app.db.models.extracted_data import ExtractedData
from app.db.session import SessionLocal

# PDF mínimo válido en especificación 1.4 (abre en cualquier visor sin error)
MINIMAL_VALID_PDF = (
    b"%PDF-1.4\n"
    b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Resources<<>>>>endobj\n"
    b"xref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n"
    b"0000000115 00000 n \ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n206\n%%EOF\n"
)


def ensure_storage_file(storage_rel_path: str, content: bytes = MINIMAL_VALID_PDF) -> None:
    """Escribe el binario en el storage local para que las descargas/previews no den 404."""
    try:
        base_storage = settings.LOCAL_STORAGE_PATH
        full_path = os.path.join(base_storage, storage_rel_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        if not os.path.exists(full_path):
            with open(full_path, "wb") as f:
                f.write(content)
    except Exception as e:
        print(f"  [Aviso Storage] No se pudo escribir archivo físico {storage_rel_path}: {e}")


def seed_demo(db: Session, create_files: bool = True) -> dict:
    """Ejecuta el seed de datos de demostración de manera idempotente.
    Retorna un diccionario con el conteo de entidades creadas o existentes.
    """
    stats = {
        "users_created": 0,
        "users_existing": 0,
        "doc_types_created": 0,
        "documents_created": 0,
        "documents_existing": 0,
    }

    print("=== Iniciando Seed Demo SAPI ===")

    # 1. Tipos de Documento
    type_definitions = [
        ("Factura de Proveedor", "Documentos de facturas emitidas por proveedores y acreedores"),
        ("Contrato Simple", "Documentos de contratos comerciales y prestación de servicios"),
    ]
    doc_types = {}
    for name, desc in type_definitions:
        existing = db.query(DocumentType).filter(DocumentType.name == name).first()
        if not existing:
            dt = DocumentType(id=uuid.uuid4(), name=name, description=desc, is_active=True)
            db.add(dt)
            db.flush()
            doc_types[name] = dt
            stats["doc_types_created"] += 1
            print(f"  + Tipo de documento creado: '{name}'")
        else:
            doc_types[name] = existing

    # 2. Usuarios del Sistema
    user_definitions = [
        ("admin", "admin@sapi.local", "Administrador SAPI", "admin123", "admin", True),
        ("reviewer", "revisor@sapi.local", "Revisor Oficial Documental", "revisor123", "document_reviewer", False),
        ("user1", "usuario@sapi.local", "Usuario General Empresa", "user123", "user", False),
    ]
    users = {}
    for username, email, full_name, raw_pwd, role, is_super in user_definitions:
        existing = db.query(User).filter((User.username == username) | (User.email == email)).first()
        if not existing:
            u = User(
                id=uuid.uuid4(),
                username=username,
                email=email,
                full_name=full_name,
                hashed_password=get_password_hash(raw_pwd),
                role=role,
                is_active=True,
                is_superuser=is_super,
            )
            db.add(u)
            db.flush()
            users[username] = u
            stats["users_created"] += 1
            print(f"  + Usuario creado: {username} ({role})")
        else:
            users[username] = existing
            stats["users_existing"] += 1

    db.commit()

    owner_user = users.get("user1") or users.get("admin")
    reviewer_user = users.get("reviewer") or users.get("admin")
    type_factura = doc_types.get("Factura de Proveedor")
    type_contrato = doc_types.get("Contrato Simple")

    now = datetime.utcnow()

    # 3. Catálogo de Documentos Demo Representativos
    demo_docs = [
        # --- Factura 1 (PROCESSED - Exitosa) ---
        {
            "filename": "factura_servicios_cloud_nov2026.pdf",
            "type": type_factura,
            "status": "PROCESSED",
            "confidence": "0.97",
            "summary": "Factura por servicios de infraestructura en la nube correspondiente al período de noviembre 2026. Emisor: Cloud Hosting Pro S.L.",
            "error": None,
            "days_ago": 2,
            "fields": [
                ("numero_factura", "Número de Factura", "FAC-2026-8831", "0.98"),
                ("fecha_emision", "Fecha de Emisión", "2026-11-01", "0.99"),
                ("fecha_vencimiento", "Fecha de Vencimiento", "2026-12-01", "0.95"),
                ("nombre_proveedor", "Nombre del Proveedor", "Cloud Hosting Pro S.L.", "0.99"),
                ("nif_cif_proveedor", "NIF/CIF del Proveedor", "B-88392011", "0.96"),
                ("importe_total", "Importe Total", "1452.00", "0.98"),
                ("importe_iva", "Importe IVA", "252.00", "0.97"),
            ],
        },
        # --- Factura 2 (PROCESSED - Exitosa) ---
        {
            "filename": "factura_material_oficina_oct2026.pdf",
            "type": type_factura,
            "status": "PROCESSED",
            "confidence": "0.95",
            "summary": "Factura por adquisición de suministros y material ergonómico de oficina. Emisor: Suministros Integrales S.A.",
            "error": None,
            "days_ago": 5,
            "fields": [
                ("numero_factura", "Número de Factura", "INV-40192", "0.96"),
                ("fecha_emision", "Fecha de Emisión", "2026-10-15", "0.98"),
                ("fecha_vencimiento", "Fecha de Vencimiento", "2026-11-15", "0.94"),
                ("nombre_proveedor", "Nombre del Proveedor", "Suministros Integrales S.A.", "0.97"),
                ("nif_cif_proveedor", "NIF/CIF del Proveedor", "A-28941029", "0.95"),
                ("importe_total", "Importe Total", "485.60", "0.96"),
                ("importe_iva", "Importe IVA", "84.28", "0.93"),
            ],
        },
        # --- Factura 3 (PROCESSED - Exitosa) ---
        {
            "filename": "factura_consultoria_seguridad.pdf",
            "type": type_factura,
            "status": "PROCESSED",
            "confidence": "0.98",
            "summary": "Factura por auditoría de ciberseguridad y pentesting sobre entornos cloud. Emisor: CyberShield Defense S.L.",
            "error": None,
            "days_ago": 8,
            "fields": [
                ("numero_factura", "Número de Factura", "CS-2026-099", "0.99"),
                ("fecha_emision", "Fecha de Emisión", "2026-10-28", "0.99"),
                ("fecha_vencimiento", "Fecha de Vencimiento", "2026-11-28", "0.96"),
                ("nombre_proveedor", "Nombre del Proveedor", "CyberShield Defense S.L.", "0.99"),
                ("nif_cif_proveedor", "NIF/CIF del Proveedor", "B-99881122", "0.98"),
                ("importe_total", "Importe Total", "3630.00", "0.99"),
                ("importe_iva", "Importe IVA", "630.00", "0.97"),
            ],
        },
        # --- Contrato 1 (PROCESSED - Exitoso) ---
        {
            "filename": "contrato_prestacion_servicios_saas.pdf",
            "type": type_contrato,
            "status": "PROCESSED",
            "confidence": "0.94",
            "summary": "Contrato marco de prestación de servicios de software SaaS con SLA 99.9%, penalizaciones y anexo de confidencialidad y DPA GDPR.",
            "error": None,
            "days_ago": 12,
            "fields": [
                ("partes_involucradas", "Partes Involucradas", "SAPI Technologies S.L. y DataFlow Tech Corp", "0.95"),
                ("fecha_firma", "Fecha de Firma", "2026-01-10", "0.97"),
                ("fecha_inicio", "Fecha de Inicio", "2026-02-01", "0.96"),
                ("fecha_fin", "Fecha de Fin", "2027-01-31", "0.94"),
                ("objeto_contrato", "Objeto del Contrato", "Plataforma de procesamiento documental inteligente en la nube", "0.93"),
                ("valor_monetario", "Valor Monetario", "24000.00 EUR/año", "0.95"),
                ("clausulas_clave", "Cláusulas Clave", "SLA 99.9%, penalizaciones, confidencialidad estricta y DPA GDPR anexo", "0.92"),
            ],
        },
        # --- Contrato 2 (PROCESSED - Exitoso) ---
        {
            "filename": "contrato_arrendamiento_sede_madrid.pdf",
            "type": type_contrato,
            "status": "PROCESSED",
            "confidence": "0.96",
            "summary": "Contrato de arrendamiento comercial de oficinas corporativas por 2 años con fianza legal de 2 mensualidades.",
            "error": None,
            "days_ago": 18,
            "fields": [
                ("partes_involucradas", "Partes Involucradas", "Inmobiliaria Castellana S.A. y SAPI Technologies S.L.", "0.97"),
                ("fecha_firma", "Fecha de Firma", "2026-03-01", "0.98"),
                ("fecha_inicio", "Fecha de Inicio", "2026-04-01", "0.97"),
                ("fecha_fin", "Fecha de Fin", "2028-03-31", "0.95"),
                ("objeto_contrato", "Objeto del Contrato", "Arrendamiento de inmueble para uso de oficinas en Paseo de la Castellana 120", "0.96"),
                ("valor_monetario", "Valor Monetario", "4500.00 EUR/mes", "0.98"),
                ("clausulas_clave", "Cláusulas Clave", "Fianza legal de 2 meses, seguro de responsabilidad civil, preaviso de 3 meses", "0.94"),
            ],
        },
        # --- Factura 4 (REVIEW_NEEDED - Demo Human-in-the-Loop) ---
        {
            "filename": "factura_proveedor_escaneada_dudosa.pdf",
            "type": type_factura,
            "status": "REVIEW_NEEDED",
            "confidence": "0.65",
            "summary": "Documento escaneado de baja resolución. La IA extrajo la mayoría de campos pero el NIF presenta baja confianza por mancha en el texto.",
            "error": None,
            "days_ago": 1,
            "fields": [
                ("numero_factura", "Número de Factura", "F-2026/041", "0.89"),
                ("fecha_emision", "Fecha de Emisión", "2026-11-10", "0.92"),
                ("fecha_vencimiento", "Fecha de Vencimiento", "2026-12-10", "0.88"),
                ("nombre_proveedor", "Nombre del Proveedor", "Logística Rápida Peninsular S.L.", "0.86"),
                ("nif_cif_proveedor", "NIF/CIF del Proveedor", "B-??49102", "0.58"),  # <-- Campo con baja confianza (< 0.70)
                ("importe_total", "Importe Total", "720.00", "0.91"),
                ("importe_iva", "Importe IVA", "124.96", "0.87"),
            ],
        },
        # --- Documento 5 (ERROR - Demo Reintento Manual Sprint K) ---
        {
            "filename": "factura_servidor_caido_error.pdf",
            "type": type_factura,
            "status": "ERROR",
            "confidence": None,
            "summary": None,
            "error": "Timeout al conectar con el servicio de procesamiento documental. Código de error: 504 Gateway Timeout",
            "days_ago": 0,
            "fields": [],
        },
    ]

    for item in demo_docs:
        existing_doc = db.query(Document).filter(
            Document.original_filename == item["filename"],
            Document.upload_user_id == owner_user.id
        ).first()

        if existing_doc:
            stats["documents_existing"] += 1
            continue

        doc_id = uuid.uuid4()
        storage_rel_path = f"documents/{owner_user.id}/{doc_id}.pdf"
        created_timestamp = now - timedelta(days=item["days_ago"], hours=3)

        doc = Document(
            id=doc_id,
            original_filename=item["filename"],
            storage_path=storage_rel_path,
            file_size=str(len(MINIMAL_VALID_PDF)),
            mime_type="application/pdf",
            status=item["status"],
            upload_user_id=owner_user.id,
            document_type_id=item["type"].id if item["type"] else None,
            classification_confidence=item["confidence"],
            executive_summary=item["summary"],
            processing_started_at=created_timestamp,
            processing_completed_at=created_timestamp + timedelta(seconds=12) if item["status"] != "ERROR" else None,
            processing_error=item["error"],
            created_at=created_timestamp,
            updated_at=created_timestamp,
        )
        db.add(doc)
        db.flush()

        # Insertar campos extraídos
        for field_name, field_label, final_value, ai_conf in item["fields"]:
            ext_field = ExtractedData(
                id=uuid.uuid4(),
                document_id=doc.id,
                field_name=field_name,
                field_label=field_label,
                ai_extracted_value=final_value,
                ai_confidence=ai_conf,
                final_value=final_value,
                is_corrected=False,
                created_at=created_timestamp,
                updated_at=created_timestamp,
            )
            db.add(ext_field)

        if create_files:
            ensure_storage_file(storage_rel_path, MINIMAL_VALID_PDF)

        stats["documents_created"] += 1
        print(f"  + Documento demo creado: {item['filename']} [{item['status']}]")

    db.commit()
    print("\n=== Resumen de Seed Demo ===")
    print(f"  Usuarios creados: {stats['users_created']} (Existentes: {stats['users_existing']})")
    print(f"  Tipos creados:    {stats['doc_types_created']}")
    print(f"  Documentos creados: {stats['documents_created']} (Existentes: {stats['documents_existing']})")
    print("Seed completado exitosamente.\n")
    return stats


if __name__ == "__main__":
    session = SessionLocal()
    try:
        seed_demo(session)
    finally:
        session.close()
