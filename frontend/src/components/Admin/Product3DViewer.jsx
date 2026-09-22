import React, { useEffect, useRef, useState } from "react";
import "@google/model-viewer";
import { IconButton, CircularProgress, Tooltip } from "@mui/material";
import { RotateCcw, Download, Maximize2, AlertTriangle } from "lucide-react";

function Product3DViewer({ urlGlb }) {
  const viewerRef = useRef(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [autoRotate, setAutoRotate] = useState(true);

  useEffect(() => {
    setLoading(true);
    setError(false);
  }, [urlGlb]);

  useEffect(() => {
    const viewer = viewerRef.current;
    if (!viewer) return;

    const handleLoad = () => setLoading(false);
    const handleError = () => {
      setLoading(false);
      setError(true);
    };

    viewer.addEventListener("load", handleLoad);
    viewer.addEventListener("error", handleError);

    return () => {
      viewer.removeEventListener("load", handleLoad);
      viewer.removeEventListener("error", handleError);
    };
  }, [urlGlb]);

  const handleFullscreen = () => {
    viewerRef.current?.requestFullscreen?.();
  };

  const handleResetCamera = () => {
    if (viewerRef.current) {
      viewerRef.current.cameraOrbit = "0deg 75deg 105%";
    }
  };

  if (!urlGlb) return null;

  return (
    <div className="relative w-full aspect-square rounded-2xl overflow-hidden border border-gray-200 bg-gradient-to-b from-gray-50 to-gray-100">
      {/* Loader */}
      {loading && !error && (
        <div className="absolute inset-0 z-10 flex flex-col items-center justify-center gap-3 bg-white/80 backdrop-blur-sm">
          <CircularProgress size={36} thickness={4} />
          <span className="text-sm text-gray-500 font-medium">
            Chargement du modèle 3D...
          </span>
        </div>
      )}

      {/* Erreur */}
      {error && (
        <div className="absolute inset-0 z-10 flex flex-col items-center justify-center gap-2 bg-white">
          <AlertTriangle className="text-red-500" size={32} />
          <span className="text-sm text-gray-600 font-medium">
            Impossible de charger le modèle 3D
          </span>
        </div>
      )}

      {/* Visualiseur */}
      <model-viewer
        ref={viewerRef}
        src={urlGlb}
        alt="Modèle 3D du produit"
        camera-controls
        auto-rotate={autoRotate ? true : undefined}
        auto-rotate-delay="0"
        rotation-per-second="18deg"
        shadow-intensity="1.2"
        exposure="1"
        environment-image="neutral"
        interaction-prompt="none"
        style={{
          width: "100%",
          height: "100%",
          "--poster-color": "transparent",
        }}
      />

      {/* Barre d'actions */}
      {!loading && !error && (
        <div className="absolute bottom-3 right-3 z-10 flex gap-2 bg-white/90 backdrop-blur-sm rounded-full px-2 py-1 shadow-md">
          <Tooltip title={autoRotate ? "Arrêter la rotation" : "Rotation auto"}>
            <IconButton
              size="small"
              onClick={() => setAutoRotate((prev) => !prev)}
              className={autoRotate ? "!text-blue-600" : "!text-gray-500"}
            >
              <RotateCcw size={18} />
            </IconButton>
          </Tooltip>

          <Tooltip title="Réinitialiser la vue">
            <IconButton size="small" onClick={handleResetCamera} className="!text-gray-500">
              <Maximize2 size={18} />
            </IconButton>
          </Tooltip>

          <Tooltip title="Télécharger le modèle (.glb)">
            <IconButton
              size="small"
              component="a"
              href={urlGlb}
              download
              className="!text-gray-500"
            >
              <Download size={18} />
            </IconButton>
          </Tooltip>
        </div>
      )}
    </div>
  );
}

export default Product3DViewer;