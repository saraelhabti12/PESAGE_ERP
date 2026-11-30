import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { VehicleMedia } from '@/types/vehicles';
import { getAuthenticatedMediaUrl } from '@/lib/api';
import {
  RotateCcw,
  Play,
  Pause,
  ChevronLeft,
  ChevronRight,
  Maximize2,
  Minimize2,
  Layers,
  Sparkles,
  Info,
  AlertCircle,
  RefreshCw,
} from 'lucide-react';

interface Vehicle360ViewerProps {
  frames: VehicleMedia[];
  vehicleName?: string;
  className?: string;
}

export const Vehicle360Viewer: React.FC<Vehicle360ViewerProps> = ({
  frames,
  vehicleName = 'Véhicule',
  className = '',
}) => {
  // Sort frames strictly by sequence_order, memoized so reference remains stable across renders
  const sortedFrames = useMemo(() => {
    return [...frames].sort((a, b) => (a.sequence_order || 0) - (b.sequence_order || 0));
  }, [frames]);

  const totalFrames = sortedFrames.length;

  // Stable sequence signature: only changes if frame IDs or sequence order actually change
  const framesSignature = useMemo(() => {
    return sortedFrames.map((f) => `${f.id}:${f.sequence_order}:${f.url}`).join('|');
  }, [sortedFrames]);

  const [currentIndex, setCurrentIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [playbackSpeed, setPlaybackSpeed] = useState<'0.5x' | '1x' | '2x'>('1x');
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [loadedFrameIds, setLoadedFrameIds] = useState<Set<number>>(() => new Set());
  const [failedFrameIds, setFailedFrameIds] = useState<Set<number>>(() => new Set());
  const [isInitialReady, setIsInitialReady] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [showThumbnails, setShowThumbnails] = useState(true);

  const containerRef = useRef<HTMLDivElement>(null);
  const thumbnailsRef = useRef<HTMLDivElement>(null);
  const dragStartXRef = useRef<number>(0);
  const dragStartIndexRef = useRef<number>(0);
  const autoplayTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Target full 360° revolution duration in ms:
  // 1x = ~12s (normal), 0.5x = ~24s (half speed, slower), 2x = ~6s (double speed, faster)
  const SPEED_DURATIONS: Record<'0.5x' | '1x' | '2x', number> = {
    '0.5x': 24000,
    '1x': 12000,
    '2x': 6000,
  };

  // Reset playback and index ONLY when the actual frame sequence changes
  useEffect(() => {
    setIsPlaying(false);
    setCurrentIndex(0);
    setLoadedFrameIds(new Set());
    setFailedFrameIds(new Set());
    setIsInitialReady(false);
    if (autoplayTimerRef.current) {
      clearInterval(autoplayTimerRef.current);
      autoplayTimerRef.current = null;
    }
  }, [framesSignature]);

  // Clean up animation if tab loses visibility or window is minimized
  useEffect(() => {
    const handleVisibilityChange = () => {
      if (document.hidden) {
        setIsPlaying(false);
      }
    };
    document.addEventListener('visibilitychange', handleVisibilityChange);
    return () => {
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, []);

  // Preload all frames for smooth rotation with guaranteed completion
  useEffect(() => {
    if (totalFrames === 0) {
      setIsInitialReady(true);
      return;
    }

    let isMounted = true;
    const loaded = new Set<number>();
    const failed = new Set<number>();

    // Safety timeout: after 2.5s, always dismiss blocking spinner so user is NEVER trapped in infinite loading
    const safetyTimer = setTimeout(() => {
      if (isMounted) {
        setIsInitialReady(true);
      }
    }, 2500);

    sortedFrames.forEach((frame) => {
      const img = new Image();
      const frameUrl = getAuthenticatedMediaUrl(frame.url);

      const onDone = (success: boolean) => {
        if (!isMounted) return;
        if (success) {
          loaded.add(frame.id);
          setLoadedFrameIds(new Set(loaded));
        } else {
          failed.add(frame.id);
          setFailedFrameIds(new Set(failed));
        }

        // Ready as soon as first frame is loaded, or at least 2 frames ready
        if (loaded.has(sortedFrames[0]?.id) || loaded.size >= Math.min(totalFrames, 2)) {
          setIsInitialReady(true);
        }
      };

      img.onload = () => onDone(true);
      img.onerror = () => onDone(false);
      img.src = frameUrl;

      // Check if browser already has it cached
      if (img.complete && img.naturalWidth > 0) {
        onDone(true);
      }
    });

    return () => {
      isMounted = false;
      clearTimeout(safetyTimer);
    };
  }, [framesSignature, sortedFrames, totalFrames]);

  // Next / Previous frame navigation
  const nextFrame = useCallback(() => {
    setCurrentIndex((prev) => (prev + 1) % totalFrames);
  }, [totalFrames]);

  const prevFrame = useCallback(() => {
    setCurrentIndex((prev) => (prev - 1 + totalFrames) % totalFrames);
  }, [totalFrames]);

  // Autoplay loop: strictly manages a single active timer, immediately applies speed changes, and cleans up on unmount/pause
  useEffect(() => {
    if (autoplayTimerRef.current) {
      clearInterval(autoplayTimerRef.current);
      autoplayTimerRef.current = null;
    }

    if (isPlaying && totalFrames > 1) {
      const targetRevolutionMs = SPEED_DURATIONS[playbackSpeed] || 12000;
      // Delay per frame so that 1 full revolution takes exactly targetRevolutionMs
      const frameDelay = Math.max(50, Math.round(targetRevolutionMs / totalFrames));

      autoplayTimerRef.current = setInterval(() => {
        setCurrentIndex((prev) => (prev + 1) % totalFrames);
      }, frameDelay);
    }

    return () => {
      if (autoplayTimerRef.current) {
        clearInterval(autoplayTimerRef.current);
        autoplayTimerRef.current = null;
      }
    };
  }, [isPlaying, totalFrames, playbackSpeed]);

  // Scroll active thumbnail into view
  useEffect(() => {
    if (!thumbnailsRef.current) return;
    const activeEl = thumbnailsRef.current.children[currentIndex] as HTMLElement | undefined;
    if (activeEl) {
      activeEl.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' });
    }
  }, [currentIndex]);

  // Keyboard navigation
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!containerRef.current) return;
      if (e.key === 'ArrowLeft') {
        setIsPlaying(false);
        prevFrame();
      } else if (e.key === 'ArrowRight') {
        setIsPlaying(false);
        nextFrame();
      } else if (e.key === ' ') {
        e.preventDefault();
        setIsPlaying((prev) => !prev);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [nextFrame, prevFrame]);

  // Mouse & Touch Drag Handlers
  const handleDragStart = (clientX: number) => {
    setIsPlaying(false);
    setIsDragging(true);
    dragStartXRef.current = clientX;
    dragStartIndexRef.current = currentIndex;
  };

  const handleDragMove = (clientX: number) => {
    if (!isDragging || totalFrames <= 1) return;
    const deltaX = clientX - dragStartXRef.current;
    // 15 pixels of drag per frame rotation
    const sensitivity = 15;
    const frameOffset = Math.floor(deltaX / sensitivity);
    const newIndex = (dragStartIndexRef.current - frameOffset) % totalFrames;
    const normalizedIndex = (newIndex + totalFrames) % totalFrames;
    setCurrentIndex(normalizedIndex);
  };

  const handleDragEnd = () => {
    setIsDragging(false);
  };

  // Fullscreen toggle
  const toggleFullscreen = () => {
    if (!containerRef.current) return;
    if (!isFullscreen) {
      if (containerRef.current.requestFullscreen) {
        containerRef.current.requestFullscreen();
      }
      setIsFullscreen(true);
    } else {
      if (document.exitFullscreen) {
        document.exitFullscreen();
      }
      setIsFullscreen(false);
    }
  };

  useEffect(() => {
    const handleFullscreenChange = () => {
      setIsFullscreen(Boolean(document.fullscreenElement));
    };
    document.addEventListener('fullscreenchange', handleFullscreenChange);
    return () => document.removeEventListener('fullscreenchange', handleFullscreenChange);
  }, []);

  // Not enough frames for rotation
  if (totalFrames < 2) {
    return (
      <div className={`p-8 text-center bg-slate-50 dark:bg-slate-900/60 rounded-2xl border border-slate-200 dark:border-slate-800 ${className}`}>
        <div className="w-14 h-14 mx-auto mb-4 rounded-2xl bg-purple-100 dark:bg-purple-950/60 flex items-center justify-center text-purple-600 dark:text-purple-400">
          <Layers className="w-7 h-7" />
        </div>
        <h4 className="text-base font-semibold text-slate-900 dark:text-white mb-2">
          Séquence 360° non configurée
        </h4>
        <p className="text-sm text-slate-500 dark:text-slate-400 max-w-md mx-auto mb-4">
          La vue 360° interactive requiert au moins 2 photos consécutives prises autour du véhicule (12 à 24 clichés ordonnés recommandés pour une rotation continue et fluide).
        </p>
        <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium bg-purple-50 dark:bg-purple-950/30 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-900">
          <Info className="w-4 h-4" />
          {totalFrames} photo(s) enregistrée(s). Utilisez le bouton « Ajouter photos / vidéo » pour téléverser votre séquence ordonnée.
        </div>
      </div>
    );
  }

  const currentFrame = sortedFrames[currentIndex];
  const currentImageUrl = currentFrame ? getAuthenticatedMediaUrl(currentFrame.url) : '';
  const angleDegrees = Math.round((currentIndex / totalFrames) * 360);
  const isLoading = !isInitialReady;
  const isCurrentFrameFailed = currentFrame ? failedFrameIds.has(currentFrame.id) : false;

  return (
    <div
      ref={containerRef}
      className={`relative select-none overflow-hidden rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-950 text-white shadow-xl ${
        isFullscreen ? 'fixed inset-0 z-50 rounded-none' : ''
      } ${className}`}
      tabIndex={0}
      role="region"
      aria-label={`Vue interactive 360 degrés de ${vehicleName}`}
    >
      {/* Top Header Badge */}
      <div className="absolute top-4 left-4 right-4 z-20 flex items-center justify-between pointer-events-none">
        <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-900/80 backdrop-blur-md border border-white/10 text-xs font-medium text-white shadow-lg pointer-events-auto">
          <Sparkles className="w-3.5 h-3.5 text-blue-400 animate-pulse" />
          <span>Vue 360° Interactive</span>
          <span className="text-slate-400">•</span>
          <span className="text-blue-300 font-semibold">{angleDegrees}°</span>
          <span className="text-slate-500">({currentIndex + 1}/{totalFrames})</span>
        </div>

        <div className="flex items-center gap-2 pointer-events-auto">
          <button
            type="button"
            onClick={() => setShowThumbnails((prev) => !prev)}
            className={`p-2 rounded-full backdrop-blur-md border border-white/10 text-white transition ${
              showThumbnails ? 'bg-blue-600/80 hover:bg-blue-600' : 'bg-slate-900/80 hover:bg-slate-800'
            }`}
            title={showThumbnails ? 'Masquer la bande de clichés' : 'Afficher la bande de clichés'}
            aria-label="Afficher la bande de clichés"
          >
            <Layers className="w-4 h-4" />
          </button>

          <button
            type="button"
            onClick={toggleFullscreen}
            className="p-2 rounded-full bg-slate-900/80 backdrop-blur-md border border-white/10 text-white hover:bg-slate-800 transition"
            title={isFullscreen ? 'Quitter le plein écran' : 'Plein écran'}
            aria-label="Mode plein écran"
          >
            {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Short sequence guidance notice (when only 2 or 3 photos are available) */}
      {totalFrames >= 2 && totalFrames <= 3 && (
        <div className="absolute top-16 left-4 right-4 z-20 flex items-start gap-2.5 p-3 rounded-xl bg-amber-950/85 backdrop-blur-md border border-amber-500/40 text-amber-200 text-xs shadow-lg">
          <Info className="w-4 h-4 shrink-0 text-amber-400 mt-0.5" />
          <div className="flex-1">
            <span className="font-semibold text-amber-300">Séquence courte ({totalFrames} clichés) :</span>{' '}
            la rotation produit un défilement angulaire. Pour une rotation continue et fluide, téléversez une séquence de 12 à 24 clichés capturés à intervalles réguliers autour du véhicule.
          </div>
        </div>
      )}

      {/* Main Image Display / Drag Area */}
      <div
        className="relative w-full h-[360px] sm:h-[450px] md:h-[500px] flex items-center justify-center cursor-grab active:cursor-grabbing bg-gradient-to-b from-slate-900 via-slate-950 to-black overflow-hidden"
        onMouseDown={(e) => handleDragStart(e.clientX)}
        onMouseMove={(e) => handleDragMove(e.clientX)}
        onMouseUp={handleDragEnd}
        onMouseLeave={handleDragEnd}
        onTouchStart={(e) => handleDragStart(e.touches[0].clientX)}
        onTouchMove={(e) => handleDragMove(e.touches[0].clientX)}
        onTouchEnd={handleDragEnd}
      >
        {/* Non-blocking initial loading spinner */}
        {isLoading && (
          <div className="absolute inset-0 z-10 flex flex-col items-center justify-center bg-slate-950/70 backdrop-blur-sm pointer-events-none transition-opacity duration-300">
            <div className="w-10 h-10 border-4 border-blue-500/20 border-t-blue-500 rounded-full animate-spin mb-3" />
            <p className="text-xs text-slate-300">
              Préparation de la rotation 360° ({loadedFrameIds.size}/{totalFrames})...
            </p>
          </div>
        )}

        {/* Failed image fallback banner */}
        {isCurrentFrameFailed && (
          <div className="absolute inset-0 z-10 flex flex-col items-center justify-center bg-slate-950/80 p-6 text-center">
            <AlertCircle className="w-10 h-10 text-rose-500 mb-2" />
            <p className="text-sm font-semibold text-white mb-1">Cliché non disponible</p>
            <p className="text-xs text-slate-400 max-w-sm mb-4">
              Le fichier image pour cet angle est temporairement inaccessible.
            </p>
            <button
              type="button"
              onClick={nextFrame}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white transition"
            >
              <ChevronRight className="w-3.5 h-3.5" />
              <span>Angle suivant</span>
            </button>
          </div>
        )}

        {/* Main 360 image (retained across angle steps for smooth zero-flicker transitions) */}
        {currentImageUrl ? (
          <img
            src={currentImageUrl}
            alt={`${vehicleName} à l'angle ${angleDegrees}° (vue ${currentIndex + 1} sur ${totalFrames})`}
            className="w-full h-full object-contain pointer-events-none select-none transition-none"
            draggable={false}
            onLoad={() => {
              if (currentFrame) {
                setLoadedFrameIds((prev) => new Set([...prev, currentFrame.id]));
                setIsInitialReady(true);
              }
            }}
            onError={() => {
              if (currentFrame) {
                setFailedFrameIds((prev) => new Set([...prev, currentFrame.id]));
                setIsInitialReady(true);
              }
            }}
          />
        ) : null}

        {/* Floating Rotation Drag Indicator Prompt */}
        {!isDragging && !isPlaying && isInitialReady && (
          <div className="absolute bottom-24 sm:bottom-28 left-1/2 -translate-x-1/2 px-4 py-1.5 rounded-full bg-black/60 backdrop-blur-md border border-white/10 text-xs text-slate-300 pointer-events-none flex items-center gap-2 shadow-lg animate-pulse">
            <RotateCcw className="w-3.5 h-3.5 text-blue-400" />
            <span>Glissez horizontalement pour faire tourner le véhicule</span>
          </div>
        )}
      </div>

      {/* Thumbnails Filmstrip (Optional quick angle picker) */}
      {showThumbnails && totalFrames > 1 && (
        <div className="relative px-4 py-2 bg-black/70 border-t border-white/10 z-20">
          <div
            ref={thumbnailsRef}
            className="flex items-center gap-2 overflow-x-auto py-1 scrollbar-thin scrollbar-thumb-slate-700"
          >
            {sortedFrames.map((frame, idx) => {
              const thumbUrl = getAuthenticatedMediaUrl(frame.url);
              const isActive = idx === currentIndex;
              const angle = Math.round((idx / totalFrames) * 360);
              return (
                <button
                  key={frame.id}
                  type="button"
                  onClick={() => {
                    setIsPlaying(false);
                    setCurrentIndex(idx);
                  }}
                  className={`relative shrink-0 w-14 h-10 rounded-lg overflow-hidden border-2 transition ${
                    isActive
                      ? 'border-blue-500 ring-2 ring-blue-500/40 scale-105'
                      : 'border-white/10 opacity-60 hover:opacity-100 hover:border-white/40'
                  }`}
                  title={`Angle ${angle}° (Cliché #${idx + 1})`}
                >
                  <img src={thumbUrl} alt="" className="w-full h-full object-cover" loading="lazy" />
                  <span className="absolute bottom-0 inset-x-0 bg-black/70 text-[9px] font-mono text-center text-white py-0.2">
                    {angle}°
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Bottom Controls Bar */}
      <div className="relative z-20 p-4 bg-gradient-to-t from-black via-black/90 to-black/40 border-t border-white/5">
        <div className="flex flex-col gap-3 max-w-3xl mx-auto">
          {/* Progress / Scrubber Slider */}
          <div className="flex items-center gap-3">
            <span className="text-xs font-mono text-slate-400 w-10 text-right">0°</span>
            <input
              type="range"
              min={0}
              max={totalFrames - 1}
              value={currentIndex}
              onChange={(e) => {
                setIsPlaying(false);
                setCurrentIndex(Number(e.target.value));
              }}
              aria-label="Position dans la rotation 360 degrés"
              className="w-full h-1.5 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-blue-500 hover:accent-blue-400"
            />
            <span className="text-xs font-mono text-slate-400 w-10">360°</span>
          </div>

          {/* Buttons Row */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            {/* Playback Controls */}
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setIsPlaying(false);
                  prevFrame();
                }}
                className="p-2 rounded-xl bg-white/10 hover:bg-white/20 text-white transition active:scale-95"
                title="Angle précédent (Flèche Gauche)"
                aria-label="Angle précédent"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>

              <button
                type="button"
                onClick={() => setIsPlaying((prev) => !prev)}
                className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-medium transition active:scale-95 shadow-md ${
                  isPlaying
                    ? 'bg-amber-500 text-slate-950 font-semibold hover:bg-amber-400'
                    : 'bg-blue-600 text-white hover:bg-blue-500'
                }`}
                aria-label={isPlaying ? 'Mettre en pause la rotation automatique' : 'Lancer la rotation automatique'}
              >
                {isPlaying ? (
                  <>
                    <Pause className="w-4 h-4" />
                    <span>Pause</span>
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4" />
                    <span>Rotation auto</span>
                  </>
                )}
              </button>

              <button
                type="button"
                onClick={() => {
                  setIsPlaying(false);
                  nextFrame();
                }}
                className="p-2 rounded-xl bg-white/10 hover:bg-white/20 text-white transition active:scale-95"
                title="Angle suivant (Flèche Droite)"
                aria-label="Angle suivant"
              >
                <ChevronRight className="w-4 h-4" />
              </button>

              {/* Speed Selector */}
              <div className="flex items-center rounded-xl bg-white/5 border border-white/10 p-0.5 ml-1">
                {(['0.5x', '1x', '2x'] as const).map((spd) => (
                  <button
                    key={spd}
                    type="button"
                    onClick={() => setPlaybackSpeed(spd)}
                    className={`px-2 py-1 rounded-lg text-[10px] font-mono font-semibold transition ${
                      playbackSpeed === spd
                        ? 'bg-blue-600 text-white shadow'
                        : 'text-slate-400 hover:text-white'
                    }`}
                    title={`Vitesse de rotation : ${spd}`}
                  >
                    {spd}
                  </button>
                ))}
              </div>
            </div>

            {/* Frame Caption if available */}
            {currentFrame?.caption && (
              <div className="hidden sm:block text-xs text-slate-300 truncate max-w-xs italic">
                « {currentFrame.caption} »
              </div>
            )}

            {/* Reset to front */}
            <button
              type="button"
              onClick={() => {
                setIsPlaying(false);
                setCurrentIndex(0);
              }}
              className="text-xs text-slate-400 hover:text-white transition flex items-center gap-1.5 px-3 py-1.5 rounded-lg hover:bg-white/5"
              title="Revenir au premier cliché (0°)"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Face (0°)</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
