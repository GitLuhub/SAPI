import { useParams, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { documentsApi } from '@/api';
import { useAuthStore } from '@/contexts/auth-context';
import {
  ArrowLeft,
  Save,
  Download,
  Loader2,
  CheckCircle,
  AlertCircle,
  RefreshCw,
  Keyboard,
} from 'lucide-react';
import { useState, useEffect, useRef, useCallback } from 'react';
import toast from 'react-hot-toast';
import PdfViewer from '@/components/ui/PdfViewer';

// ─── Umbral de confianza baja que activa la navegación por teclado ─────────────
const LOW_CONFIDENCE_THRESHOLD = 0.7;

export default function DocumentDetailPage() {
  const { documentId } = useParams<{ documentId: string }>();
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);

  const [editedFields, setEditedFields] = useState<Record<string, string>>({});

  // Refs para enfocar campos de baja confianza con Alt+N / Alt+P
  const fieldRefs = useRef<Record<string, HTMLInputElement | null>>({});

  const { data: document, isLoading, error } = useQuery({
    queryKey: ['document', documentId],
    queryFn: () => documentsApi.getDocumentData(documentId!),
    enabled: !!documentId,
  });

  const updateMutation = useMutation({
    mutationFn: (updates: { field_name: string; new_value: string }[]) =>
      documentsApi.updateDocumentData(documentId!, updates),
    onSuccess: () => {
      toast.success('Datos actualizados correctamente');
      queryClient.invalidateQueries({ queryKey: ['document', documentId] });
      setEditedFields({});
    },
    onError: (error: any) => {
      toast.error(error.response?.data?.detail || 'Error al actualizar');
    },
  });

  const handleFieldChange = (fieldName: string, value: string) => {
    setEditedFields((prev) => ({ ...prev, [fieldName]: value }));
  };

  const handleSave = useCallback(() => {
    const updates = Object.entries(editedFields).map(([field_name, new_value]) => ({
      field_name,
      new_value,
    }));
    if (updates.length > 0) {
      updateMutation.mutate(updates);
    }
  }, [editedFields, updateMutation]);

  const reprocessMutation = useMutation({
    mutationFn: () => documentsApi.reprocessDocument(documentId!),
    onSuccess: () => {
      toast.success('Documento reencolado para reprocesamiento');
      queryClient.invalidateQueries({ queryKey: ['document', documentId] });
    },
    onError: (error: any) => {
      toast.error(error.response?.data?.detail || 'Error al reencolar el documento');
    },
  });

  const handleDownload = () => {
    if (document) {
      documentsApi.downloadDocument(document.id, document.original_filename);
    }
  };

  // ─── Navegación a campos de baja confianza ──────────────────────────────────

  /** Devuelve los field_name de campos con confianza baja, en orden de aparición. */
  const getLowConfidenceFieldNames = useCallback((): string[] => {
    if (!document?.extracted_fields) return [];
    return document.extracted_fields
      .filter((f) => {
        const v = parseFloat(f.ai_confidence ?? '1');
        return !isNaN(v) && v < LOW_CONFIDENCE_THRESHOLD;
      })
      .map((f) => f.field_name);
  }, [document]);

  /**
   * Mueve el foco al campo dudoso siguiente (+1) o anterior (-1)
   * relativo al campo actualmente enfocado.
   */
  const focusAdjacentLowConfidenceField = useCallback(
    (direction: 1 | -1) => {
      const lowFields = getLowConfidenceFieldNames();
      if (lowFields.length === 0) {
        toast('No hay campos con baja confianza', { icon: '✅' });
        return;
      }

      const activeFieldName = Object.entries(fieldRefs.current).find(
        ([, ref]) => ref === window.document.activeElement
      )?.[0];

      const currentIndex = activeFieldName ? lowFields.indexOf(activeFieldName) : -1;
      const nextIndex =
        direction === 1
          ? (currentIndex + 1) % lowFields.length
          : (currentIndex - 1 + lowFields.length) % lowFields.length;

      const nextFieldName = lowFields[nextIndex];
      fieldRefs.current[nextFieldName]?.focus();
    },
    [getLowConfidenceFieldNames]
  );

  // ─── Listener global de teclado ─────────────────────────────────────────────

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement;

      // Ctrl+Enter / Cmd+Enter → Guardar
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        handleSave();
        return;
      }

      // Alt+N o Alt+J → Siguiente campo dudoso
      if (e.altKey && (e.key === 'n' || e.key === 'N' || e.key === 'j' || e.key === 'J')) {
        e.preventDefault();
        focusAdjacentLowConfidenceField(1);
        return;
      }

      // Alt+P o Alt+K → Campo dudoso anterior
      if (e.altKey && (e.key === 'p' || e.key === 'P' || e.key === 'k' || e.key === 'K')) {
        e.preventDefault();
        focusAdjacentLowConfidenceField(-1);
        return;
      }

      // Escape → Descartar edición y desenfocar campo activo
      if (e.key === 'Escape' && target instanceof HTMLInputElement) {
        e.preventDefault();
        // Revertir el campo al valor original antes de editar
        const fieldName = Object.entries(fieldRefs.current).find(
          ([, ref]) => ref === target
        )?.[0];
        if (fieldName) {
          setEditedFields((prev) => {
            const next = { ...prev };
            delete next[fieldName];
            return next;
          });
        }
        target.blur();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [handleSave, focusAdjacentLowConfidenceField]);

  // ─── Renderizado ─────────────────────────────────────────────────────────────

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-secondary-50">
        <Loader2 className="w-8 h-8 animate-spin text-primary-600" />
      </div>
    );
  }

  if (error || !document) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-secondary-50">
        <div className="text-center">
          <AlertCircle className="w-12 h-12 text-danger mx-auto mb-4" />
          <h2 className="text-xl font-semibold text-secondary-900 mb-2">Error al cargar el documento</h2>
          <Link to="/" className="text-primary-600 hover:underline">
            Volver al dashboard
          </Link>
        </div>
      </div>
    );
  }

  const getConfidenceColor = (confidence?: string) => {
    if (!confidence) return 'text-secondary-500';
    const value = parseFloat(confidence);
    if (value >= 0.9) return 'text-success';
    if (value >= 0.7) return 'text-warning';
    return 'text-danger';
  };

  const hasLowConfidenceFields =
    document.extracted_fields.some((f) => {
      const v = parseFloat(f.ai_confidence ?? '1');
      return !isNaN(v) && v < LOW_CONFIDENCE_THRESHOLD;
    });

  return (
    <div className="min-h-screen bg-secondary-50">
      <header className="bg-white shadow-sm border-b border-secondary-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center gap-4">
            <Link
              to="/"
              className="flex items-center gap-2 text-secondary-600 hover:text-secondary-900"
            >
              <ArrowLeft className="w-5 h-5" />
              Volver a Documentos
            </Link>
            <span className="text-secondary-300">|</span>
            <h1 className="text-lg font-semibold text-secondary-900 truncate max-w-md">
              {document.original_filename}
            </h1>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          <div className="bg-white rounded-xl shadow-sm p-6">
            <h2 className="text-lg font-semibold text-secondary-900 mb-4">
              Documento Original
            </h2>
            <PdfViewer documentId={documentId!} mimeType={document.mime_type || ''} />
          </div>

          <div className="bg-white rounded-xl shadow-sm p-6">
            <div className="flex justify-between items-center mb-4">
              <h2 className="text-lg font-semibold text-secondary-900">
                Datos Extraídos
              </h2>
              {document.document_type && (
                <span className="px-3 py-1 bg-primary-100 text-primary-700 rounded-full text-sm font-medium">
                  {document.document_type.name}
                </span>
              )}
            </div>

            {/* ── Leyenda de atajos de teclado ── */}
            <div
              role="note"
              aria-label="Atajos de teclado disponibles"
              data-testid="keyboard-shortcuts-legend"
              className="mb-4 p-3 bg-secondary-50 border border-secondary-200 rounded-lg text-xs text-secondary-600 flex flex-wrap gap-x-4 gap-y-1 items-center"
            >
              <span className="flex items-center gap-1 font-medium text-secondary-700">
                <Keyboard className="w-3 h-3" aria-hidden="true" />
                Atajos:
              </span>
              <span>
                <kbd className="px-1 py-0.5 bg-white border border-secondary-300 rounded text-xs">
                  Ctrl+Enter
                </kbd>{' '}
                Guardar
              </span>
              {hasLowConfidenceFields && (
                <>
                  <span>
                    <kbd className="px-1 py-0.5 bg-white border border-secondary-300 rounded text-xs">
                      Alt+N
                    </kbd>{' '}
                    Siguiente alerta
                  </span>
                  <span>
                    <kbd className="px-1 py-0.5 bg-white border border-secondary-300 rounded text-xs">
                      Alt+P
                    </kbd>{' '}
                    Alerta anterior
                  </span>
                </>
              )}
              <span>
                <kbd className="px-1 py-0.5 bg-white border border-secondary-300 rounded text-xs">
                  Esc
                </kbd>{' '}
                Descartar campo
              </span>
            </div>

            {document.classification_confidence && (
              <div className="mb-6 p-4 bg-secondary-50 rounded-lg">
                <div className="flex justify-between items-center mb-2">
                  <span className="text-sm text-secondary-600">Confianza de Clasificación</span>
                  <span className={`font-semibold ${getConfidenceColor(document.classification_confidence)}`}>
                    {(parseFloat(document.classification_confidence) * 100).toFixed(0)}%
                  </span>
                </div>
                <div className="w-full bg-secondary-200 rounded-full h-2">
                  <div
                    className={`h-2 rounded-full ${
                      parseFloat(document.classification_confidence) >= 0.9
                        ? 'bg-success'
                        : parseFloat(document.classification_confidence) >= 0.7
                        ? 'bg-warning'
                        : 'bg-danger'
                    }`}
                    style={{ width: `${parseFloat(document.classification_confidence) * 100}%` }}
                  />
                </div>
              </div>
            )}

            {document.executive_summary && (
              <div className="mb-6 p-4 bg-info/10 rounded-lg border border-info/20">
                <h3 className="font-semibold text-secondary-900 mb-2">Resumen Ejecutivo</h3>
                <p className="text-secondary-600 text-sm">{document.executive_summary}</p>
              </div>
            )}

            <div className="space-y-4">
              <h3 className="font-semibold text-secondary-900">Campos Extraídos</h3>
              {document.extracted_fields.map((field) => {
                const confidence = field.ai_confidence;
                const hasChanges = editedFields[field.field_name] !== undefined;
                const isLowConfidence =
                  confidence !== undefined &&
                  parseFloat(confidence) < LOW_CONFIDENCE_THRESHOLD;

                return (
                  <div key={field.field_name} className="p-3 bg-secondary-50 rounded-lg">
                    <div className="flex justify-between items-start mb-1">
                      <label
                        htmlFor={`field-${field.field_name}`}
                        className="text-sm font-medium text-secondary-700"
                      >
                        {field.field_label || field.field_name}
                        {isLowConfidence && (
                          <span
                            aria-label="Confianza baja — requiere revisión"
                            title="Confianza baja — requiere revisión"
                            className="ml-1 text-danger"
                          >
                            ⚠
                          </span>
                        )}
                      </label>
                      {confidence && (
                        <span className={`text-xs ${getConfidenceColor(confidence)}`}>
                          IA: {confidence}
                        </span>
                      )}
                    </div>
                    <input
                      id={`field-${field.field_name}`}
                      ref={(el) => { fieldRefs.current[field.field_name] = el; }}
                      type="text"
                      value={hasChanges ? editedFields[field.field_name] : field.final_value}
                      onChange={(e) => handleFieldChange(field.field_name, e.target.value)}
                      aria-label={field.field_label || field.field_name}
                      aria-invalid={isLowConfidence}
                      className={`w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-primary-500 font-medium text-secondary-900 ${
                        hasChanges
                          ? 'border-warning bg-warning/5'
                          : field.is_corrected
                          ? 'border-success bg-success/5'
                          : isLowConfidence
                          ? 'border-amber-400 bg-amber-50/50'
                          : 'border-secondary-300 bg-white'
                      }`}
                    />
                    {field.is_corrected && (
                      <div className="flex items-center gap-1 mt-1 text-xs text-success">
                        <CheckCircle className="w-3 h-3" />
                        Corregido manualmente
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {document.extracted_fields.length === 0 && (
              <div className="text-center py-8 text-secondary-500">
                <Loader2 className="w-8 h-8 mx-auto mb-2 animate-spin" />
                <p>Procesando documento...</p>
              </div>
            )}

            <div className="flex gap-4 mt-6 pt-6 border-t border-secondary-200">
              <button
                onClick={handleSave}
                disabled={Object.keys(editedFields).length === 0 || updateMutation.isPending}
                title="Guardar cambios (Ctrl+Enter)"
                className="flex-1 flex items-center justify-center gap-2 px-4 py-3 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {updateMutation.isPending ? (
                  <Loader2 className="w-5 h-5 animate-spin" />
                ) : (
                  <Save className="w-5 h-5" />
                )}
                Guardar Cambios
              </button>
              {(document.status === 'ERROR' || document.status === 'REVIEW_NEEDED') && (
                <button
                  onClick={() => reprocessMutation.mutate()}
                  disabled={reprocessMutation.isPending}
                  className="flex items-center justify-center gap-2 px-4 py-3 border border-warning text-warning rounded-lg hover:bg-warning/10 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {reprocessMutation.isPending ? (
                    <Loader2 className="w-5 h-5 animate-spin" />
                  ) : (
                    <RefreshCw className="w-5 h-5" />
                  )}
                  Reintentar
                </button>
              )}
              <button
                onClick={handleDownload}
                className="flex items-center justify-center gap-2 px-4 py-3 border border-secondary-300 text-secondary-700 rounded-lg hover:bg-secondary-50"
              >
                <Download className="w-5 h-5" />
                Descargar
              </button>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
