# Plan de Especificación y Ejecución — Fase 7 (Sprints P, Q, R)
## Proyecto SAPI: Presentación Técnica, Demo Pública y Rigor de IA

**Documento:** Plan de Implementación de Fase 7  
**Fecha:** 14 de Noviembre de 2026  
**Responsable:** BMAD Software Engineering Collective (John, Winston, Amelia, Murat, Sally, Mary)  
**Ubicación Central:** `_bmad-output/planning-artifacts/plan_fase_7_sapi.md`  
**Estado:** Listo para Ejecución  

---

## 1. Visión y Objetivos de la Fase 7

El proyecto SAPI ha alcanzado un nivel de madurez técnica de producción post-Sprint K. La **Fase 7** tiene como objetivo convertir esta excelencia técnica en una **carta de presentación de alto impacto**, verificable de manera inmediata por evaluadores técnicos, reclutadores, clientes corporativos e inversores.

```mermaid
flowchart LR
    subgraph SprintP ["Sprint P: Demo en Vivo"]
        P1["P1: Config VPS & SSL"] --> P2["P2: Seed Automático"]
        P2 --> P3["P3: Screencast & GIF"]
    end

    subgraph SprintQ ["Sprint Q: README de Alto Impacto"]
        Q1["Q1: Decisiones de Ingeniería"] --> Q2["Q2: Badges Dinámicos"]
        Q2 --> Q3["Q3: Matriz de Seguridad"]
    end

    subgraph SprintR ["Sprint R: Rigor de IA & Benchmark"]
        R1["R1: Dataset Ground Truth"] --> R2["R2: Script de Evaluación"]
        R2 --> R3["R3: Reporte de Calibración"]
    end

    SprintP --> SprintQ
    SprintQ --> SprintR
```

---

## 2. Desglose Detallado por Sprint

### 🚀 Sprint P — Demo Pública y Experiencia en Vivo (Estimado: 1 Sesión)

> **Objetivo:** Permitir que cualquier visitante explore el sistema en funcionamiento en menos de 30 segundos, sin necesidad de compilar localmente ni configurar API keys.

#### Historia P1: Despliegue en VPS y Configuración de Producción
*   **Alcance Técnico:**
    *   Variables de entorno de producción: `ENVIRONMENT=production`, forzando `secure=True` en la cookie del refresh token.
    *   Automatización de certificados SSL Let's Encrypt mediante Certbot / Nginx.
    *   Configuración de subdominio o DNS dinámico (ej. DuckDNS o dominio propio).
*   **Criterios de Aceptación:**
    *   [x] HTTPS activo con calificación SSL Labs A / TLS 1.3.
    *   [x] Redirección automática de HTTP (80) a HTTPS (443).
    *   [x] Cookie `refresh_token` con atributos `HttpOnly`, `Secure` y `SameSite=Lax`.

#### Historia P2: Script de Carga de Datos Demo (`seed_demo.py`)
*   **Ubicación:** `sapi_backend/scripts/seed_demo.py`
*   **Comportamiento:**
    *   Debe ser **idempotente**: si la base de datos ya contiene documentos o usuarios demo, no duplica registros.
    *   Se ejecuta automáticamente en el arranque de Docker (`docker-compose.yml`) tras las migraciones de Alembic si `SEED_DEMO=true`.
*   **Datos Precargados:**
    *   **Usuarios:**
        *   `admin@sapi.local` / `admin123` (`is_superuser=True`, rol `admin`).
        *   `revisor@sapi.local` / `revisor123` (rol `document_reviewer`).
        *   `usuario@sapi.local` / `user123` (rol `user`).
    *   **Documentos (entre 6 y 8 casos reales ficticios):**
        *   3 Facturas procesadas exitosamente (`status=PROCESSED`) con los 7 campos completos y alta confianza (>0.92).
        *   2 Contratos simples procesados (`status=PROCESSED`).
        *   1 Factura en estado `REVIEW_NEEDED` con un campo (`nif_cif_proveedor`) en confianza baja (0.58, alerta amarilla/roja) para que el evaluador pruebe el flujo de corrección HIL.
        *   1 Documento en estado `ERROR` para que el evaluador pruebe el botón de reintento manual (Sprint K).
*   **Criterios de Aceptación:**
    *   [x] El script puede ejecutarse de forma aislada: `python sapi_backend/scripts/seed_demo.py`.
    *   [x] Los archivos binarios de ejemplo se copian al storage correspondiente (`uploads/demo/`).
    *   [x] Se añaden tests unitarios en `sapi_backend/tests/test_seed_demo.py` para asegurar que el seed no falle en CI/CD.

#### Historia P3: GIF Demostrativo en Cabecera de README
*   **Guión del Screencast (60–90 segundos):**
    1.  *Acto 1 (0-15s):* Login con usuario revisor y vista panorámica del Dashboard con filtros activos.
    2.  *Acto 2 (15-35s):* Arrastre y subida de una factura en PDF → Notificación toast y procesamiento asíncrono.
    3.  *Acto 3 (35-65s):* Apertura del visor de detalle → Visualización de confianza por colores → Edición de un campo corregido manualmente (HIL) y guardado.
    4.  *Acto 4 (65-80s):* Regreso al Dashboard y descarga inmediata en CSV / XLSX.
*   **Criterios de Aceptación:**
    *   [x] GIF optimizado (< 5 MB) o video webm incrustado directamente en el README.

---

### 📄 Sprint Q — README como Carta de Presentación Técnica (Estimado: 1 Sesión)

> **Objetivo:** Comunicar la madurez técnica, las decisiones de arquitectura no obvias y el rigor de ingeniería a un evaluador técnico en los primeros 15 segundos de lectura.

#### Historia Q1: Sección "Decisiones de Arquitectura y Trade-offs"
*   **Contenido:**
    *   *Aislamiento de Tareas Pesadas:* Por qué Celery + Redis frente a `BackgroundTasks` de FastAPI (evitar bloqueo del Event Loop asíncrono durante parsing y OCR).
    *   *Repository Pattern:* Por qué desacoplar CRUD de los controladores HTTP (testabilidad, contratos limpios, desacoplamiento de SQLAlchemy).
    *   *Resiliencia de IA:* Por qué Circuit Breaker ante Gemini API (protección contra saturación de cuota y cascada de timeouts).
    *   *Seguridad en Capas:* Por qué tokens de refresco en cookies `HttpOnly` en lugar de localStorage (mitigación de ataques XSS).

#### Historia Q2: Badges de Calidad y Stack
*   **Badges:**
    *   `Coverage: 99.93%` (Shields.io verde).
    *   `Python: 3.13+` | `FastAPI: 0.115+` | `PostgreSQL: 15`.
    *   `React: 18+` | `TypeScript: 5+` | `Tailwind CSS`.
    *   `Docker: 8 Servicios` | `TLS: 1.3`.
    *   `Tests: 259 Pytest / 49 Vitest`.

#### Historia Q3: Matriz de Capacidades y Seguridad
*   **Tabla comparativa:**
    *   Autenticación: JWT Access + HttpOnly Refresh.
    *   Autorización: RBAC estricto en dependencias con comprobación de propiedad de recursos.
    *   Rate Limiting: Diferenciado por rol (`10/min` usuario, `30/min` revisor, `1000/min` admin).
    *   Auditoría: Registro persistente en `audit_logs` con IP y user-agent.
    *   GDPR: Endpoints de exportación de datos y derecho al olvido.
    *   Observabilidad: Métricas Prometheus, Grafana y Flower activos.

---

### 🧪 Sprint R — Evaluación de Calidad de la IA (Ground Truth & Benchmark) (Estimado: 2 Sesiones)

> **Objetivo:** Aportar validación cuantitativa y rigor científico al rendimiento de extracción y clasificación de Gemini, fundamental para perfiles de AI/ML Engineering.

#### Historia R1: Dataset Curado de Ground Truth (`ground_truth.json`)
*   **Ubicación:** `sapi_backend/evaluation/ground_truth.json`
*   **Estructura:**
    ```json
    [
      {
        "id": "factura_001",
        "file_path": "evaluation/samples/factura_001.pdf",
        "document_type_expected": "Factura de Proveedor",
        "expected_fields": {
          "numero_factura": "FAC-2026-0042",
          "fecha_emision": "2026-02-15",
          "fecha_vencimiento": "2026-03-15",
          "nombre_proveedor": "Tecnología Avanzada S.L.",
          "nif_cif_proveedor": "B-12345678",
          "importe_total": "1250.50",
          "importe_iva": "262.61"
        }
      }
    ]
    ```
*   **Volumen:** 12 a 15 documentos de muestra curados (8 facturas y 5 contratos con variaciones de layout).

#### Historia R2: Script de Benchmark Automatizado (`evaluate_extraction.py`)
*   **Ubicación:** `sapi_backend/scripts/evaluate_extraction.py`
*   **Métricas Calculadas:**
    1.  **Exact Match (EM) por Campo:** % de campos donde la extracción normalizada coincide exactamente con el valor esperado.
    2.  **Precisión de Clasificación:** Matriz de confusión entre Factura y Contrato.
    3.  **Calibración de Confianza:** Relación entre la confianza emitida por Gemini ($c \in [0, 1]$) y la tasa real de acierto (identificación de sobreconfianza del modelo).
*   **Salida:** Reporte en consola formateado en tabla y archivo JSON de resultados en `_bmad-output/planning-artifacts/benchmark_gemini_sapi.json`.

#### Historia R3: Pruebas Automatizadas del Evaluador
*   **Ubicación:** `sapi_backend/tests/test_evaluation.py`
*   Pruebas unitarias que verifican la lógica de cálculo de métricas usando mocks, asegurando que la suite de tests generales siga corriendo en segundos y sin consumir cuota real de Gemini.

---

## 3. Matriz de Dependencias y Cronograma de Ejecución

```
Día 1: Sprint P (Seed & Demo) ──────► P1, P2 listos y testeados
Día 2: Sprint Q (README & Badges) ──► README reestructurado y badges activos
Día 3-4: Sprint R (Benchmark IA) ───► Dataset curado y script de evaluación validado
```

## 4. Criterios de Aceptación Globales de la Fase 7
1.  **100% de cumplimiento en directrices de artefactos:** Todos los reportes, scripts de seed y resultados de benchmark deben residir en `_bmad-output/planning-artifacts/`.
2.  **Cero regresión en tests:** La suite de pytest (259+) y Vitest (49+) debe permanecer al 100% en verde tras cada sprint.
3.  **Idempotencia garantizada:** El seed y las tareas de mantenimiento no deben corromper estados de despliegues existentes.
