# SAPI — Sistema de Automatización y Procesamiento Documental Inteligente

[![Coverage](https://img.shields.io/badge/Coverage-99.93%25-brightgreen?style=flat-square&logo=pytest)](file:///z:/proyectos/SAPI/sapi_backend/tests)
[![Python](https://img.shields.io/badge/Python-3.13%2B-blue?style=flat-square&logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-336791?style=flat-square&logo=postgresql)](https://www.postgresql.org)
[![React](https://img.shields.io/badge/React-18%2B-61DAFB?style=flat-square&logo=react)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5%2B-3178C6?style=flat-square&logo=typescript)](https://www.typescriptlang.org)
[![Docker](https://img.shields.io/badge/Docker-8%20Servicios-2496ED?style=flat-square&logo=docker)](file:///z:/proyectos/SAPI/docker-compose.yml)
[![Tests Backend](https://img.shields.io/badge/Tests%20Pytest-259%20passed-success?style=flat-square)](file:///z:/proyectos/SAPI/sapi_backend/tests)
[![Tests Frontend](https://img.shields.io/badge/Tests%20Vitest-49%20passed-success?style=flat-square)](file:///z:/proyectos/SAPI/sapi_frontend/src)
[![Security](https://img.shields.io/badge/Security-TLS%201.3%20%7C%20RBAC%20%7C%20GDPR-blueviolet?style=flat-square)](file:///z:/proyectos/SAPI/nginx/conf.d/default.conf)

**SAPI** es una plataforma de ingeniería documental cloud-native impulsada por Inteligencia Artificial multimodal (**Google Gemini 2.5 Flash**). Automatiza el ciclo completo de ingestión, clasificación fiscal/contractual, extracción estructurada de entidades y resúmenes ejecutivos sobre **facturas de proveedores** y **contratos comerciales**, integrando una estación de revisión humana (*Human-in-the-Loop*) para garantizar exactitud operativa y cumplimiento normativo.

---

## 💡 ¿Por qué SAPI? Decisiones de Ingeniería y Arquitectura

SAPI fue diseñado bajo estándares de software profesional empresarial, priorizando la resiliencia ante fallos externos, la observabilidad en producción y la separación estricta de responsabilidades:

| Decisión Técnica | Alternativa Descartada | Justificación de Ingeniería |
| :--- | :--- | :--- |
| **Worker Asíncrono (Celery + Redis)** | `BackgroundTasks` de FastAPI | El parsing de PDFs complejos y la decodificación multimodal son intensivos en CPU y memoria. Ejecutarlos dentro del proceso web bloquearía el *Event Loop* asíncrono de FastAPI, degradando la latencia de la API HTTP. Celery aísla la carga en contenedores dedicados con concurrencia acotada. |
| **Repository Pattern (`app/crud/`)** | Lógica CRUD en endpoints HTTP | Desacopla la capa de transporte HTTP de las operaciones de base de datos. Permite probar la lógica de persistencia y transacciones de forma aislada, reutilizar consultas compuestas (eliminando problemas de N+1 queries) y facilitar migraciones futuras de persistencia. |
| **Circuit Breaker ante Gemini API** | Reintentos lineales simples | Si Google Gemini experimenta degradación, cortes de red o límites de cuota (HTTP 429), reintentar sin control satura las colas y dispara el gasto de API. El Circuit Breaker corta las llamadas tras 3 fallos consecutivos, entra en enfriamiento de 120s y activa fallbacks automáticos seguros. |
| **Tokens Híbridos (Bearer + HttpOnly)** | JWT almacenado en `localStorage` | Guardar tokens de autenticación en `localStorage` deja la sesión vulnerable a ataques Cross-Site Scripting (XSS). SAPI usa Access Tokens de vida corta (30 min) en memoria/header y Refresh Tokens (7 días) en cookies con banderas `HttpOnly`, `Secure` y `SameSite=Lax`. |
| **Rate Limiting $O(1)$ por Rol** | Consultas a BD por cada request | El middleware de rate limiting (`slowapi`) decodifica el rol del usuario directamente desde el payload del JWT sin tocar PostgreSQL, aplicando cuotas diferenciadas (10/min `user`, 30/min `revisor`, 1000/min `admin`) con impacto despreciable en la latencia. |
| **Tests de Integración con PostgreSQL** | Pruebas exclusivas en SQLite | SQLite en memoria ignora ciertas restricciones relacionales, tipos UUID nativos y comportamientos de concurrencia. SAPI mantiene una suite dual: 259 pruebas rápidas en SQLite + suite de integración contra un PostgreSQL real (`test_documents_pg.py`). |

---

## 🚀 Capacidades Principales

*   **Clasificación Automática Inteligente:** Identificación instantánea entre *Factura de Proveedor* y *Contrato Simple* con cálculo de índice de confianza ($c \in [0, 1]$).
*   **Extracción Estructurada de Entidades (7 campos por tipo):**
    *   *Facturas:* Nº Factura, Fecha Emisión, Fecha Vencimiento, Proveedor, NIF/CIF, Importe Total, Importe IVA.
    *   *Contratos:* Partes Involucradas, Fecha Firma, Fecha Inicio, Fecha Fin, Objeto, Valor Monetario, Cláusulas Clave.
*   **Resúmenes Ejecutivos:** Generación contextual de síntesis operativas ($\le$ 500 caracteres) generadas por IA.
*   **Estación Human-in-the-Loop (HIL):** Interfaz visual React que resalta la confianza por semáforo de colores (Verde $\ge 0.9$, Amarillo $\ge 0.7$, Rojo $< 0.7$) y permite a revisores corregir y auditar los datos antes del procesamiento final.
*   **Manejo de Fallos y Reintento Manual:** Capacidad de reencolar documentos en estado `ERROR` o `REVIEW_NEEDED` directamente desde la interfaz.
*   **Exportación Masiva (CSV / Excel):** Generación de reportes tabulares de campos extraídos con filtros dinámicos por estado y rango de fechas.
*   **Almacenamiento Conectable:** Soporte para Object Storage local desacoplado o buckets AWS S3 con URLs prefirmadas seguras.

---

## ⚙️ Arquitectura del Sistema (8 Contenedores)

```mermaid
flowchart TD
    subgraph Edge ["Borde & Reverse Proxy"]
        Client["Browser Web (React 18 + Vite)"]
        Nginx["Nginx Reverse Proxy (:80 / :443 TLS 1.3)"]
    end

    subgraph Core ["Capa de API & Negocio"]
        API["FastAPI Backend (:8000)"]
        CRUD["Repository Pattern (app/crud/)"]
        Audit["Audit Logger (audit_logs)"]
    end

    subgraph Async ["Colas & Procesamiento Asíncrono"]
        Redis[("Redis 7 (Broker & Result Backend & Cache)")]
        AIWorker["Celery Worker: ai_processing (Concurrency=2)"]
        NotifWorker["Celery Worker: notifications (Concurrency=2)"]
        CeleryBeat["Celery Beat (Healthchecks & Tareas Programadas)"]
    end

    subgraph Data ["Persistencia & Almacenamiento"]
        Postgres[("PostgreSQL 15 (SQLAlchemy 2.0 + Alembic)")]
        Storage["Storage Service (Local FS / AWS S3)"]
    end

    subgraph Monitoring ["Observabilidad & Telemetría"]
        Prometheus["Prometheus (:9090)"]
        Grafana["Grafana (:3001)"]
        Flower["Flower (:5555)"]
    end

    Client -->|HTTPS :443| Nginx
    Nginx -->|Proxy /| Client
    Nginx -->|Proxy /api/v1| API
    
    API --> CRUD
    CRUD --> Postgres
    CRUD --> Audit
    Audit --> Postgres
    API -->|Caché DocumentTypes| Redis
    API -->|Encolar Tareas| Redis
    API -->|Upload Binarios| Storage
    
    Redis -->|Consumir Tarea| AIWorker
    Redis -->|Consumir Notificación| NotifWorker
    
    AIWorker -->|Descargar Archivo| Storage
    AIWorker -->|Extracción & Circuit Breaker| Gemini["Google Gemini API (gemini-2.5-flash)"]
    AIWorker -->|Persistir Resultados| Postgres
    
    Prometheus -->|Scrape Metrics| API
    Grafana -->|Query Metrics| Prometheus
    Flower -->|Monitor Queues| Redis
```

---

## 🛡️ Matriz de Seguridad, Privacidad y Gobernanza

| Dimensión | Implementación en SAPI | Estándar de la Industria |
| :--- | :--- | :--- |
| **Cifrado en Tránsito** | Nginx configurado con TLS 1.2 y TLS 1.3, forzando HTTPS con redirección 301. Ciphers modernos `HIGH:!aNULL:!MD5`. | OWASP / A+ SSL Labs |
| **Autenticación** | JWT con algoritmo HS256, expiración estricta y refresh tokens seguros en cookie `HttpOnly`. | RFC 7519 / NIST 800-63B |
| **Control de Acceso (RBAC)** | Roles definidos (`admin`, `document_reviewer`, `user`). Validación de permisos en cada endpoint mediante dependencias FastAPI (`deps.py`). | Mínimo Privilegio (PoLP) |
| **Auditoría & Trazabilidad** | Tabla `audit_logs` que registra de forma inmutable cada subida, modificación manual HIL, borrado o login con IP y User-Agent. | SOC 2 / ISO 27001 |
| **Cumplimiento GDPR** | Endpoints de portabilidad de datos (`GET /api/v1/users/me/export`) y derecho al olvido / anonimización (`DELETE /api/v1/users/me/anonymize`). | GDPR Art. 17 y Art. 20 |
| **Protección contra DoS** | Rate limiting por IP y rol mediante `slowapi` con límites diferenciados. Restricción de payload a 15 MB. | OWASP API Security Top 10 |
| **Aislamiento de Archivos** | Los binarios cargados se sirven a través del header interno de Nginx `X-Accel-Redirect`, impidiendo el acceso directo sin token. | Zero Trust Storage Access |

---

## 🛠️ Stack Tecnológico

### Backend
*   **Runtime & Framework:** Python 3.13+ | FastAPI 0.115+
*   **ORM & Migraciones:** SQLAlchemy 2.0 (tipado estricto) | Alembic
*   **Base de Datos:** PostgreSQL 15
*   **Broker & Caché:** Redis 7 | Celery 5.4+
*   **Inteligencia Artificial:** SDK oficial unificado `google-genai` (Google Gemini 2.5 Flash)
*   **Rate Limiting & Seguridad:** `slowapi` | `passlib` con `bcrypt` | `python-jose`

### Frontend
*   **Framework & Lenguaje:** React 18+ | TypeScript 5+
*   **Herramientas de Build:** Vite
*   **Estilos & Diseño:** Tailwind CSS (diseño responsivo)
*   **Gestión de Estado & Caché Server:** TanStack React Query + Zustand
*   **Testing:** Vitest + React Testing Library

### Infraestructura & DevOps
*   **Contenedores:** Docker & Docker Compose (8 microservicios orquestados)
*   **Proxy Inverso & Gateway:** Nginx (TLS 1.3, Gzip, X-Accel-Redirect)
*   **Monitoreo & SRE:** Prometheus | Grafana Dashboards | Flower
*   **Pruebas de Carga:** Locust (`locustfile.py` para 50+ usuarios concurrentes)

---

## 📦 Instalación y Puesta en Marcha (Local / Docker)

### Prerrequisitos
*   [Docker Engine](https://docs.docker.com/get-docker/) $\ge 24.0$ y Docker Compose $\ge v2$.
*   API Key de Google Gemini (obtenible gratuitamente en [Google AI Studio](https://aistudio.google.com/)).

### 1. Clonar el Repositorio
```bash
git clone <url-del-repositorio>
cd SAPI
```

### 2. Configurar Variables de Entorno
Copia el archivo de ejemplo y configura tu `GEMINI_API_KEY`:
```bash
cp sapi_backend/.env.example sapi_backend/.env
```
*(Edita `sapi_backend/.env` e introduce tu clave de Google Gemini).*

### 3. Construir y Desplegar el Stack Completo
```bash
# Levanta los 8 contenedores en segundo plano
docker compose up --build -d
```

Para incluir la suite de observabilidad (Prometheus, Grafana y Flower):
```bash
docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up -d
```

### 4. Verificar Estado de los Servicios
```bash
docker compose ps
```

### 🌐 Puntos de Acceso
*   **Frontend (Panel Web):** [https://localhost](https://localhost) o [http://localhost](http://localhost) (redirige automáticamente a HTTPS)
*   **API REST Documentación Interactiva (Swagger UI):** [http://localhost:8000/docs](http://localhost:8000/docs)
*   **Grafana Dashboards:** [http://localhost:3001](http://localhost:3001) *(admin / admin)*
*   **Prometheus Metadatos:** [http://localhost:9090](http://localhost:9090)
*   **Flower (Monitor Celery):** [http://localhost:5555](http://localhost:5555)

---

## 🧪 Batería de Pruebas Automatizadas

SAPI cuenta con una cobertura de pruebas exhaustiva superior al 99%:

### Backend (Pytest — 259 tests, 99.93% cobertura)
```bash
cd sapi_backend
python -m venv .venv && source .venv/bin/activate  # o .venv\Scripts\Activate en Windows
pip install -r requirements.txt
pytest --cov=app --cov-report=term-missing
```

### Frontend (Vitest — 49 tests)
```bash
cd sapi_frontend
npm install
npm test             # Modo interactivo
npm run test:coverage # Reporte de cobertura
```

### Pruebas de Integración con PostgreSQL Real
```bash
cd sapi_backend
pytest tests/integration/test_documents_pg.py --integration
```

### Pruebas de Carga y Concurrencia (Locust)
```bash
pip install locust
locust --headless -u 50 -r 5 --run-time 60s \
  --host http://localhost:8000/api/v1 -f sapi_backend/locustfile.py
```

---

## 📖 Flujo de Operación (End-to-End)

```
[1. Login] ────────► [2. Carga Documento] ────► [3. Procesamiento Asíncrono]
(Roles: Admin,        (PDF, PNG, JPEG          (Worker Celery + Circuit Breaker
Revisor, User)         hasta 10 MB)             Google Gemini 2.5 Flash)
                                                          │
                                                          ▼
[6. Exportación] ◄─── [5. Aprobación HIL] ◄─── [4. Semáforo de Confianza]
(CSV / XLSX con       (Revisor edita y          (Verde >= 0.9, Amarillo >= 0.7,
filtros de fecha)      confirma en pantalla)     Rojo < 0.7 -> REVIEW_NEEDED)
```

1.  **Ingreso y Control de Acceso:** Inicia sesión con credenciales de usuario o revisor.
2.  **Carga de Documento:** Arrastra una factura o contrato en PDF o imagen. El sistema valida el MIME type, el tamaño ($\le 10\text{ MB}$) y emite un `202 Accepted` de inmediato.
3.  **Procesamiento Desacoplado:** Celery descarga el archivo, consulta Gemini a través del Circuit Breaker, clasifica el tipo de documento y extrae las 7 entidades requeridas.
4.  **Evaluación de Confianza:** Si la confianza es $\ge 70\%$, pasa a `PROCESSED`; de lo contrario, se marca como `REVIEW_NEEDED`.
5.  **Revisión Humana (HIL):** El revisor examina el PDF original en paralelo a los campos extraídos, ajusta cualquier discrepancia y guarda los cambios (registrándose en `AuditLog`).
6.  **Exportación y Reintento:** Descarga masiva de datos estructurados en formato CSV o Excel, o reencolado con un clic de documentos con error.

---

## 📂 Estructura del Repositorio

```text
SAPI/
├── sapi_backend/                       # Microservicio Backend (FastAPI)
│   ├── app/
│   │   ├── api/v1/                     # Controladores HTTP y Endpoints REST
│   │   │   ├── endpoints/              # Auth, Documents, Users, GDPR
│   │   │   └── deps.py                 # Inyección de dependencias y RBAC
│   │   ├── core/                       # Configuración, JWT, Rate Limiting, Audit
│   │   ├── crud/                       # Repository Pattern (crud_document, crud_extracted_data)
│   │   ├── db/                         # SQLAlchemy declarative base, session y modelos
│   │   ├── schemas/                    # Contratos de datos tipados Pydantic
│   │   ├── services/                   # AI Service (Circuit Breaker), Storage, Cache, Notif
│   │   └── tasks/                      # Tareas Celery (document_processing, notify, beat)
│   ├── tests/                          # 259 pruebas unitarias y de integración
│   ├── Dockerfile                      # Imagen multi-stage Python 3.13
│   └── requirements.txt                # Dependencias fijadas
├── sapi_frontend/                      # Cliente Web SPA (React 18 + TypeScript)
│   ├── src/
│   │   ├── api/                        # Capa de cliente Axios con interceptores
│   │   ├── components/                 # Componentes de UI (Navbar, Badges, Modales)
│   │   ├── hooks/                      # Custom hooks (useDocumentList, useDocumentDetail)
│   │   ├── pages/                      # Dashboard, DocumentDetail, Login
│   │   └── types/                      # Definiciones de tipos TypeScript
│   ├── Dockerfile                      # Build y servicio Nginx optimizado
│   └── package.json                    # Dependencias y scripts de prueba Vitest
├── nginx/                              # Configuración Gateway (TLS 1.3, proxy_pass, security)
├── monitoring/                         # Configuración Prometheus, Grafana y Alertas
├── backups/                            # Scripts de respaldo automatizado PostgreSQL
├── docker-compose.yml                  # Orquestador principal (8 contenedores)
├── docker-compose.monitoring.yml       # Overlay de observabilidad
└── README.md                           # Documentación técnica principal
```

---

## 📄 Licencia y Autores

Proyecto desarrollado bajo los más exigentes estándares de arquitectura de software, inteligencia artificial aplicada y observabilidad para entornos cloud-native corporativos.
