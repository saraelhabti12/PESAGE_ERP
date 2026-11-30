import React, { useState, useEffect, useCallback } from 'react';
import { api } from '@/lib/api';
import { useNotification } from '@/context/NotificationContext';
import { Vehicle, VehicleMedia, VehicleMediaType } from '@/types/vehicles';
import { Vehicle360Viewer } from './Vehicle360Viewer';
import { VehicleGallery } from './VehicleGallery';
import { VehicleVideoPlayer } from './VehicleVideoPlayer';
import { VehicleMediaUploadModal } from './VehicleMediaUploadModal';
import {
  Image as ImageIcon,
  Video,
  Layers,
  Plus,
  RefreshCw,
  Camera,
  Film,
  Sparkles,
  Info,
} from 'lucide-react';

interface VehicleMediaSectionProps {
  vehicle: Vehicle;
  canManage?: boolean;
  onRefreshVehicle?: () => void;
  className?: string;
}

export const VehicleMediaSection: React.FC<VehicleMediaSectionProps> = ({
  vehicle,
  canManage = true,
  onRefreshVehicle,
  className = '',
}) => {
  const { showSuccess, showError } = useNotification();
  const [mediaList, setMediaList] = useState<VehicleMedia[]>(vehicle.media || []);
  const [isLoading, setIsLoading] = useState(false);
  const [activeView, setActiveView] = useState<'360' | 'GALLERY' | 'VIDEO'>('360');
  const [isUploadModalOpen, setIsUploadModalOpen] = useState(false);
  const [uploadModalDefaultTab, setUploadModalDefaultTab] = useState<'PHOTOS' | '360' | 'VIDEO'>('PHOTOS');

  const fetchMedia = useCallback(async () => {
    if (!vehicle.id) return;
    setIsLoading(true);
    try {
      const res = await api.get<VehicleMedia[]>(`/api/v1/vehicles/${vehicle.id}/media`);
      const items = Array.isArray(res.data) ? res.data : [];
      setMediaList(items);
    } catch {
      // Don't crash dossier if media load fails
    } finally {
      setIsLoading(false);
    }
  }, [vehicle.id]);

  useEffect(() => {
    fetchMedia();
  }, [fetchMedia]);

  const { photos, frames360, videos, rotationFrames } = React.useMemo(() => {
    const p = mediaList.filter((m) => m.media_type === VehicleMediaType.PHOTO);
    const f360 = p.filter((m) => m.is_360);
    const v = mediaList.filter((m) => m.media_type === VehicleMediaType.VIDEO);
    const r = f360.length >= 2 ? f360 : (p.length >= 2 ? p : f360);
    return { photos: p, frames360: f360, videos: v, rotationFrames: r };
  }, [mediaList]);

  // Adjust active view based on available media when loaded
  const hasUserChangedTabRef = React.useRef(false);
  useEffect(() => {
    if (!hasUserChangedTabRef.current && mediaList.length > 0) {
      if (rotationFrames.length >= 2) {
        setActiveView('360');
      } else if (videos.length > 0 && photos.length === 0) {
        setActiveView('VIDEO');
      } else if (photos.length > 0) {
        setActiveView('GALLERY');
      }
    }
  }, [rotationFrames.length, videos.length, photos.length, mediaList.length]);

  const handleDeleteMedia = async (mediaId: number) => {
    try {
      await api.delete(`/api/v1/vehicles/${vehicle.id}/media/${mediaId}`);
      showSuccess('Média supprimé avec succès.');
      fetchMedia();
      if (onRefreshVehicle) onRefreshVehicle();
    } catch (err: any) {
      const msg = err?.response?.data?.error?.message || 'Erreur lors de la suppression.';
      showError(msg);
    }
  };

  const handleUpdateMetadata = async (
    mediaId: number,
    data: { category?: string | null; caption?: string | null; is_360?: boolean; sequence_order?: number }
  ) => {
    try {
      await api.put(`/api/v1/vehicles/${vehicle.id}/media/${mediaId}`, data);
      showSuccess('Détails de la photo mis à jour.');
      fetchMedia();
      if (onRefreshVehicle) onRefreshVehicle();
    } catch (err: any) {
      const msg = err?.response?.data?.error?.message || 'Erreur de mise à jour.';
      showError(msg);
    }
  };

  const openUploadModalWithTab = (tab: 'PHOTOS' | '360' | 'VIDEO') => {
    setUploadModalDefaultTab(tab);
    setIsUploadModalOpen(true);
  };

  const vehicleName = `${vehicle.brand} ${vehicle.model} (${vehicle.registration_number})`;
  const hasAnyMedia = mediaList.length > 0;

  return (
    <div className={`space-y-6 ${className}`}>
      {/* Media Header / Navigation Tabs */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
        <div className="flex items-center gap-2 overflow-x-auto">
          {/* 360 Viewer Tab */}
          <button
            type="button"
            onClick={() => {
              hasUserChangedTabRef.current = true;
              setActiveView('360');
            }}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition ${
              activeView === '360'
                ? 'bg-purple-600 text-white shadow-md'
                : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
            }`}
          >
            <Layers className="w-4 h-4" />
            <span>360°</span>
            {rotationFrames.length >= 2 && (
              <span className="px-1.5 py-0.5 rounded-full text-[10px] bg-purple-700 text-purple-100 font-mono">
                {rotationFrames.length}
              </span>
            )}
          </button>

          {/* Photo Gallery Tab */}
          <button
            type="button"
            onClick={() => {
              hasUserChangedTabRef.current = true;
              setActiveView('GALLERY');
            }}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition ${
              activeView === 'GALLERY'
                ? 'bg-blue-600 text-white shadow-md'
                : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
            }`}
          >
            <ImageIcon className="w-4 h-4" />
            <span>Photos</span>
            <span className="px-1.5 py-0.5 rounded-full text-[10px] bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300 font-mono">
              {photos.length}
            </span>
          </button>

          {/* Video Player Tab */}
          <button
            type="button"
            onClick={() => {
              hasUserChangedTabRef.current = true;
              setActiveView('VIDEO');
            }}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition ${
              activeView === 'VIDEO'
                ? 'bg-rose-600 text-white shadow-md'
                : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
            }`}
          >
            <Video className="w-4 h-4" />
            <span>Vidéo</span>
            {videos.length > 0 && (
              <span className="px-1.5 py-0.5 rounded-full text-[10px] bg-rose-700 text-rose-100 font-mono">
                {videos.length}
              </span>
            )}
          </button>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={fetchMedia}
            disabled={isLoading}
            className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 transition"
            title="Rafraîchir les médias"
          >
            <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
          </button>

          {canManage && (
            <button
              type="button"
              onClick={() => openUploadModalWithTab(activeView === 'VIDEO' ? 'VIDEO' : (activeView === '360' ? '360' : 'PHOTOS'))}
              className="flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white shadow-sm hover:shadow-md transition active:scale-95"
            >
              <Plus className="w-4 h-4" />
              <span>Ajouter photos / vidéo</span>
            </button>
          )}
        </div>
      </div>

      {/* Empty State when no media exists at all */}
      {!hasAnyMedia && !isLoading && (
        <div className="p-12 text-center bg-white dark:bg-slate-900 rounded-2xl border border-dashed border-slate-200 dark:border-slate-800 shadow-sm">
          <div className="w-16 h-16 mx-auto mb-4 rounded-3xl bg-blue-50 dark:bg-blue-950/50 text-blue-600 dark:text-blue-400 flex items-center justify-center">
            <Camera className="w-8 h-8" />
          </div>
          <h3 className="text-base font-bold text-slate-900 dark:text-white mb-1">
            Aucune photo ou vidéo enregistrée pour ce véhicule.
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto mb-6">
            Enrichissez le dossier de votre véhicule avec des photographies par angle, une séquence continue à 360 degrés ou une vidéo d'inspection.
          </p>

          {canManage && (
            <div className="flex flex-wrap items-center justify-center gap-3">
              <button
                type="button"
                onClick={() => openUploadModalWithTab('PHOTOS')}
                className="flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white shadow transition active:scale-95"
              >
                <ImageIcon className="w-4 h-4" />
                <span>Ajouter des photos</span>
              </button>

              <button
                type="button"
                onClick={() => openUploadModalWithTab('360')}
                className="flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold bg-purple-600 hover:bg-purple-500 text-white shadow transition active:scale-95"
              >
                <Layers className="w-4 h-4" />
                <span>Ajouter une séquence 360°</span>
              </button>

              <button
                type="button"
                onClick={() => openUploadModalWithTab('VIDEO')}
                className="flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold bg-rose-600 hover:bg-rose-500 text-white shadow transition active:scale-95"
              >
                <Video className="w-4 h-4" />
                <span>Ajouter une vidéo</span>
              </button>
            </div>
          )}
        </div>
      )}

      {/* Main Content Area */}
      {hasAnyMedia && (
        <div>
          {activeView === '360' && (
            <div className="space-y-4">
              <Vehicle360Viewer frames={rotationFrames} vehicleName={vehicleName} />

              {rotationFrames.length >= 2 && (
                <div className="flex flex-col sm:flex-row sm:items-center justify-between text-xs text-slate-500 dark:text-slate-400 px-2 gap-2">
                  <span>
                    Contrôles : Cliquez et glissez la souris pour faire pivoter • Flèches gauche/droite pour un contrôle pas-à-pas • Espace pour lecture/pause
                  </span>
                  <span className="font-medium text-slate-700 dark:text-slate-300 shrink-0">
                    {rotationFrames.length} cliché(s) en rotation
                  </span>
                </div>
              )}
            </div>
          )}

          {activeView === 'GALLERY' && (
            <VehicleGallery
              photos={photos}
              canManage={canManage}
              onDelete={handleDeleteMedia}
              onUpdateMetadata={handleUpdateMetadata}
            />
          )}

          {activeView === 'VIDEO' && (
            <div className="space-y-4">
              {videos.length === 0 ? (
                <div className="p-12 text-center bg-slate-50 dark:bg-slate-900/40 rounded-2xl border border-dashed border-slate-200 dark:border-slate-800">
                  <div className="w-14 h-14 mx-auto mb-3 rounded-2xl bg-rose-50 dark:bg-rose-950/50 text-rose-600 dark:text-rose-400 flex items-center justify-center">
                    <Film className="w-7 h-7" />
                  </div>
                  <h4 className="text-sm font-semibold text-slate-900 dark:text-white mb-1">
                    Aucune vidéo enregistrée pour ce véhicule
                  </h4>
                  <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto mb-4">
                    Vous pouvez téléverser une courte vidéo de présentation ou d’inspection au format MP4 ou WebM (max 100 Mo).
                  </p>
                  {canManage && (
                    <button
                      type="button"
                      onClick={() => openUploadModalWithTab('VIDEO')}
                      className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold bg-rose-600 hover:bg-rose-500 text-white shadow-sm transition"
                    >
                      <Plus className="w-4 h-4" />
                      <span>Téléverser une vidéo</span>
                    </button>
                  )}
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {videos.map((vid) => (
                    <VehicleVideoPlayer
                      key={vid.id}
                      video={vid}
                      canDelete={canManage}
                      onDelete={handleDeleteMedia}
                    />
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Upload Modal */}
      <VehicleMediaUploadModal
        isOpen={isUploadModalOpen}
        onClose={() => setIsUploadModalOpen(false)}
        vehicleId={vehicle.id}
        vehicleName={vehicleName}
        onSuccess={() => {
          fetchMedia();
          if (onRefreshVehicle) onRefreshVehicle();
        }}
      />
    </div>
  );
};
