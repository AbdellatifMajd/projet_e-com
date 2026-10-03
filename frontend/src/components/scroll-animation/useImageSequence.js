import { useCallback, useEffect, useRef, useState } from "react";

export function getFrameUrl(index, framePath) {
  return `${framePath}${String(index + 1).padStart(4, "0")}.webp`;
}

/**
 * Loads an image sequence progressively. Independent of scrolling.
 * `preload(centerIndex)` re-prioritises loading around a frame.
 */
export default function useImageSequence({ frameCount, framePath, priorityCount = 20, concurrency = 6 }) {
  const imagesRef = useRef([]);
  const statusRef = useRef([]); // 0 idle, 1 loading, 2 done, 3 failed
  const centerRef = useRef(0);
  const activeRef = useRef(0);
  const aliveRef = useRef(true);
  const [loadedCount, setLoadedCount] = useState(0);
  const [isReady, setIsReady] = useState(false);
  const [error, setError] = useState(null);
  const loadedRef = useRef(0);

  const pump = useCallback(() => {
    if (!aliveRef.current) return;
    while (activeRef.current < concurrency) {
      let best = -1;
      let bestDist = Infinity;
      for (let i = 0; i < frameCount; i++) {
        if (statusRef.current[i] === 0) {
          const d = Math.abs(i - centerRef.current);
          if (d < bestDist) { bestDist = d; best = i; }
        }
      }
      if (best === -1) return;
      statusRef.current[best] = 1;
      activeRef.current++;
      const img = new Image();
      img.decoding = "async";
      const finish = async (ok) => {
        if (ok) {
          try { if ("decode" in img) await img.decode(); } catch { /* non fatal */ }
          imagesRef.current[best] = img;
          loadedRef.current++;
          setLoadedCount(loadedRef.current);
          if (best < priorityCount || loadedRef.current >= priorityCount) setIsReady(true);
        }
        statusRef.current[best] = ok ? 2 : 3;
        activeRef.current--;
        pump();
      };
      img.onload = () => finish(true);
      img.onerror = () => finish(false);
      img.src = getFrameUrl(best, framePath);
    }
  }, [frameCount, framePath, priorityCount, concurrency]);

  useEffect(() => {
    aliveRef.current = true;
    if (!Number.isInteger(frameCount) || frameCount < 1) {
      setError(new Error("Invalid frameCount"));
      return undefined;
    }
    imagesRef.current = new Array(frameCount).fill(null);
    statusRef.current = new Array(frameCount).fill(0);
    loadedRef.current = 0;
    activeRef.current = 0;
    centerRef.current = 0;
    setLoadedCount(0);
    setIsReady(false);
    setError(null);
    pump();
    return () => { aliveRef.current = false; };
  }, [frameCount, framePath, pump]);

  const preload = useCallback((centerIndex) => {
    centerRef.current = centerIndex;
    pump();
  }, [pump]);

  return {
    images: imagesRef,
    loadedCount,
    isLoading: !isReady && !error,
    isReady,
    error,
    preload,
  };
}
