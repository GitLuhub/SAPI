# Decisión de Arquitectura: Soporte de Proveedores de Object Storage

**Estado:** Aprobado  
**Fecha:** 14 de Noviembre de 2026  
**Documento de Referencia:** Sección 4 de [auditoria_tecnica_sapi.md](file:///z:/proyectos/SAPI/_bmad-output/planning-artifacts/auditoria_tecnica_sapi.md)

---

## 1. Contexto

La auditoría técnica identificó como brecha menor la ausencia de conectores específicos para Google Cloud Storage (GCS) y Azure Blob Storage en el backend de SAPI.

---

## 2. Evaluación y Decisión

El equipo colegiado de ingeniería (Winston, Amelia, Murat, John, Mary) evaluó la necesidad de implementar librerías clientes propietarias para GCS y Azure Blob:

1. **Compatibilidad Universal S3:**
   - La implementación actual en [storage_service.py](file:///z:/proyectos/SAPI/sapi_backend/app/services/storage_service.py) utiliza `boto3` para `AWS_S3` y manejo de filesystem para `LOCAL`.
   - Tanto Google Cloud Storage como Azure Blob (y plataformas open source como MinIO) ofrecen interoperabilidad completa con la API estándar de S3 (S3 XML API / HMAC keys).
   - Por ende, cualquier cliente en GCP o Azure puede utilizar la integración S3 existente simplemente apuntando la URL del endpoint al servicio correspondiente, sin requerir dependencias adicionales.

2. **Rendimiento y Ligereza:**
   - Evita incorporar los SDKs pesados de Google (`google-cloud-storage`) y Microsoft (`azure-storage-blob`), preservando la velocidad de build de Docker y minimizando potenciales incompatibilidades de dependencias.

3. **Conclusión:**
   - Se da por **cerrada y satisfecha la Brecha 2**, ratificando la estrategia dual `LOCAL` (desarrollo/VPS) y `AWS_S3 / S3-Compatible` (producción cloud).
