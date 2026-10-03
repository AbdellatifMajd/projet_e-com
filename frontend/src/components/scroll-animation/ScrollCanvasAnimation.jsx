import { useCallback, useEffect, useRef, useState } from "react";
import useImageSequence from "./useImageSequence";
import "./scrollAnimation.css";

function findNearestLoadedFrame(target, images) {
  if (images[target]) return target;
  for (let o = 1; o < images.length; o++) {
    const b = target - o;
    const a = target + o;
    if (b >= 0 && images[b]) return b;
    if (a < images.length && images[a]) return a;
  }
  return null;
}

function drawImageCover(ctx, image, w, h) {
  const ir = image.width / image.height;
  const cr = w / h;
  let dw, dh, ox, oy;
  if (ir > cr) { dh = h; dw = dh * ir; ox = (w - dw) / 2; oy = 0; }
  else { dw = w; dh = dw / ir; ox = 0; oy = (h - dh) / 2; }
  ctx.clearRect(0, 0, w, h);
  ctx.drawImage(image, ox, oy, dw, dh);
}

export default function ScrollCanvasAnimation({
  frameCount = 180,
  framePath = "/animations/product/v1/frame_",
  sectionHeight = "400vh",
  maxDpr = 2,
  className = "",
  debug = false,
  children,
}) {
  const sectionRef = useRef(null);
  const canvasRef = useRef(null);
  const sizeRef = useRef({ w: 0, h: 0 });
  const progressRef = useRef(0);
  const frameRef = useRef(0);
  const lastDrawnRef = useRef(-1);
  const rafRef = useRef(null);
  const reducedRef = useRef(false);
  const debugRef = useRef(null);

  const { images, loadedCount, isLoading, isReady, error, preload } =
    useImageSequence({ frameCount, framePath });

  const draw = useCallback((force = false) => {
    const canvas = canvasRef.current;
    const ctx = canvas && canvas.getContext("2d");
    if (!ctx) return;
    const imgs = images.current;
    const idx = findNearestLoadedFrame(frameRef.current, imgs);
    if (idx === null) return;
    if (!force && idx === lastDrawnRef.current) return;
    drawImageCover(ctx, imgs[idx], sizeRef.current.w, sizeRef.current.h);
    lastDrawnRef.current = idx;
  }, [images]);

  const update = useCallback(() => {
    rafRef.current = null;
    const section = sectionRef.current;
    if (!section) return;
    const rect = section.getBoundingClientRect();
    const distance = rect.height - window.innerHeight;
    const progress = distance > 0 ? Math.min(1, Math.max(0, -rect.top / distance)) : 0;
    progressRef.current = progress;
    frameRef.current = reducedRef.current
      ? 0
      : Math.min(frameCount - 1, Math.floor(progress * (frameCount - 1)));
    preload(frameRef.current);
    draw();
    if (debug && debugRef.current) {
      debugRef.current.textContent =
        `Frame: ${frameRef.current + 1} / ${frameCount} | Progress: ${Math.round(progress * 100)}% | Loaded: ${loadedCount} / ${frameCount}`;
    }
  }, [frameCount, preload, draw, debug, loadedCount]);

  const schedule = useCallback(() => {
    if (rafRef.current !== null) return;
    rafRef.current = requestAnimationFrame(update);
  }, [update]);

  // Canvas sizing (ResizeObserver, DPR capped)
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !canvas.parentElement) return undefined;
    const resize = () => {
      const { clientWidth: w, clientHeight: h } = canvas.parentElement;
      if (!w || !h) return;
      const dpr = Math.min(window.devicePixelRatio || 1, maxDpr);
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      const ctx = canvas.getContext("2d");
      if (ctx) ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      sizeRef.current = { w, h };
      draw(true);
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas.parentElement);
    return () => ro.disconnect();
  }, [maxDpr, draw]);

  // Scroll + reduced motion
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    reducedRef.current = mq.matches;
    const onMq = (e) => { reducedRef.current = e.matches; schedule(); };
    mq.addEventListener("change", onMq);
    window.addEventListener("scroll", schedule, { passive: true });
    schedule();
    return () => {
      mq.removeEventListener("change", onMq);
      window.removeEventListener("scroll", schedule);
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    };
  }, [schedule]);

  // First usable frame arrived
  useEffect(() => { if (isReady) schedule(); }, [isReady, loadedCount, schedule]);

  return (
    <section
      ref={sectionRef}
      className={`scroll-animation ${className}`}
      style={{ height: sectionHeight }}
      aria-label="Product animation"
    >
      <div className="scroll-animation__sticky">
        <canvas ref={canvasRef} role="img" aria-label="Interactive product animation">
          Interactive product animation.
        </canvas>
        {isLoading && (
          <div className="scroll-animation__loading" role="status">
            Loading {Math.round((loadedCount / frameCount) * 100)}%
          </div>
        )}
        {error && <div className="scroll-animation__loading" role="alert">Animation unavailable.</div>}
        {children && <div className="scroll-animation__overlay">{children}</div>}
        {debug && <div ref={debugRef} className="scroll-animation__debug" />}
      </div>
    </section>
  );
}
