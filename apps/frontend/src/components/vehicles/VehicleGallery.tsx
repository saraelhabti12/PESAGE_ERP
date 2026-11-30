import React, { useState } from 'react';
import { VehicleMedia, PHOTO_ANGLE_CATEGORIES } from '@/types/vehicles';
import { getAuthenticatedMediaUrl } from '@/lib/api';
import {
  Image as ImageIcon,
  Maximize2,
  Trash2,
  Download,
  ChevronLeft,
  ChevronRight,
  X,
  Layers,
  ArrowUpDown,
  Tag,
  Edit2,
  Check,
} from 'lucide-react';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { Modal } from '@/components/ui/Modal';

interface VehicleGalleryProps {
  photos: VehicleMedia[];
  canManage?: boolean;
  onDelete?: (mediaId: number) => Promise<void>;
  onUpdateMetadata?: (mediaId: number, data: { category?: string | null; caption?: string | null; is_360?: boolean; sequence_order?: number }) => Promise<void>;
  className?: string;
}

export const VehicleGallery: React.FC<VehicleGalleryProps> = ({
  photos,
  canManage = false,
  onDelete,
  onUpdateMetadata,
  className = '',
}) => {
  const [activeCategory, setActiveCategory] = useState<string>('ALL');
  const [lightboxIndex, setLightboxIndex] = useState<number | null>(null);
  const [photoToDelete, setPhotoToDelete] = useState<VehicleMedia | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  // Edit metadata modal
  const [editingPhoto, setEditingPhoto] = useState<VehicleMedia | null>(null);
  const [editCategory, setEditCategory] = useState<string>('');
  const [editCaption, setEditCaption] = useState<string>('');
  const [editIs360, setEditIs360] = useState<boolean>(false);
  const [editSequence, setEditSequence] = useState<number>(0);
  const [isSavingEdit, setIsSavingEdit] = useState<boolean>(false);
  // Filter photos
  const filteredPhotos = photos.filter((p) => {
    if (activeCategory === 'ALL') return true;
    if (activeCategory === '360') return p.is_360;
    return p.category === activeCategory;
  });

  const getMediaUrl = (media: VehicleMedia) => {
    return getAuthenticatedMediaUrl(media.url);
  };

  const getDownloadUrl = (media: VehicleMedia) => {
    return getAuthenticatedMediaUrl(media.download_url);
  };

  const openLightbox = (index: number) => {
    setLightboxIndex(index);
  };

  const closeLightbox = () => {
    setLightboxIndex(null);
  };

  const nextLightbox = () => {
    if (lightboxIndex === null) return;
    setLightboxIndex((prev) => (prev! + 1) % filteredPhotos.length);
  };

  const prevLightbox = () => {
    if (lightboxIndex === null) return;
    setLightboxIndex((prev) => (prev! - 1 + filteredPhotos.length) % filteredPhotos.length);
  };

  const handleDelete = async () => {
    if (!photoToDelete || !onDelete) return;
    try {
      setIsDeleting(true);
      await onDelete(photoToDelete.id);
      setPhotoToDelete(null);
      if (lightboxIndex !== null) {
        closeLightbox();
      }
    } finally {
      setIsDeleting(false);
    }
  };

  const openEditModal = (photo: VehicleMedia) => {
    setEditingPhoto(photo);
    setEditCategory(photo.category || '');
    setEditCaption(photo.caption || '');
    setEditIs360(photo.is_360);
    setEditSequence(photo.sequence_order);
  };

  const handleSaveEdit = async () => {
    if (!editingPhoto || !onUpdateMetadata) return;
    try {
      setIsSavingEdit(true);
      await onUpdateMetadata(editingPhoto.id, {
        category: editCategory || null,
        caption: editCaption || null,
        is_360: editIs360,
        sequence_order: editSequence,
      });
      setEditingPhoto(null);
    } finally {
      setIsSavingEdit(false);
    }
  };

  // Distinct categories present in vehicle photos
  const presentCategories = Array.from(
    new Set(photos.map((p) => p.category).filter(Boolean) as string[])
  );
  const count360 = photos.filter((p) => p.is_360).length;

  return (
    <div className={`space-y-4 ${className}`}>
      {/* Category Filter Chips */}
      <div className="flex items-center gap-2 overflow-x-auto pb-2 scrollbar-thin">
        <button
          type="button"
          onClick={() => setActiveCategory('ALL')}
          className={`px-3 py-1.5 rounded-xl text-xs font-medium whitespace-nowrap transition ${
            activeCategory === 'ALL'
              ? 'bg-blue-600 text-white shadow-sm'
              : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
          }`}
        >
          Toutes les photos ({photos.length})
        </button>

        {count360 > 0 && (
          <button
            type="button"
            onClick={() => setActiveCategory('360')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium whitespace-nowrap transition ${
              activeCategory === '360'
                ? 'bg-purple-600 text-white shadow-sm'
                : 'bg-purple-50 dark:bg-purple-950/40 text-purple-700 dark:text-purple-300 hover:bg-purple-100 dark:hover:bg-purple-900/40'
            }`}
          >
            <Layers className="w-3.5 h-3.5" />
            <span>Séquence 360° ({count360})</span>
          </button>
        )}

        {presentCategories.map((cat) => {
          const count = photos.filter((p) => p.category === cat).length;
          return (
            <button
              key={cat}
              type="button"
              onClick={() => setActiveCategory(cat)}
              className={`px-3 py-1.5 rounded-xl text-xs font-medium whitespace-nowrap transition ${
                activeCategory === cat
                  ? 'bg-blue-600 text-white shadow-sm'
                  : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
              }`}
            >
              {cat} ({count})
            </button>
          );
        })}
      </div>

      {/* Grid of Photos */}
      {filteredPhotos.length === 0 ? (
        <div className="p-8 text-center bg-slate-50 dark:bg-slate-900/50 rounded-2xl border border-dashed border-slate-200 dark:border-slate-800">
          <ImageIcon className="w-8 h-8 mx-auto mb-2 text-slate-400" />
          <p className="text-sm font-medium text-slate-600 dark:text-slate-400">Aucune photo dans cette catégorie</p>
        </div>
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
          {filteredPhotos.map((photo, idx) => {
            const photoUrl = getMediaUrl(photo);
            return (
              <div
                key={photo.id}
                className="group relative rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-slate-950 aspect-[4/3] shadow-sm hover:shadow-md transition"
              >
                <img
                  src={photoUrl}
                  alt={photo.caption || photo.filename}
                  className="w-full h-full object-cover transition duration-300 group-hover:scale-105"
                  loading="lazy"
                />

                {/* Badges Overlay */}
                <div className="absolute top-2 left-2 right-2 flex items-center justify-between gap-1 pointer-events-none">
                  {photo.category ? (
                    <span className="px-2 py-0.5 rounded-md text-[10px] font-semibold bg-black/70 backdrop-blur-md text-white border border-white/10 truncate max-w-[120px]">
                      {photo.category}
                    </span>
                  ) : <span />}

                  {photo.is_360 && (
                    <span className="px-1.5 py-0.5 rounded-md text-[10px] font-semibold bg-purple-600/90 text-white shadow-sm">
                      360° #{photo.sequence_order}
                    </span>
                  )}
                </div>

                {/* Hover Action Bar */}
                <div className="absolute inset-0 bg-black/50 backdrop-blur-[2px] opacity-0 group-hover:opacity-100 transition-opacity flex flex-col justify-between p-2">
                  <div className="flex justify-end gap-1">
                    {canManage && onUpdateMetadata && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          openEditModal(photo);
                        }}
                        className="p-1.5 rounded-lg bg-black/60 text-white hover:bg-blue-600 transition"
                        title="Modifier l'angle et la légende"
                      >
                        <Edit2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                    {canManage && onDelete && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setPhotoToDelete(photo);
                        }}
                        className="p-1.5 rounded-lg bg-black/60 text-white hover:bg-rose-600 transition"
                        title="Supprimer la photo"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>

                  <div
                    onClick={() => openLightbox(idx)}
                    className="flex-1 flex items-center justify-center cursor-pointer"
                  >
                    <div className="p-2 rounded-full bg-white/20 hover:bg-white/30 text-white backdrop-blur-md transition">
                      <Maximize2 className="w-4 h-4" />
                    </div>
                  </div>

                  {photo.caption && (
                    <p className="text-[11px] text-white/90 truncate italic bg-black/60 px-2 py-1 rounded">
                      {photo.caption}
                    </p>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Lightbox Modal */}
      {lightboxIndex !== null && filteredPhotos[lightboxIndex] && (
        <div
          className="fixed inset-0 z-50 bg-black/95 backdrop-blur-md flex flex-col justify-between p-4"
          onClick={closeLightbox}
        >
          {/* Top Bar */}
          <div
            className="flex items-center justify-between text-white z-10"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center gap-3">
              <span className="text-xs font-mono text-slate-400">
                {lightboxIndex + 1} / {filteredPhotos.length}
              </span>
              {filteredPhotos[lightboxIndex].category && (
                <span className="px-2.5 py-1 rounded-lg text-xs font-medium bg-white/10 text-white border border-white/10">
                  {filteredPhotos[lightboxIndex].category}
                </span>
              )}
              {filteredPhotos[lightboxIndex].is_360 && (
                <span className="px-2 py-0.5 rounded-md text-xs font-medium bg-purple-600 text-white">
                  Frame 360° #{filteredPhotos[lightboxIndex].sequence_order}
                </span>
              )}
            </div>

            <div className="flex items-center gap-2">
              <a
                href={getDownloadUrl(filteredPhotos[lightboxIndex])}
                download={filteredPhotos[lightboxIndex].filename}
                className="p-2 rounded-full bg-white/10 hover:bg-white/20 text-white transition"
                title="Télécharger l'image originale"
              >
                <Download className="w-5 h-5" />
              </a>

              <button
                type="button"
                onClick={closeLightbox}
                className="p-2 rounded-full bg-white/10 hover:bg-white/20 text-white transition"
                title="Fermer (Échap)"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
          </div>

          {/* Central Image & Navigation */}
          <div
            className="relative flex-1 flex items-center justify-center p-4"
            onClick={(e) => e.stopPropagation()}
          >
            {filteredPhotos.length > 1 && (
              <button
                type="button"
                onClick={prevLightbox}
                className="absolute left-4 p-3 rounded-full bg-white/10 hover:bg-white/20 text-white transition active:scale-95"
                title="Photo précédente"
              >
                <ChevronLeft className="w-6 h-6" />
              </button>
            )}

            <img
              src={getMediaUrl(filteredPhotos[lightboxIndex])}
              alt={filteredPhotos[lightboxIndex].caption || filteredPhotos[lightboxIndex].filename}
              className="max-h-[80vh] max-w-[90vw] object-contain rounded-lg shadow-2xl"
            />

            {filteredPhotos.length > 1 && (
              <button
                type="button"
                onClick={nextLightbox}
                className="absolute right-4 p-3 rounded-full bg-white/10 hover:bg-white/20 text-white transition active:scale-95"
                title="Photo suivante"
              >
                <ChevronRight className="w-6 h-6" />
              </button>
            )}
          </div>

          {/* Bottom Caption */}
          <div
            className="text-center text-slate-300 text-sm max-w-xl mx-auto pb-2"
            onClick={(e) => e.stopPropagation()}
          >
            {filteredPhotos[lightboxIndex].caption ? (
              <p className="italic">« {filteredPhotos[lightboxIndex].caption} »</p>
            ) : (
              <p className="text-xs text-slate-500">{filteredPhotos[lightboxIndex].filename}</p>
            )}
          </div>
        </div>
      )}

      {/* Edit Metadata Modal */}
      {editingPhoto && (
        <Modal
          isOpen={true}
          onClose={() => setEditingPhoto(null)}
          title="Modifier les détails de la photo"
          maxWidth="sm"
        >
          <div className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Angle / Catégorie de prise de vue
              </label>
              <select
                value={editCategory}
                onChange={(e) => setEditCategory(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm text-slate-900 dark:text-white"
              >
                <option value="">-- Sans angle spécifique --</option>
                {PHOTO_ANGLE_CATEGORIES.map((cat) => (
                  <option key={cat.value} value={cat.value}>
                    {cat.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Légende descriptive
              </label>
              <input
                type="text"
                value={editCaption}
                onChange={(e) => setEditCaption(e.target.value)}
                placeholder="Ex : Hayon ouvert, calandre neuve..."
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm text-slate-900 dark:text-white"
              />
            </div>

            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700/60 space-y-3">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={editIs360}
                  onChange={(e) => setEditIs360(e.target.checked)}
                  className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                />
                <span className="text-xs font-medium text-slate-800 dark:text-slate-200">
                  Cette photo fait partie de la séquence 360°
                </span>
              </label>

              {editIs360 && (
                <div>
                  <label className="block text-[11px] text-slate-500 dark:text-slate-400 mb-1">
                    Numéro d'ordre dans la rotation
                  </label>
                  <input
                    type="number"
                    min={1}
                    value={editSequence}
                    onChange={(e) => setEditSequence(Number(e.target.value))}
                    className="w-24 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs font-mono"
                  />
                </div>
              )}
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
              <button
                type="button"
                onClick={() => setEditingPhoto(null)}
                className="px-4 py-2 text-xs font-medium rounded-xl border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800"
              >
                Annuler
              </button>
              <button
                type="button"
                disabled={isSavingEdit}
                onClick={handleSaveEdit}
                className="px-4 py-2 text-xs font-medium rounded-xl bg-blue-600 text-white hover:bg-blue-500 disabled:opacity-50"
              >
                Enregistrer
              </button>
            </div>
          </div>
        </Modal>
      )}

      {/* Delete Confirmation */}
      <ConfirmDialog
        isOpen={Boolean(photoToDelete)}
        title="Supprimer la photo du véhicule"
        message={`Êtes-vous sûr de vouloir supprimer définitivement cette photo ? Cette opération ne peut pas être annulée.`}
        confirmText="Supprimer"
        cancelText="Annuler"
        variant="danger"
        isLoading={isDeleting}
        onConfirm={handleDelete}
        onClose={() => setPhotoToDelete(null)}
      />
    </div>
  );
};
