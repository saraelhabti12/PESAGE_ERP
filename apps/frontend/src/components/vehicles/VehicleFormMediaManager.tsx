import React, { useRef } from 'react';
import { VehicleMedia, VehicleMediaType, PHOTO_ANGLE_CATEGORIES } from '@/types/vehicles';
import { getAuthenticatedMediaUrl } from '@/lib/api';
import {
  Upload,
  Image as ImageIcon,
  Video,
  X,
  Layers,
  Trash2,
  FileVideo,
  Camera,
} from 'lucide-react';

export interface FormStagedMedia {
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

interface VehicleFormMediaManagerProps {
  stagedFiles: FormStagedMedia[];
  onStagedFilesChange: (files: FormStagedMedia[]) => void;
  existingMedia?: VehicleMedia[];
  onDeleteExistingMedia?: (mediaId: number) => Promise<void>;
  isEditing?: boolean;
}

export const VehicleFormMediaManager: React.FC<VehicleFormMediaManagerProps> = ({
  stagedFiles,
  onStagedFilesChange,
  existingMedia = [],
  onDeleteExistingMedia,
  isEditing = false,
}) => {
  const fileInputRef = useRef<HTMLInputElement>(null);

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024 * 1024) {
      return `${(bytes / 1024).toFixed(0)} Ko`;
    }
    return `${(bytes / (1024 * 1024)).toFixed(1)} Mo`;
  };

  const handleFilesAdded = (files: FileList | null) => {
    if (!files || files.length === 0) return;

    const newItems: FormStagedMedia[] = [];
    Array.from(files).forEach((file, idx) => {
      const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase();
      const isVideo = file.type.startsWith('video/') || ['.mp4', '.webm', '.mov'].includes(ext);

      // Simple validation
      if (isVideo && file.size > 100 * 1024 * 1024) return;
      if (!isVideo && file.size > 15 * 1024 * 1024) return;

      const previewUrl = URL.createObjectURL(file);
      newItems.push({
        id: `${file.name}-${Date.now()}-${idx}`,
        file,
        previewUrl,
        mediaType: isVideo ? VehicleMediaType.VIDEO : VehicleMediaType.PHOTO,
        category: isVideo ? '' : 'Face avant',
        caption: '',
        is360: false,
        sequenceOrder: 0,
        sizeFormatted: formatFileSize(file.size),
      });
    });

    onStagedFilesChange([...stagedFiles, ...newItems]);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const removeStagedItem = (id: string) => {
    const item = stagedFiles.find((f) => f.id === id);
    if (item) URL.revokeObjectURL(item.previewUrl);
    onStagedFilesChange(stagedFiles.filter((f) => f.id !== id));
  };

  const updateStagedItem = (id: string, updates: Partial<FormStagedMedia>) => {
    onStagedFilesChange(
      stagedFiles.map((item) => (item.id === id ? { ...item, ...updates } : item))
    );
  };

  return (
    <div className="space-y-4 pt-4 border-t border-slate-200 dark:border-slate-800">
      <div className="flex items-center justify-between">
        <div>
          <h4 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
            <Camera className="w-4 h-4 text-blue-600 dark:text-blue-400" />
            <span>Photos et vidéos du véhicule</span>
            <span className="text-xs font-normal text-slate-400 dark:text-slate-500">(Optionnel)</span>
          </h4>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            Ajoutez des photos sous plusieurs angles (avant, arrière, profil, habitacle), une séquence 360° ou une courte vidéo.
          </p>
        </div>

        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-blue-50 dark:bg-blue-950/50 hover:bg-blue-100 dark:hover:bg-blue-900/50 text-blue-600 dark:text-blue-400 border border-blue-200 dark:border-blue-900/60 transition"
        >
          <Upload className="w-3.5 h-3.5" />
          <span>Sélectionner des fichiers</span>
        </button>
      </div>

      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept="image/jpeg,image/png,image/webp,video/mp4,video/webm"
        onChange={(e) => handleFilesAdded(e.target.files)}
        className="hidden"
      />

      {/* Existing Media (when editing) */}
      {isEditing && existingMedia.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs font-semibold text-slate-700 dark:text-slate-300">
            Médias déjà enregistrés ({existingMedia.length})
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 gap-2.5">
            {existingMedia.map((m) => {
              const fileUrl = getAuthenticatedMediaUrl(m.url);
              return (
                <div
                  key={m.id}
                  className="group relative rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-slate-950 aspect-square shadow-sm"
                >
                  {m.media_type === VehicleMediaType.VIDEO ? (
                    <div className="w-full h-full flex flex-col items-center justify-center p-2 text-center text-slate-300">
                      <FileVideo className="w-6 h-6 text-rose-400 mb-1" />
                      <span className="text-[10px] truncate max-w-full font-mono">{m.filename}</span>
                    </div>
                  ) : (
                    <img src={fileUrl} alt={m.caption || m.filename} className="w-full h-full object-cover" />
                  )}

                  {/* Badges */}
                  <div className="absolute top-1 left-1 right-1 flex justify-between pointer-events-none">
                    {m.category && (
                      <span className="px-1.5 py-0.5 rounded text-[9px] bg-black/70 text-white font-medium truncate max-w-[80px]">
                        {m.category}
                      </span>
                    )}
                    {m.is_360 && (
                      <span className="px-1 py-0.5 rounded text-[9px] bg-purple-600 text-white font-medium">
                        360°
                      </span>
                    )}
                  </div>

                  {/* Delete button */}
                  {onDeleteExistingMedia && (
                    <div className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                      <button
                        type="button"
                        onClick={() => onDeleteExistingMedia(m.id)}
                        className="p-1.5 rounded-lg bg-rose-600 text-white hover:bg-rose-500 transition shadow"
                        title="Supprimer ce média"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Staged New Files */}
      {stagedFiles.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs font-semibold text-slate-700 dark:text-slate-300">
            Nouveaux fichiers à enregistrer ({stagedFiles.length})
          </p>
          <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
            {stagedFiles.map((item, idx) => (
              <div
                key={item.id}
                className="flex items-center gap-3 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/40"
              >
                <div className="w-12 h-12 rounded-lg overflow-hidden bg-slate-950 shrink-0 flex items-center justify-center">
                  {item.mediaType === VehicleMediaType.VIDEO ? (
                    <FileVideo className="w-5 h-5 text-rose-400" />
                  ) : (
                    <img src={item.previewUrl} alt="" className="w-full h-full object-cover" />
                  )}
                </div>

                <div className="flex-1 min-w-0 grid grid-cols-1 sm:grid-cols-3 gap-2">
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-slate-900 dark:text-white truncate" title={item.file.name}>
                      {item.file.name}
                    </p>
                    <span className="text-[10px] text-slate-500 font-mono">{item.sizeFormatted}</span>
                  </div>

                  {item.mediaType === VehicleMediaType.PHOTO ? (
                    <div>
                      <select
                        value={item.category}
                        onChange={(e) => updateStagedItem(item.id, { category: e.target.value })}
                        className="w-full px-2 py-1 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-200"
                      >
                        <option value="">Angle non spécifié</option>
                        {PHOTO_ANGLE_CATEGORIES.map((cat) => (
                          <option key={cat.value} value={cat.value}>
                            {cat.label}
                          </option>
                        ))}
                      </select>
                    </div>
                  ) : (
                    <span className="text-xs text-rose-600 dark:text-rose-400 font-medium">Vidéo courte</span>
                  )}

                  <div>
                    <input
                      type="text"
                      placeholder="Légende optionnelle..."
                      value={item.caption}
                      onChange={(e) => updateStagedItem(item.id, { caption: e.target.value })}
                      className="w-full px-2 py-1 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-200"
                    />
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => removeStagedItem(item.id)}
                  className="p-1 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-slate-100 dark:hover:bg-slate-800 transition shrink-0"
                  title="Retirer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {stagedFiles.length === 0 && (!existingMedia || existingMedia.length === 0) && (
        <div
          onClick={() => fileInputRef.current?.click()}
          className="p-4 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 text-center cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/30 transition"
        >
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Aucun fichier média sélectionné. Cliquez ici ou sur « Sélectionner des fichiers » pour en ajouter.
          </p>
        </div>
      )}
    </div>
  );
};
