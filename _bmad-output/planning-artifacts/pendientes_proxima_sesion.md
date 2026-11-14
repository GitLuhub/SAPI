# Hoja de Ruta y Tareas Pendientes — Próxima Sesión

**Proyecto:** SAPI (Sistema de Automatización y Procesamiento Documental Inteligente)  
**Fecha de Emisión:** 14 de Noviembre de 2026  
**Equipo Responsable:** BMAD Software Engineering Collective (Mary, John, Sally, Winston, Amelia, Murat)  
**Ubicación Central:** `_bmad-output/planning-artifacts/pendientes_proxima_sesion.md`  
**Estado:** Priorizado para Inicio Inmediato en la Siguiente Sesión  

---

## 1. Contexto de Entrada para la Próxima Sesión

En la sesión del 14/11/2026 se completaron los siguientes hitos:
*   ✅ **Auditoría Técnica Integral:** [auditoria_tecnica_sapi.md](file:///z:/proyectos/SAPI/_bmad-output/planning-artifacts/auditoria_tecnica_sapi.md) calificando a SAPI con >95% en estándares profesionales de la industria.
*   ✅ **Plan de Fase 7:** [plan_fase_7_sapi.md](file:///z:/proyectos/SAPI/_bmad-output/planning-artifacts/plan_fase_7_sapi.md).
*   ✅ **Sprint Q:** Renovación completa de [README.md](file:///z:/proyectos/SAPI/README.md) con badges, decisiones de ingeniería y matriz de seguridad.
*   ✅ **Sprint P (Historia P2):** Script [seed_demo.py](file:///z:/proyectos/SAPI/sapi_backend/scripts/seed_demo.py) con 3 usuarios y 7 documentos representativos, integrado en [create_initial_data.py](file:///z:/proyectos/SAPI/sapi_backend/scripts/create_initial_data.py) con tests de idempotencia.
*   ✅ **Sprint R:** Dataset [ground_truth.json](file:///z:/proyectos/SAPI/sapi_backend/evaluation/ground_truth.json), motor de benchmark [evaluate_extraction.py](file:///z:/proyectos/SAPI/sapi_backend/scripts/evaluate_extraction.py) y reporte generado en [benchmark_gemini_sapi.json](file:///z:/proyectos/SAPI/_bmad-output/planning-artifacts/benchmark_gemini_sapi.json).
*   ✅ **Suite de Tests:** 263 tests de backend pasando al 100% en verde con `bcrypt==4.0.1` y soporte dual SQLite / PostgreSQL en `session.py`.
*   ✅ **Control de Versiones:** 3 commits atómicos confirmados por el usuario (`8b2c1c8`, `3e6cfa5`, `57b8b14`).

---

## 2. Tareas Prioritarias para Iniciar la Próxima Sesión

Conforme a la instrucción explícita del usuario, la próxima sesión **debe arrancar directamente por cubrir las brechas menores y puntos de atención** identificados en la auditoría:

```mermaid
flowchart TD
    Start["Inicio de la Próxima Sesión"] --> T1["Tarea 1: Tareas Periódicas en Celery Beat"]
    Start --> T2["Tarea 2: Atajos de Teclado y A11y en Frontend HIL"]
    T1 --> T3["Tarea 3: Decisión / Conector de Object Storage (GCS)"]
    T2 --> T3
    T3 --> T4["Tarea 4: Fase 7 Operacional (P1 VPS & P3 Video Demo)"]
```

---

### 📌 Tarea 1: Implementar Tareas Periódicas en Celery Beat (Prioridad: ALTA)

*   **Problema Actual:** El contenedor `celery_beat` está corriendo en `docker-compose.yml`, pero `celery_app.conf.beat_schedule` está vacío en `app/tasks/celery_app.py`.
*   **Acciones a Ejecutar:**
    1.  Crear módulo de tareas de mantenimiento en `sapi_backend/app/tasks/maintenance_tasks.py`:
        *   `reconcile_stuck_documents_task`: Cada 30 minutos busca documentos en estado `PROCESSING` con más de 15 minutos de antigüedad y los transiciona a `ERROR` con mensaje descriptivo (`"Tiempo límite de procesamiento excedido. Documento desbloqueado para reintento"`).
        *   `cleanup_orphan_temp_files_task`: Cada 24 horas purga archivos huérfanos o temporales no referenciados en la base de datos dentro de `uploads/`.
    2.  Registrar el cronograma en `sapi_backend/app/tasks/celery_app.py` mediante `celery_app.conf.beat_schedule`.
    3.  Añadir pruebas unitarias correspondientes en `sapi_backend/tests/tasks/test_maintenance_tasks.py`.

---

### 📌 Tarea 2: Ergonomía y Atajos de Teclado en Human-in-the-Loop (Prioridad: ALTA)

*   **Problema Actual:** [DocumentDetail.tsx](file:///z:/proyectos/SAPI/sapi_frontend/src/pages/DocumentDetail.tsx) obliga a los revisores a utilizar el ratón para seleccionar campos y confirmar cambios, generando fricción para revisores de alto volumen.
*   **Acciones a Ejecutar:**
    1.  Añadir un hook o event listener global de teclado en `DocumentDetail.tsx`:
        *   `Ctrl + Enter` (o `Cmd + Enter` en macOS): Disparar la mutación de guardado de cambios inmediatamente.
        *   `Alt + N` / `Alt + J`: Saltar el foco (`ref.focus()`) directamente al siguiente campo que tenga confianza baja o media ($< 0.70$ o $< 0.90$).
        *   `Alt + P` / `Alt + K`: Saltar al campo dudoso anterior.
        *   `Escape`: Descartar cambios no guardados o desenfocar el campo activo.
    2.  Añadir leyenda visual accesible en la cabecera del formulario indicando los atajos disponibles (`Ctrl+Enter para guardar`, `Alt+N siguiente alerta`).
    3.  Actualizar la suite de pruebas de Vitest en `sapi_frontend/src/pages/DocumentDetail.test.tsx` verificando los atajos de teclado.

---

### 📌 Tarea 3: Formalización del Conector de Object Storage (Prioridad: MEDIA)

*   **Problema Actual:** Actualmente se soporta `LOCAL` y `AWS_S3` en [storage_service.py](file:///z:/proyectos/SAPI/sapi_backend/app/services/storage_service.py).
*   **Acciones a Ejecutar:**
    1.  Evaluar con el usuario si la organización requiere soporte específico de Google Cloud Storage (GCS) o Azure Blob.
    2.  Si aplica, implementar el adaptador `GoogleCloudStorageService` con credenciales de cuenta de servicio.
    3.  Si no aplica, documentar formalmente la decisión en `docs/architecture/storage-decision.md` justificando que el soporte dual Local + S3 cubre el 100% de los entornos operativos del cliente.

---

### 📌 Tarea 4: Elementos Operacionales de la Fase 7 (Prioridad: MEDIA-BAJA)

*   **Acciones a Ejecutar:**
    1.  **P1 (Despliegue VPS):** Si se dispone de credenciales de servidor en la nube (Hetzner, DigitalOcean o AWS), ejecutar el despliegue con SSL Let's Encrypt y certbot.
    2.  **P3 (GIF Demo para README):** Grabar o maquetar el screencast de 60-90 segundos y enlazarlo en la cabecera de [README.md](file:///z:/proyectos/SAPI/README.md).

---

## 3. Protocolo de Inicio para la Próxima Sesión

Cualquier agente BMAD o desarrollador que inicie la próxima sesión debe:
1.  Leer este archivo: `_bmad-output/planning-artifacts/pendientes_proxima_sesion.md`.
2.  Consultar la memoria persistente en `_bmad-output/party-mode/memories/installed/.memlog.md`.
3.  Verificar que los 263 tests iniciales estén en verde ejecutando:
    ```bash
    cd sapi_backend && pytest -o addopts="" tests/
    ```
4.  Comenzar de inmediato por la **Tarea 1 (Celery Beat)** y la **Tarea 2 (Atajos HIL)**.
