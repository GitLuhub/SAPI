import pytest
from scripts.evaluate_extraction import (
    normalize_text,
    normalize_number,
    normalize_date,
    field_matches,
    run_benchmark,
)


def test_normalize_helpers():
    # Texto
    assert normalize_text("  Factura   DE PROVEEDOR  ") == "factura de proveedor"
    assert normalize_text("") == ""

    # Números y Monedas
    assert normalize_number("1.452,00 €") == "1452.00"
    assert normalize_number("1452.00 EUR") == "1452.00"
    assert normalize_number("$485.60") == "485.60"
    assert normalize_number(" 3.630,00 EUR ") == "3630.00"

    # Fechas
    assert normalize_date("15/10/2026") == "2026-10-15"
    assert normalize_date("01-11-2026") == "2026-11-01"
    assert normalize_date("2026/10/28") == "2026-10-28"
    assert normalize_date("2026-12-01") == "2026-12-01"


def test_field_matches():
    # Fechas con formatos distintos pero misma fecha
    assert field_matches("fecha_emision", "15/10/2026", "2026-10-15") is True
    assert field_matches("fecha_vencimiento", "2026-12-01", "01/12/2026") is True

    # Importes con símbolos y puntuaciones distintas
    assert field_matches("importe_total", "1.452,00 €", "1452.00") is True
    assert field_matches("importe_iva", "252.00 EUR", "252,00") is True

    # NIF/CIF con espacios o guiones
    assert field_matches("nif_cif_proveedor", "B-88392011", "B88392011") is True
    assert field_matches("nif_cif_proveedor", "A 28941029", "A-28941029") is True

    # Texto libre
    assert field_matches("partes_involucradas", "SAPI Technologies S.L. y DataFlow Tech Corp", "SAPI Technologies S.L. y DataFlow Tech Corp") is True
    assert field_matches("numero_factura", "FAC-2026-001", "FAC-2026-002") is False


def test_run_benchmark_mock_dataset():
    mini_dataset = [
        {
            "id": "doc_01",
            "document_type_expected": "Factura de Proveedor",
            "raw_text": "Factura FAC-01 Total: 100 EUR",
            "expected_fields": {
                "numero_factura": "FAC-01",
                "importe_total": "100.00",
            },
        },
        {
            "id": "doc_02",
            "document_type_expected": "Contrato Simple",
            "raw_text": "Contrato de servicios entre A y B",
            "expected_fields": {
                "partes_involucradas": "Empresa A y Empresa B",
                "valor_monetario": "5000.00 EUR",
            },
        },
    ]

    report = run_benchmark(mini_dataset, use_mock=True)

    assert report["metadata"]["total_documents"] == 2
    assert report["summary"]["classification_accuracy"] == 1.0
    assert report["summary"]["overall_field_accuracy"] == 1.0
    assert report["summary"]["total_fields_evaluated"] == 4
    assert report["summary"]["total_fields_matched"] == 4

    assert "Factura de Proveedor" in report["classification_confusion_matrix"]
    assert "Contrato Simple" in report["classification_confusion_matrix"]

    assert "alta (>=0.90)" in report["confidence_calibration"]
    assert report["confidence_calibration"]["alta (>=0.90)"]["observed_accuracy"] == 1.0
