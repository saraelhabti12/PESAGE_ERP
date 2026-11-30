import React, { useState, useRef, useEffect, useCallback } from 'react';
import { VehicleMedia } from '@/types/vehicles';
import {
  Video,
  Trash2,
  Download,
  AlertCircle,
  FileVideo,
  Play,
  Pause,
  RotateCcw,
  Volume2,
  VolumeX,
  Maximize,
  RefreshCw,
} from 'lucide-react';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { getAuthenticatedMediaUrl } from '@/lib/api';

interface VehicleVideoPlayerProps {
  video: VehicleMedia;
  canDelete?: boolean;
  onDelete?: (mediaId: number) => Promise<void>;
  className?: string;
}

export const VehicleVideoPlayer: React.FC<VehicleVideoPlayerProps> = ({
  video,
  canDelete = false,
  onDelete,
  className = '',
}) => {
  const [isLoading, setIsLoading] = useState(true);
  const [isPlaying, setIsPlaying] = useState(false);
  const [isBuffering, setIsBuffering] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [duration, setDuration] = useState(0);
  const [currentTime, setCurrentTime] = useState(0);
  const [hasError, setHasError] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [isDeleting, setIsDeleting] = useState(false);
  const [showConfirmDelete, setShowConfirmDelete] = useState(false);

  const videoRef = useRef<HTMLVideoElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const videoUrl = getAuthenticatedMediaUrl(video.url);
  const downloadUrl = getAuthenticatedMediaUrl(video.download_url);

  const formatFileSize = (bytes: number): string => {
    if (!bytes || bytes === 0) return '0 Mo';
    const mb = bytes / (1024 * 1024);
    return `${mb.toFixed(1)} Mo`;
  };

  const formatTime = (seconds: number): string => {
    if (!seconds || isNaN(seconds) || seconds < 0) return '00:00';
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  // Video event handlers
  const handleLoadedMetadata = () => {
    if (videoRef.current) {
      setDuration(videoRef.current.duration || 0);
      setIsLoading(false);
    }
  };

  const handleCanPlay = () => {
    setIsLoading(false);
    setIsBuffering(false);
  };

  const handleWaiting = () => {
    setIsBuffering(true);
  };

  const handlePlaying = () => {
    setIsLoading(false);
    setIsBuffering(false);
    setIsPlaying(true);
  };

  const handlePause = () => {
    setIsPlaying(false);
  };

  const handleEnded = () => {
    setIsPlaying(false);
  };

  const handleTimeUpdate = () => {
    if (videoRef.current) {
      setCurrentTime(videoRef.current.currentTime);
    }
  };

  const handleError = () => {
    setIsLoading(false);
    setIsBuffering(false);
    setHasError(true);

    if (videoRef.current?.error) {
      const code = videoRef.current.error.code;
      switch (code) {
        case MediaError.MEDIA_ERR_ABORTED:
          setErrorMessage('La lecture a été interrompue.');
          break;
        case MediaError.MEDIA_ERR_NETWORK:
          setErrorMessage('Erreur réseau lors de la récupération du flux vidéo.');
          break;
        case MediaError.MEDIA_ERR_DECODE:
          setErrorMessage('Erreur lors du décodage de la vidéo (codec non supporté).');
          break;
        case MediaError.MEDIA_ERR_SRC_NOT_SUPPORTED:
          setErrorMessage('Le format vidéo ou la source est incompatible avec votre navigateur.');
          break;
        default:
          setErrorMessage('Impossible de lire le fichier vidéo.');
      }
    } else {
      setErrorMessage('Le fichier vidéo est indisponible ou inaccessible.');
    }
  };

  // Safety timer: after 4s, clear blocking loading state so UI controls remain accessible
  useEffect(() => {
    const timer = setTimeout(() => {
      setIsLoading(false);
    }, 4000);
    return () => clearTimeout(timer);
  }, [videoUrl]);

  const togglePlay = useCallback(() => {
    if (!videoRef.current) return;
    if (videoRef.current.paused || videoRef.current.ended) {
      videoRef.current.play().catch(() => {
        // Handled by onError
      });
    } else {
      videoRef.current.pause();
    }
  }, []);

  const toggleMute = () => {
    if (!videoRef.current) return;
    videoRef.current.muted = !videoRef.current.muted;
    setIsMuted(videoRef.current.muted);
  };

  const handleSeek = (e: React.ChangeEvent<HTMLInputElement>) => {
    const newTime = parseFloat(e.target.value);
    setCurrentTime(newTime);
    if (videoRef.current) {
      videoRef.current.currentTime = newTime;
    }
  };

  const handleRetry = () => {
    setHasError(false);
    setErrorMessage('');
    setIsLoading(true);
    if (videoRef.current) {
      videoRef.current.load();
    }
  };

  const handleFullscreen = () => {
    if (!containerRef.current) return;
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(() => {});
    } else {
      containerRef.current.requestFullscreen().catch(() => {});
    }
  };

  const handleDelete = async () => {
    if (!onDelete) return;
    try {
      setIsDeleting(true);
      await onDelete(video.id);
      setShowConfirmDelete(false);
    } catch {
      // Handled by parent notification
    } finally {
      setIsDeleting(false);
    }
  };

  const progressPercent = duration > 0 ? (currentTime / duration) * 100 : 0;

  return (
    <div
      ref={containerRef}
      className={`rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-sm flex flex-col ${className}`}
    >
      {/* Video Viewport Area */}
      <div className="relative aspect-video bg-black flex items-center justify-center group overflow-hidden select-none">
        {hasError ? (
          <div className="p-8 text-center text-slate-400 max-w-sm">
            <AlertCircle className="w-10 h-10 mx-auto mb-2 text-rose-500" />
            <p className="text-sm font-semibold text-white mb-1">Impossible de charger la vidéo</p>
            <p className="text-xs text-slate-400 mb-4">{errorMessage || 'Fichier indisponible ou format non supporté.'}</p>
            <button
              type="button"
              onClick={handleRetry}
              className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold bg-white/10 hover:bg-white/20 text-white transition"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Réessayer la lecture</span>
            </button>
          </div>
        ) : (
          <>
            <video
              ref={videoRef}
              src={videoUrl}
              playsInline
              preload="metadata"
              className="w-full h-full object-contain cursor-pointer"
              onClick={togglePlay}
              onLoadedMetadata={handleLoadedMetadata}
              onCanPlay={handleCanPlay}
              onWaiting={handleWaiting}
              onPlaying={handlePlaying}
              onPause={handlePause}
              onEnded={handleEnded}
              onTimeUpdate={handleTimeUpdate}
              onError={handleError}
            >
              Votre navigateur ne supporte pas la lecture de vidéos HTML5.
            </video>

            {/* Non-blocking loading / buffering spinner */}
            {(isLoading || isBuffering) && (
              <div className="absolute inset-0 flex flex-col items-center justify-center bg-black/40 backdrop-blur-xs pointer-events-none">
                <div className="w-10 h-10 border-4 border-rose-500/30 border-t-rose-500 rounded-full animate-spin mb-2" />
                <span className="text-xs text-white/80 font-medium">
                  {isBuffering ? 'Mise en mémoire tampon...' : 'Chargement de la vidéo...'}
                </span>
              </div>
            )}

            {/* Center Play Button Overlay when paused */}
            {!isPlaying && !isLoading && !hasError && (
              <button
                type="button"
                onClick={togglePlay}
                className="absolute inset-0 m-auto w-14 h-14 rounded-full bg-rose-600/90 hover:bg-rose-600 text-white flex items-center justify-center shadow-xl transition transform hover:scale-110 active:scale-95"
                title="Lancer la lecture"
                aria-label="Lancer la lecture"
              >
                <Play className="w-6 h-6 ml-0.5 fill-current" />
              </button>
            )}

            {/* Quick Hover Controls Bar */}
            <div className="absolute bottom-0 inset-x-0 p-3 bg-gradient-to-t from-black/80 via-black/40 to-transparent flex items-center justify-between text-white opacity-0 group-hover:opacity-100 transition-opacity">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={togglePlay}
                  className="p-1.5 rounded-lg hover:bg-white/20 transition"
                  title={isPlaying ? 'Pause' : 'Lecture'}
                >
                  {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4 fill-current" />}
                </button>

                <button
                  type="button"
                  onClick={toggleMute}
                  className="p-1.5 rounded-lg hover:bg-white/20 transition"
                  title={isMuted ? 'Activer le son' : 'Couper le son'}
                >
                  {isMuted ? <VolumeX className="w-4 h-4 text-rose-400" /> : <Volume2 className="w-4 h-4" />}
                </button>

                <span className="text-[11px] font-mono text-slate-300 ml-1">
                  {formatTime(currentTime)} / {formatTime(duration)}
                </span>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleFullscreen}
                  className="p-1.5 rounded-lg hover:bg-white/20 transition"
                  title="Plein écran"
                >
                  <Maximize className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Top Video Progress Bar */}
            <div className="absolute top-0 inset-x-0 h-1 bg-white/20">
              <div
                className="h-full bg-rose-500 transition-all duration-150"
                style={{ width: `${progressPercent}%` }}
              />
            </div>
          </>
        )}
      </div>

      {/* Progress Scrubber (Below viewport for easy scrubbing) */}
      {!hasError && duration > 0 && (
        <div className="px-4 pt-3 pb-1 bg-slate-50 dark:bg-slate-950 border-t border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-3">
            <span className="text-[10px] font-mono text-slate-500">{formatTime(currentTime)}</span>
            <input
              type="range"
              min={0}
              max={duration || 100}
              step={0.1}
              value={currentTime}
              onChange={handleSeek}
              className="w-full h-1.5 bg-slate-200 dark:bg-slate-800 rounded-lg appearance-none cursor-pointer accent-rose-600"
              aria-label="Position de lecture vidéo"
            />
            <span className="text-[10px] font-mono text-slate-500">{formatTime(duration)}</span>
          </div>
        </div>
      )}

      {/* Video Details Bar */}
      <div className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-t border-slate-100 dark:border-slate-800">
        <div className="flex items-start gap-3 min-w-0">
          <div className="p-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/50 text-rose-600 dark:text-rose-400 shrink-0">
            <FileVideo className="w-5 h-5" />
          </div>
          <div className="min-w-0">
            <h4 className="text-sm font-semibold text-slate-900 dark:text-white truncate" title={video.filename}>
              {video.caption || video.filename}
            </h4>
            <div className="flex items-center gap-3 text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              <span>{video.filename}</span>
              <span>•</span>
              <span>{formatFileSize(video.file_size)}</span>
              <span>•</span>
              <span className="uppercase">{video.file_type.replace('video/', '')}</span>
              {duration > 0 && (
                <>
                  <span>•</span>
                  <span>{formatTime(duration)}</span>
                </>
              )}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <a
            href={downloadUrl}
            download={video.filename}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 transition"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Télécharger</span>
          </a>

          {canDelete && onDelete && (
            <button
              type="button"
              onClick={() => setShowConfirmDelete(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-rose-200 dark:border-rose-900/50 text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/30 transition"
              title="Supprimer la vidéo"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Supprimer</span>
            </button>
          )}
        </div>
      </div>

      <ConfirmDialog
        isOpen={showConfirmDelete}
        title="Supprimer la vidéo du véhicule"
        message={`Êtes-vous sûr de vouloir supprimer définitivement la vidéo "${video.filename}" ? Cette action est irréversible.`}
        confirmText="Supprimer définitivement"
        cancelText="Annuler"
        variant="danger"
        isLoading={isDeleting}
        onConfirm={handleDelete}
        onClose={() => setShowConfirmDelete(false)}
      />
    </div>
  );
};
