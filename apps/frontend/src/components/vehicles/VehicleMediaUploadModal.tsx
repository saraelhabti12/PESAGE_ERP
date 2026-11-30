import React, { useState, useRef } from 'react';
import { api } from '@/lib/api';
import { useNotification } from '@/context/NotificationContext';
import { Modal } from '@/components/ui/Modal';
import { PHOTO_ANGLE_CATEGORIES, VehicleMediaType } from '@/types/vehicles';
import {
  Upload,
  Image as ImageIcon,
  Video,
  X,
  Layers,
  AlertCircle,
  Loader2,
  FileVideo,
  CheckCircle2,
  ChevronUp,
  ChevronDown,
} from 'lucide-react';

interface StagedFileItem {
  id: string;
  file: File;
  previewUrl: string;
  mediaType: VehicleMediaType;
  category: string;
  caption: string;
  is360: boolean;
  sequenceOrder: number;
  sizeFormatted: string;
}

interface VehicleMediaUploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  vehicleId: number;
  vehicleName?: string;
  onSuccess: () => void;
}

export const VehicleMediaUploadModal: React.FC<VehicleMediaUploadModalProps> = ({
  isOpen,
  onClose,
  vehicleId,
  vehicleName = 'Véhicule',
  onSuccess,
}) => {
  const { showSuccess, showError } = useNotification();
  const [activeTab, setActiveTab] = useState<'PHOTOS' | '360' | 'VIDEO'>('PHOTOS');
  const [stagedFiles, setStagedFiles] = useState<StagedFileItem[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<{ current: number; total: number } | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024 * 1024) {
      return `${(bytes / 1024).toFixed(0)} Ko`;
    }
    return `${(bytes / (1024 * 1024)).toFixed(1)} Mo`;
  };

  const handleFilesSelected = (files: FileList | null) => {
    if (!files || files.length === 0) return;

    const newItems: StagedFileItem[] = [];

    Array.from(files).forEach((file, idx) => {
      const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase();
      const isVideo = file.type.startsWith('video/') || ['.mp4', '.webm', '.mov'].includes(ext);

      // Validation
      if (isVideo) {
        if (file.size > 100 * 1024 * 1024) {
          showError(`La vidéo "${file.name}" dépasse la limite autorisée de 100 Mo.`);
          return;
        }
        if (!['.mp4', '.webm', '.mov'].includes(ext)) {
          showError(`Format vidéo non pris en charge pour "${file.name}". Utilisez MP4 ou WebM.`);
          return;
        }
      } else {
        if (file.size > 15 * 1024 * 1024) {
          showError(`La photo "${file.name}" dépasse la taille maximale de 15 Mo.`);
          return;
        }
        if (!['.jpg', '.jpeg', '.png', '.webp', '.avif'].includes(ext)) {
          showError(`Format image non pris en charge pour "${file.name}". Utilisez JPG, PNG ou WebP.`);
          return;
        }
      }

      const previewUrl = URL.createObjectURL(file);
      const is360Mode = activeTab === '360';

      newItems.push({
        id: `${file.name}-${Date.now()}-${idx}`,
        file,
        previewUrl,
        mediaType: isVideo ? VehicleMediaType.VIDEO : VehicleMediaType.PHOTO,
        category: isVideo ? '' : (is360Mode ? '' : 'Face avant'),
        caption: '',
        is360: is360Mode,
        sequenceOrder: is360Mode ? stagedFiles.length + idx + 1 : 0,
        sizeFormatted: formatFileSize(file.size),
      });
    });

    setStagedFiles((prev) => [...prev, ...newItems]);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const removeStagedFile = (id: string) => {
    setStagedFiles((prev) => {
      const item = prev.find((f) => f.id === id);
      if (item) URL.revokeObjectURL(item.previewUrl);
      const filtered = prev.filter((f) => f.id !== id);
      // Re-sequence 360 frames if in 360 mode
      if (activeTab === '360') {
        return filtered.map((f, i) => ({ ...f, sequenceOrder: i + 1 }));
      }
      return filtered;
    });
  };

  const moveItem = (index: number, direction: 'up' | 'down') => {
    const targetIndex = direction === 'up' ? index - 1 : index + 1;
    if (targetIndex < 0 || targetIndex >= stagedFiles.length) return;
    const newFiles = [...stagedFiles];
    const temp = newFiles[index];
    newFiles[index] = newFiles[targetIndex];
    newFiles[targetIndex] = temp;
    // Re-index sequences for 360 mode
    const reindexed = newFiles.map((f, i) => ({
      ...f,
      sequenceOrder: f.is360 ? i + 1 : f.sequenceOrder,
    }));
    setStagedFiles(reindexed);
  };

  const updateStagedItem = (id: string, updates: Partial<StagedFileItem>) => {
    setStagedFiles((prev) =>
      prev.map((item) => (item.id === id ? { ...item, ...updates } : item))
    );
  };

  const handleUploadAll = async () => {
    if (stagedFiles.length === 0) return;

    setIsUploading(true);
    setUploadProgress({ current: 0, total: stagedFiles.length });

    let successCount = 0;
    try {
      for (let i = 0; i < stagedFiles.length; i++) {
        const item = stagedFiles[i];
        const formData = new FormData();
        formData.append('file', item.file);
        formData.append('media_type', item.mediaType);
        if (item.category) formData.append('category', item.category);
        if (item.caption) formData.append('caption', item.caption);
        formData.append('is_360', String(item.is360));
        formData.append('sequence_order', String(item.sequenceOrder));

        await api.post(`/api/v1/vehicles/${vehicleId}/media`, formData);

        successCount++;
        setUploadProgress({ current: successCount, total: stagedFiles.length });
      }

      showSuccess(`${successCount} fichier(s) média téléversé(s) avec succès pour ${vehicleName}.`);
      // Cleanup preview URLs
      stagedFiles.forEach((f) => URL.revokeObjectURL(f.previewUrl));
      setStagedFiles([]);
      onSuccess();
      onClose();
    } catch (err: any) {
      const errMsg = err?.response?.data?.error?.message || err?.response?.data?.detail || 'Erreur lors du téléversement.';
      showError(errMsg);
    } finally {
      setIsUploading(false);
      setUploadProgress(null);
    }
  };

  const handleClose = () => {
    if (isUploading) return;
    stagedFiles.forEach((f) => URL.revokeObjectURL(f.previewUrl));
    setStagedFiles([]);
    onClose();
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={handleClose}
      title={`Ajouter des photos et vidéos — ${vehicleName}`}
      maxWidth="2xl"
    >
      <div className="space-y-5">
        {/* Mode Selector Tabs */}
        <div className="flex rounded-xl bg-slate-100 dark:bg-slate-800/80 p-1">
          <button
            type="button"
            onClick={() => setActiveTab('PHOTOS')}
            className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-lg text-xs font-medium transition ${
              activeTab === 'PHOTOS'
                ? 'bg-white dark:bg-slate-700 text-blue-600 dark:text-blue-400 shadow-sm'
                : 'text-slate-600 dark:text-slate-400 hover:text-slate-900'
            }`}
          >
            <ImageIcon className="w-4 h-4" />
            <span>Photos par angle</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('360')}
            className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-lg text-xs font-medium transition ${
              activeTab === '360'
                ? 'bg-white dark:bg-slate-700 text-purple-600 dark:text-purple-400 shadow-sm'
                : 'text-slate-600 dark:text-slate-400 hover:text-slate-900'
            }`}
          >
            <Layers className="w-4 h-4" />
            <span>Séquence 360° (ordonnée)</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('VIDEO')}
            className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-lg text-xs font-medium transition ${
              activeTab === 'VIDEO'
                ? 'bg-white dark:bg-slate-700 text-rose-600 dark:text-rose-400 shadow-sm'
                : 'text-slate-600 dark:text-slate-400 hover:text-slate-900'
            }`}
          >
            <Video className="w-4 h-4" />
            <span>Vidéo courte</span>
          </button>
        </div>

        {/* Informative Tip based on mode */}
        {activeTab === '360' && (
          <div className="p-3 rounded-xl bg-purple-50 dark:bg-purple-950/30 border border-purple-200 dark:border-purple-900/50 flex items-start gap-2.5 text-xs text-purple-800 dark:text-purple-300">
            <Layers className="w-4 h-4 shrink-0 text-purple-600 dark:text-purple-400 mt-0.5" />
            <div>
              <span className="font-semibold">Mode Séquence 360° :</span> Téléversez des photos successives prises tout autour du véhicule dans le sens des aiguilles d'une montre (12 à 24 clichés recommandés pour une fluidité optimale).
            </div>
          </div>
        )}

        {activeTab === 'VIDEO' && (
          <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900/50 flex items-start gap-2.5 text-xs text-rose-800 dark:text-rose-300">
            <Video className="w-4 h-4 shrink-0 text-rose-600 dark:text-rose-400 mt-0.5" />
            <div>
              <span className="font-semibold">Vidéo de présentation :</span> Formats acceptés MP4 ou WebM (max 100 Mo). Vidéo courte de tour du véhicule, démarrage moteur ou inspection.
            </div>
          </div>
        )}

        {/* Dropzone / Picker */}
        <div
          onClick={() => fileInputRef.current?.click()}
          className="border-2 border-dashed border-slate-300 dark:border-slate-700 hover:border-blue-500 dark:hover:border-blue-400 rounded-2xl p-6 text-center cursor-pointer bg-slate-50/50 dark:bg-slate-800/30 transition group"
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple={activeTab !== 'VIDEO'}
            accept={activeTab === 'VIDEO' ? 'video/mp4,video/webm' : 'image/jpeg,image/png,image/webp,image/avif'}
            onChange={(e) => handleFilesSelected(e.target.files)}
            className="hidden"
          />
          <div className="w-12 h-12 mx-auto mb-3 rounded-2xl bg-blue-50 dark:bg-blue-950/50 text-blue-600 dark:text-blue-400 flex items-center justify-center group-hover:scale-110 transition">
            <Upload className="w-6 h-6" />
          </div>
          <p className="text-sm font-semibold text-slate-800 dark:text-slate-200 mb-1">
            Cliquez pour sélectionner vos fichiers {activeTab === 'VIDEO' ? 'vidéo' : 'photos'}
          </p>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {activeTab === 'VIDEO'
              ? 'Fichiers MP4 ou WebM jusqu’à 100 Mo'
              : 'Fichiers JPG, PNG ou WebP jusqu’à 15 Mo par photo'}
          </p>
        </div>

        {/* Staged Items List */}
        {stagedFiles.length > 0 && (
          <div className="space-y-3">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-700 dark:text-slate-300">
              <span>Fichiers prêts à téléverser ({stagedFiles.length})</span>
              <button
                type="button"
                onClick={() => {
                  stagedFiles.forEach((f) => URL.revokeObjectURL(f.previewUrl));
                  setStagedFiles([]);
                }}
                className="text-slate-400 hover:text-rose-500 transition"
              >
                Tout effacer
              </button>
            </div>

            <div className="max-h-72 overflow-y-auto space-y-2.5 pr-1">
              {stagedFiles.map((item, index) => (
                <div
                  key={item.id}
                  className="flex items-center gap-3 p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-sm"
                >
                  {/* Thumbnail */}
                  <div className="w-14 h-14 rounded-lg overflow-hidden bg-slate-950 shrink-0 flex items-center justify-center">
                    {item.mediaType === VehicleMediaType.VIDEO ? (
                      <FileVideo className="w-6 h-6 text-rose-400" />
                    ) : (
                      <img src={item.previewUrl} alt="" className="w-full h-full object-cover" />
                    )}
                  </div>

                  {/* Metadata Form Elements */}
                  <div className="flex-1 min-w-0 grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <div>
                      <p className="text-xs font-medium text-slate-900 dark:text-white truncate" title={item.file.name}>
                        {item.file.name}
                      </p>
                      <span className="text-[10px] text-slate-500 font-mono">{item.sizeFormatted}</span>
                    </div>

                    {item.mediaType === VehicleMediaType.PHOTO && (
                      <div>
                        {item.is360 ? (
                          <div className="flex items-center gap-2">
                            <span className="text-[11px] font-semibold text-purple-600 dark:text-purple-400">
                              360° Cliché #{item.sequenceOrder}
                            </span>
                            <input
                              type="number"
                              min={1}
                              value={item.sequenceOrder}
                              onChange={(e) => updateStagedItem(item.id, { sequenceOrder: Number(e.target.value) })}
                              className="w-16 px-2 py-0.5 text-xs rounded border border-slate-200 dark:border-slate-700 font-mono"
                              title="Ordre dans la séquence 360°"
                            />
                          </div>
                        ) : (
                          <select
                            value={item.category}
                            onChange={(e) => updateStagedItem(item.id, { category: e.target.value })}
                            className="w-full px-2 py-1 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-800 dark:text-slate-200"
                          >
                            <option value="">Angle non spécifié</option>
                            {PHOTO_ANGLE_CATEGORIES.map((cat) => (
                              <option key={cat.value} value={cat.value}>
                                {cat.label}
                              </option>
                            ))}
                          </select>
                        )}
                      </div>
                    )}

                    <div className="sm:col-span-2">
                      <input
                        type="text"
                        placeholder="Légende descriptive optionnelle..."
                        value={item.caption}
                        onChange={(e) => updateStagedItem(item.id, { caption: e.target.value })}
                        className="w-full px-2.5 py-1 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-200"
                      />
                    </div>
                  </div>

                  {/* Reorder and Remove Actions */}
                  <div className="flex flex-col items-center gap-1 shrink-0">
                    {activeTab === '360' && (
                      <div className="flex items-center gap-0.5">
                        <button
                          type="button"
                          disabled={index === 0}
                          onClick={() => moveItem(index, 'up')}
                          className="p-1 rounded text-slate-400 hover:text-slate-800 dark:hover:text-white disabled:opacity-30 transition"
                          title="Monter dans la séquence"
                        >
                          <ChevronUp className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          disabled={index === stagedFiles.length - 1}
                          onClick={() => moveItem(index, 'down')}
                          className="p-1 rounded text-slate-400 hover:text-slate-800 dark:hover:text-white disabled:opacity-30 transition"
                          title="Descendre dans la séquence"
                        >
                          <ChevronDown className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    )}
                    <button
                      type="button"
                      onClick={() => removeStagedFile(item.id)}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                      title="Retirer ce fichier"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Upload Progress */}
        {isUploading && uploadProgress && (
          <div className="p-4 rounded-xl bg-blue-50 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-900/50 flex items-center gap-3">
            <Loader2 className="w-5 h-5 text-blue-600 animate-spin shrink-0" />
            <div className="flex-1 min-w-0">
              <p className="text-xs font-semibold text-blue-900 dark:text-blue-200">
                Téléversement en cours... ({uploadProgress.current} / {uploadProgress.total})
              </p>
              <div className="w-full h-1.5 bg-blue-200 dark:bg-blue-900 rounded-full overflow-hidden mt-1.5">
                <div
                  className="h-full bg-blue-600 rounded-full transition-all duration-200"
                  style={{ width: `${(uploadProgress.current / uploadProgress.total) * 100}%` }}
                />
              </div>
            </div>
          </div>
        )}

        {/* Footer Actions */}
        <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-100 dark:border-slate-800">
          <button
            type="button"
            disabled={isUploading}
            onClick={handleClose}
            className="px-4 py-2 text-xs font-medium rounded-xl border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-50"
          >
            Annuler
          </button>
          <button
            type="button"
            disabled={isUploading || stagedFiles.length === 0}
            onClick={handleUploadAll}
            className="flex items-center gap-2 px-5 py-2 text-xs font-semibold rounded-xl bg-blue-600 hover:bg-blue-500 text-white shadow-md hover:shadow-lg disabled:opacity-50 transition"
          >
            {isUploading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Téléversement...</span>
              </>
            ) : (
              <>
                <Upload className="w-4 h-4" />
                <span>Enregistrer ({stagedFiles.length})</span>
              </>
            )}
          </button>
        </div>
      </div>
    </Modal>
  );
};
