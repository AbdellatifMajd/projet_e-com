# Scroll-Driven Canvas Animation — Implementation Specification

## 0. Mission

Implement a high-performance, responsive, scroll-driven image-sequence animation in the existing React/Vite frontend.

The animation must:

1. Start from a source video.
2. Extract **120+ sequential frames** with FFmpeg.
3. Convert/optimize the extracted frames to **WebP**.
4. Load the frame sequence efficiently in the browser.
5. Render the frames through a single HTML `<canvas>`.
6. Map page scroll progress to frame index.
7. Remain smooth on desktop and mobile.
8. Avoid loading hundreds of full-resolution images into memory at once.
9. Integrate cleanly into the existing project without breaking the current product/3D flow.
10. Keep the implementation simple and maintainable — no unnecessary animation libraries or spaghetti code.

The visual target is a premium product-style scroll animation: the user scrolls vertically while the canvas displays a sequence of rendered frames as if the product/camera is moving through a video.

---

# 1. First: Inspect the Existing Repository

Before writing code, inspect the repository and understand the existing architecture.

### Required checks

Identify:

- React/Vite entry point.
- Existing routing.
- Existing global CSS/Tailwind configuration.
- Existing `src/components` structure.
- Existing `src/pages` structure.
- Existing asset/public folders.
- Existing animation libraries.
- Existing 3D/product components.
- Existing layout/header/footer.
- Existing naming conventions.
- Existing aliases such as `@/`.
- Existing lint/build configuration.

The current project already contains product/3D-related components such as:

- `Product3DUploader`
- `Product3DStatus`
- `Product3DViewer`
- `AdminProduct`
- `AdminProduct3dSlice`

Do **not** rewrite or break these components.

The scroll animation should be isolated as a reusable feature/page/component.

### Important

Do not introduce a large dependency merely to implement scroll progress.

Prefer:

- React
- native browser APIs
- HTML Canvas
- `requestAnimationFrame`
- `IntersectionObserver`
- existing Tailwind/CSS setup

Avoid adding GSAP, Framer Motion, Lenis, Three.js, or another animation framework unless the existing project already uses it and there is a concrete reason to reuse it.

---

# 2. Desired Architecture

Use a small number of focused modules.

Suggested structure:

```text
frontend/
└── src/
    ├── components/
    │   └── scroll-animation/
    │       ├── ScrollCanvasAnimation.jsx
    │       ├── useImageSequence.js
    │       └── scrollAnimation.css
    │
    ├── pages/
    │   └── ScrollAnimationPage.jsx
    │
    └── ...
```

If the repository has a better existing convention, follow it instead.

Assets should live in a predictable public/static location, for example:

```text
frontend/
└── public/
    └── animations/
        └── product/
            ├── frame_0001.webp
            ├── frame_0002.webp
            ├── ...
            └── frame_0180.webp
```

Do not import 180 individual files into JavaScript.

The browser should construct the URLs dynamically.

Example:

```js
const frameUrl = `/animations/product/frame_${index
  .toString()
  .padStart(4, "0")}.webp`;
```

---

# 3. Frame Count

The minimum requirement is **120 frames**.

Use **180 frames as the default target** if the source video and output size make this reasonable.

The implementation must not hard-code exactly 120 frames.

Make the frame count configurable:

```js
const FRAME_COUNT = 180;
```

Prefer passing it as a prop/config:

```jsx
<ScrollCanvasAnimation
  frameCount={180}
  framePath="/animations/product/frame_"
/>
```

The component must work with:

- 120 frames
- 150 frames
- 180 frames
- 240 frames

without changing its internal logic.

---

# 4. FFmpeg — Source Video Preparation

## 4.1 Input

Assume the source video is:

```text
input.mp4
```

Do not commit a large source video to the frontend repository unless the repository explicitly requires it.

Keep source media outside the final browser asset bundle when possible.

---

# 5. Extract 120+ Sequential Frames

There are two valid extraction strategies.

## Preferred strategy: controlled frame count

If the goal is exactly 180 frames from the entire video:

```bash
ffmpeg -i input.mp4 \
  -vf "fps=180/T" \
  frames/frame_%04d.png
```

Where `T` is the duration in seconds.

However, FFmpeg does not allow the literal duration variable in that exact form without first knowing the duration.

Therefore, determine the duration first:

```bash
ffprobe -v error \
  -show_entries format=duration \
  -of default=noprint_wrappers=1:nokey=1 \
  input.mp4
```

For a video lasting 6 seconds, for example:

```text
6
```

Then:

```bash
ffmpeg -i input.mp4 \
  -vf "fps=30" \
  frames/frame_%04d.png
```

This gives approximately 180 frames for a 6-second source.

---

# 6. Recommended Extraction Workflow

For predictable output, use a two-step script.

Create:

```text
scripts/extract-frames.sh
```

Example:

```bash
#!/usr/bin/env bash

set -e

INPUT="${1:-input.mp4}"
OUTPUT_DIR="${2:-frames}"
FPS="${3:-30}"

mkdir -p "$OUTPUT_DIR"

echo "Extracting frames..."
echo "Input: $INPUT"
echo "Output: $OUTPUT_DIR"
echo "FPS: $FPS"

ffmpeg \
  -hide_banner \
  -loglevel warning \
  -i "$INPUT" \
  -vf "fps=${FPS}" \
  -q:v 2 \
  "$OUTPUT_DIR/frame_%04d.png"

COUNT=$(find "$OUTPUT_DIR" -name 'frame_*.png' | wc -l | tr -d ' ')

echo "Extracted $COUNT frames."

if [ "$COUNT" -lt 120 ]; then
  echo "ERROR: fewer than 120 frames were generated."
  exit 1
fi

echo "Frame extraction completed successfully."
```

Make it executable:

```bash
chmod +x scripts/extract-frames.sh
```

Run:

```bash
./scripts/extract-frames.sh input.mp4 public/animations/product 30
```

---

# 7. Frame Naming

Frames must be sequential and zero-padded.

Use:

```text
frame_0001.png
frame_0002.png
frame_0003.png
...
frame_0180.png
```

Do not use:

```text
1.png
2.png
3.png
```

Zero padding guarantees stable lexical ordering.

It also makes debugging and CDN/static hosting easier.

---

# 8. WebP Optimization

PNG is useful as an intermediate format but should generally **not** be the final browser format.

Convert frames to WebP.

Preferred command:

```bash
mkdir -p webp

for file in frames/*.png; do
  filename=$(basename "$file" .png)

  cwebp \
    -quiet \
    -q 82 \
    "$file" \
    -o "webp/${filename}.webp"
done
```

If `cwebp` is unavailable, use ImageMagick:

```bash
magick input.png \
  -quality 82 \
  output.webp
```

---

# 9. WebP Quality Strategy

Start with:

```text
quality = 80–85
```

Recommended initial value:

```text
82
```

Do not automatically choose maximum quality.

The browser may load 120–240 images, so file size matters considerably.

Test at:

- 70
- 75
- 80
- 82
- 85
- 90

Compare:

1. visual quality
2. total directory size
3. individual frame size
4. perceived scroll smoothness

Use the lowest quality that still looks visually clean.

---

# 10. Resize Frames Before WebP

Do not automatically use the original video resolution.

For a canvas animation, a 4K frame sequence can become extremely expensive.

Use a practical target.

Desktop-first target:

```text
1920px maximum width
```

Mobile target:

```text
1080px maximum width
```

If one responsive sequence is sufficient, use:

```text
1920px maximum dimension
```

Example FFmpeg extraction:

```bash
ffmpeg \
  -i input.mp4 \
  -vf "fps=30,scale='min(1920,iw)':-2" \
  frames/frame_%04d.png
```

Then WebP encode.

If the source is already smaller than 1920px, do not upscale it.

---

# 11. Optional: Generate Mobile-Specific Frames

If performance testing shows that the desktop sequence is too heavy on mobile, generate two versions.

```text
public/
└── animations/
    └── product/
        ├── desktop/
        │   ├── frame_0001.webp
        │   └── ...
        └── mobile/
            ├── frame_0001.webp
            └── ...
```

Desktop:

```bash
ffmpeg \
  -i input.mp4 \
  -vf "fps=30,scale='min(1920,iw)':-2" \
  frames-desktop/frame_%04d.png
```

Mobile:

```bash
ffmpeg \
  -i input.mp4 \
  -vf "fps=24,scale='min(1080,iw)':-2" \
  frames-mobile/frame_%04d.png
```

However, do not create two sequences unless needed.

Start with one optimized sequence.

---

# 12. WebP Conversion Script

Create:

```text
scripts/convert-webp.sh
```

Example:

```bash
#!/usr/bin/env bash

set -e

INPUT_DIR="${1:-frames}"
OUTPUT_DIR="${2:-public/animations/product}"
QUALITY="${3:-82}"

mkdir -p "$OUTPUT_DIR"

for file in "$INPUT_DIR"/frame_*.png; do
  filename=$(basename "$file" .png)

  echo "Converting $filename..."

  cwebp \
    -quiet \
    -q "$QUALITY" \
    "$file" \
    -o "$OUTPUT_DIR/${filename}.webp"
done

COUNT=$(find "$OUTPUT_DIR" -name 'frame_*.webp' | wc -l | tr -d ' ')

echo "Generated $COUNT WebP frames."

if [ "$COUNT" -lt 120 ]; then
  echo "ERROR: fewer than 120 WebP frames exist."
  exit 1
fi
```

---

# 13. Verify the Sequence

Before touching React, verify:

```bash
find public/animations/product -name 'frame_*.webp' | sort | head
```

Expected:

```text
frame_0001.webp
frame_0002.webp
frame_0003.webp
...
```

Verify the end:

```bash
find public/animations/product -name 'frame_*.webp' | sort | tail
```

Count:

```bash
find public/animations/product -name 'frame_*.webp' | wc -l
```

Expected:

```text
>= 120
```

---

# 14. Verify Image Dimensions

Check one frame:

```bash
identify public/animations/product/frame_0001.webp
```

or:

```bash
file public/animations/product/frame_0001.webp
```

The output dimensions must be appropriate for the canvas.

---

# 15. Browser Rendering Strategy

Do NOT render 120 `<img>` elements.

Do NOT create 120 DOM nodes.

Do NOT use CSS background-image for every frame.

Use:

```html
<canvas>
```

Only one canvas should be visible.

The browser should draw the currently required frame onto that canvas.

---

# 16. Canvas Component Responsibilities

Create:

```text
ScrollCanvasAnimation.jsx
```

Responsibilities:

1. Create/manage the canvas.
2. Load the image sequence.
3. Track scroll progress.
4. Convert scroll progress → frame index.
5. Render the current frame.
6. Resize canvas according to viewport/DPR.
7. Avoid unnecessary redraws.
8. Clean up listeners and animation frames.
9. Show a loading state.
10. Provide an accessible fallback.

Do not put FFmpeg logic inside React.

FFmpeg is a build/media preparation concern.

---

# 17. Image Sequence Hook

Create:

```text
useImageSequence.js
```

The hook should expose something similar to:

```js
const {
  images,
  loadedCount,
  isLoading,
  isReady,
  error,
  preload
} = useImageSequence({
  frameCount,
  framePath,
});
```

Keep image loading logic separate from rendering logic.

---

# 18. Frame URL Generator

Use one helper:

```js
function getFrameUrl(index, framePath) {
  return `${framePath}${String(index + 1).padStart(4, "0")}.webp`;
}
```

Example:

```text
index 0 → frame_0001.webp
index 1 → frame_0002.webp
index 119 → frame_0120.webp
index 179 → frame_0180.webp
```

Be careful about the difference between:

- zero-based JavaScript frame indexes
- one-based filenames

---

# 19. Image Loading Strategy

Do not blindly load all 180 full-resolution images immediately.

Implement progressive loading.

Recommended sequence:

### Phase 1

Load frame 1 immediately.

This gives the user a visual starting point.

### Phase 2

Preload a small initial window:

```text
frame 1 → frame 20
```

### Phase 3

Load remaining frames progressively.

Possible approach:

```text
1–20
21–40
41–60
61–80
...
```

Do not block the page waiting for every image.

---

# 20. Important: Avoid Excessive Memory

A browser can consume a large amount of memory if 180 full-resolution decoded images are simultaneously resident.

Use one of these strategies:

### Strategy A — simple version

Load all WebP images but allow the browser to manage decoded image memory.

Use this first because it is simple and often sufficient for moderate frame sizes.

### Strategy B — progressive cache

Maintain an image cache and prioritize:

- current frame
- nearby frames
- frames expected soon

Example:

```text
current frame ± 10
```

If memory becomes a problem, evict distant frames.

### Strategy C — mobile reduction

Use a smaller mobile sequence.

Only introduce complex eviction logic if actual profiling demonstrates the need.

---

# 21. Preloading Priority

When the user is currently around frame 60:

Prioritize:

```text
frame 60
frame 59
frame 61
frame 58
frame 62
...
```

Do not spend all loading time on frames 1–180 in arbitrary order.

A useful priority function is:

```js
Math.abs(targetFrame - frameIndex)
```

Load closest frames first.

---

# 22. Canvas Setup

The canvas should be visually sized using CSS:

```css
canvas {
  width: 100%;
  height: 100%;
  display: block;
}
```

But its internal resolution must account for device pixel ratio.

Use:

```js
const dpr = Math.min(window.devicePixelRatio || 1, 2);
```

Do not allow unlimited DPR.

Then:

```js
canvas.width = width * dpr;
canvas.height = height * dpr;
```

And:

```js
ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
```

This keeps the canvas sharp without unnecessarily creating enormous backing buffers.

---

# 23. Canvas Resize Handling

Implement a resize function.

It should:

1. Read the canvas/container CSS dimensions.
2. Calculate DPR.
3. Set internal canvas dimensions.
4. Reset the transform.
5. Redraw the current frame.

Do not resize the canvas on every scroll event.

Resize only on:

```js
window.resize
```

or via:

```js
ResizeObserver
```

Prefer `ResizeObserver` when the canvas lives inside a responsive container.

---

# 24. Object-Fit Behavior

The frame should normally preserve aspect ratio.

Implement a `cover`-style draw helper.

Example:

```js
function drawImageCover(ctx, image, canvasWidth, canvasHeight) {
  const imageRatio = image.width / image.height;
  const canvasRatio = canvasWidth / canvasHeight;

  let drawWidth;
  let drawHeight;
  let offsetX;
  let offsetY;

  if (imageRatio > canvasRatio) {
    drawHeight = canvasHeight;
    drawWidth = drawHeight * imageRatio;
    offsetX = (canvasWidth - drawWidth) / 2;
    offsetY = 0;
  } else {
    drawWidth = canvasWidth;
    drawHeight = drawWidth / imageRatio;
    offsetX = 0;
    offsetY = (canvasHeight - drawHeight) / 2;
  }

  ctx.clearRect(0, 0, canvasWidth, canvasHeight);
  ctx.drawImage(
    image,
    offsetX,
    offsetY,
    drawWidth,
    drawHeight
  );
}
```

This should produce a consistent responsive visual.

---

# 25. Scroll Section Structure

Use a tall scroll section.

Example:

```jsx
<section className="relative h-[400vh]">
  <div className="sticky top-0 h-screen">
    <canvas />
  </div>
</section>
```

The exact height should be configurable.

Possible initial value:

```text
300vh–500vh
```

Recommended starting point:

```text
400vh
```

The longer the section, the more precise the frame transition feels.

---

# 26. Scroll Progress Calculation

Do not attach a React state update to every scroll event.

Avoid:

```js
setScrollProgress(...)
```

on every scroll event.

That causes unnecessary React renders.

Instead:

1. Read scroll position.
2. Store target progress in a mutable ref.
3. Schedule one `requestAnimationFrame`.
4. Render the appropriate frame.

Example concept:

```js
const targetProgressRef = useRef(0);

const handleScroll = () => {
  targetProgressRef.current = calculateProgress();
  requestAnimationFrame(render);
};
```

Use refs for rapidly changing animation state.

---

# 27. Calculate Section Progress

Given:

```js
const rect = section.getBoundingClientRect();
```

The section's scrollable distance is:

```js
const scrollDistance = rect.height - window.innerHeight;
```

Progress:

```js
const progress = Math.min(
  1,
  Math.max(
    0,
    -rect.top / scrollDistance
  )
);
```

This creates:

```text
0 → beginning
0.5 → middle
1 → end
```

---

# 28. Map Progress to Frame

For `frameCount = 180`:

```js
const frameIndex = Math.min(
  frameCount - 1,
  Math.floor(progress * (frameCount - 1))
);
```

Examples:

```text
progress 0.00 → frame 1
progress 0.25 → around frame 45
progress 0.50 → around frame 90
progress 0.75 → around frame 135
progress 1.00 → frame 180
```

---

# 29. Prevent Duplicate Draws

Do not redraw the same frame repeatedly.

Maintain:

```js
lastRenderedFrameRef
```

Then:

```js
if (frameIndex === lastRenderedFrameRef.current) {
  return;
}
```

Only draw when the frame changes.

This is important for performance.

---

# 30. Handle Missing Frames

The animation must remain stable if the target frame has not loaded yet.

Fallback order:

1. Requested frame.
2. Nearest previously loaded frame.
3. Previous rendered frame.
4. First loaded frame.
5. Loading placeholder.

Never throw because one frame is unavailable.

Example:

```js
function findNearestLoadedFrame(targetIndex, images) {
  if (images[targetIndex]) {
    return targetIndex;
  }

  for (let offset = 1; offset < images.length; offset++) {
    const before = targetIndex - offset;
    const after = targetIndex + offset;

    if (before >= 0 && images[before]) {
      return before;
    }

    if (after < images.length && images[after]) {
      return after;
    }
  }

  return null;
}
```

---

# 31. Loading UI

Show a lightweight loading indicator while the first usable frames are loading.

Example:

```text
Loading experience…
```

or:

```text
Loading 24%
```

Do not block the entire application until all frames are loaded.

The page should become interactive as soon as a usable initial frame exists.

---

# 32. Progress Calculation

Use:

```js
Math.round((loadedCount / frameCount) * 100)
```

Display:

```text
Loading 37%
```

Optional.

Avoid a heavy progress component.

---

# 33. Mobile Responsiveness

The implementation must work at:

```text
320px
375px
390px
430px
768px
1024px
1280px
1440px+
```

Test both portrait and landscape.

Important:

- no horizontal overflow
- no canvas stretching
- no layout jumps
- no massive blank areas
- no unreadable text
- no touch-scroll blocking
- no `preventDefault()` on page scrolling

---

# 34. Mobile Performance

On mobile:

- cap DPR to 2
- avoid excessive simultaneous image decoding
- avoid huge source frames
- keep the canvas fixed/sticky
- reduce decorative effects
- do not run unnecessary React state updates
- avoid expensive blur/filter effects
- avoid large box shadows

If necessary, use the mobile frame sequence.

---

# 35. Desktop Performance

Desktop should support:

- 60 FPS scrolling when possible
- high-DPI displays
- large viewport widths
- mouse wheel
- trackpad scrolling

Do not assume scroll events happen at a fixed frequency.

Use:

```text
scroll → requestAnimationFrame → draw
```

not:

```text
scroll → draw immediately
```

---

# 36. requestAnimationFrame Pattern

Use one active RAF at a time.

Concept:

```js
let rafId = null;

function onScroll() {
  if (rafId !== null) return;

  rafId = requestAnimationFrame(() => {
    rafId = null;
    updateAnimation();
  });
}
```

Cleanup:

```js
if (rafId !== null) {
  cancelAnimationFrame(rafId);
}
```

Do not accidentally create an unlimited RAF loop.

---

# 37. React Cleanup

Every effect that creates:

- event listeners
- observers
- timers
- animation frames
- object URLs

must clean them up.

Example:

```js
return () => {
  window.removeEventListener("scroll", onScroll);
  window.removeEventListener("resize", onResize);

  if (rafId) {
    cancelAnimationFrame(rafId);
  }
};
```

---

# 38. Avoid React Re-rendering Per Frame

The following values should generally be refs:

```js
scrollProgressRef
currentFrameRef
rafIdRef
lastRenderedFrameRef
```

Do not store these in React state unless the UI needs to display them.

React state should be used for slower UI changes such as:

```text
isLoading
loadedCount
error
```

---

# 39. Accessibility

Canvas itself is not enough for accessibility.

Provide meaningful surrounding content.

Example:

```html
<section aria-label="Product animation">
```

Provide fallback text:

```text
Interactive product animation.
```

If the animation communicates critical information, the information must also exist as regular HTML text.

Do not make the page unusable without JavaScript.

---

# 40. Reduced Motion

Respect:

```css
@media (prefers-reduced-motion: reduce)
```

If the user prefers reduced motion:

- do not aggressively animate the sequence
- display a representative static frame
- keep normal page content accessible

Example:

```js
const prefersReducedMotion =
  window.matchMedia(
    "(prefers-reduced-motion: reduce)"
  ).matches;
```

If true:

```text
render first or representative frame
disable scroll-driven frame changes
```

---

# 41. Page Layout

Use a clean product-style layout.

Suggested structure:

```text
Page
│
├── Hero / Intro
│
├── Scroll Animation Section
│   └── sticky canvas
│
├── Supporting content
│
└── CTA / next section
```

Do not create a visually overloaded page.

The canvas animation is the main visual element.

---

# 42. Suggested Initial UI

The animation section can contain:

```text
                    Product animation

              [ canvas / product sequence ]

             Scroll to explore the product
```

Text should be optional/configurable.

Avoid putting important text over the product if it harms visibility.

---

# 43. Sticky Canvas

Recommended structure:

```jsx
<section
  ref={sectionRef}
  className="relative h-[400vh]"
>
  <div className="sticky top-0 h-screen overflow-hidden">
    <canvas
      ref={canvasRef}
      aria-label="Product animation"
    />
  </div>
</section>
```

The canvas must stay pinned while the section scrolls.

---

# 44. Avoid Fixed Position When Possible

Prefer:

```css
position: sticky;
```

inside the scroll section.

Do not make the canvas globally fixed unless the design explicitly requires it.

Sticky positioning naturally ties the animation to the section's scroll range.

---

# 45. Optional Overlay Content

If text overlays the canvas, keep it lightweight.

Example:

```text
01
Designed for movement

A short product description.
```

The overlay may change based on scroll progress, but do not introduce complex text animation unless explicitly required.

---

# 46. Scroll-Based Text Sections

If implementing chapters, define normalized ranges:

```js
const chapters = [
  {
    start: 0,
    end: 0.25,
    title: "Front view",
  },
  {
    start: 0.25,
    end: 0.5,
    title: "Side view",
  },
  {
    start: 0.5,
    end: 0.75,
    title: "Details",
  },
  {
    start: 0.75,
    end: 1,
    title: "Final view",
  },
];
```

Do not hard-code dozens of conditions.

---

# 47. Optional Canvas Fade

Avoid unnecessary effects.

If a fade is required, use CSS opacity on the canvas/container rather than redrawing transparent overlays on every frame.

---

# 48. Browser Compatibility

Target modern browsers:

- Chrome
- Edge
- Safari
- Firefox
- iOS Safari
- Android Chrome

Do not rely on experimental browser APIs without a fallback.

---

# 49. Static Asset Hosting

The final WebP frames should be served as static assets.

For Vite:

```text
public/animations/product/
```

means the browser URL is:

```text
/animations/product/frame_0001.webp
```

Do not use:

```text
/public/animations/product/frame_0001.webp
```

in the browser URL.

---

# 50. Vite Base Path

Check:

```js
vite.config.js
```

If the app uses a non-root base path, do not hard-code `/`.

Use the configured base path when necessary.

For example:

```js
const baseUrl = import.meta.env.BASE_URL;
```

Then:

```js
`${baseUrl}animations/product/frame_0001.webp`
```

---

# 51. Network Optimization

Use WebP.

If the server supports Brotli/Gzip, enable it for:

- JS
- CSS
- SVG
- JSON

Image compression is handled by WebP itself.

Do not expect gzip to dramatically reduce already-compressed WebP files.

---

# 52. Cache Headers

For production static assets, use long-lived caching where filenames are immutable.

Ideal:

```text
Cache-Control: public, max-age=31536000, immutable
```

Because the sequence filenames are versioned or replaced as a complete set.

If frames may change without filename changes, use a versioned directory:

```text
/animations/product/v1/frame_0001.webp
```

Then future updates can use:

```text
v2
v3
```

---

# 53. Optional Asset Manifest

For large projects, create:

```text
manifest.json
```

Example:

```json
{
  "frameCount": 180,
  "prefix": "frame_",
  "extension": "webp",
  "padding": 4
}
```

This is optional.

Do not add it if hard-coded configuration is sufficient.

---

# 54. Error Handling

The component should gracefully handle:

- missing frame
- invalid frame count
- failed image request
- canvas unavailable
- zero-height section
- resize race
- rapid scrolling
- page navigation/unmount

Do not let one failed frame crash the entire React page.

---

# 55. Debug Mode

Add an optional prop:

```jsx
<ScrollCanvasAnimation debug />
```

When enabled, show:

```text
Frame: 72 / 180
Progress: 40%
Loaded: 180 / 180
```

This should be disabled by default.

Do not leave console spam in production.

---

# 56. Route Integration

Add a route for testing the feature.

Use the project's existing router conventions.

Example:

```jsx
<Route
  path="/scroll-animation"
  element={<ScrollAnimationPage />}
/>
```

Do not alter existing product routes.

If the project has protected admin routes, decide whether this page belongs under:

```text
/admin/...
```

or public routes.

Use the appropriate existing layout.

---

# 57. Do Not Break Existing Product3D Flow

The existing flow is conceptually:

```text
Create Product
      ↓
Upload Product 3D Photos
      ↓
Process 3D
      ↓
Product3DStatus
      ↓
Product3DViewer
```

Do not replace this flow.

The new scroll animation is a separate frontend experience.

If the animation later needs to use a generated 3D product, that should be a separate integration task.

For this implementation, use the generated WebP frame sequence as the animation source.

---

# 58. Recommended Component API

Use a reusable component similar to:

```jsx
<ScrollCanvasAnimation
  frameCount={180}
  framePath="/animations/product/frame_"
  sectionHeight="400vh"
  className=""
  debug={false}
/>
```

Optional props:

```js
{
  frameCount,
  framePath,
  sectionHeight,
  debug,
  priorityCount,
  maxDpr,
  objectFit
}
```

Do not create unnecessary props.

Start with the smallest useful API.

---

# 59. Recommended Hook API

Example:

```js
const {
  images,
  loadedCount,
  isReady,
  isLoading,
  error,
} = useImageSequence({
  frameCount,
  framePath,
});
```

Keep the hook independent of scrolling.

The hook should only manage:

- URL creation
- loading
- caching
- loading state

The component manages:

- canvas
- scroll
- rendering

This separation is important.

---

# 60. Rendering Algorithm

The main rendering loop should conceptually be:

```text
User scrolls
      ↓
Read section position
      ↓
Calculate normalized progress
      ↓
Map progress to frame index
      ↓
Check if frame changed
      ↓
Find requested/nearest loaded frame
      ↓
Draw image to canvas
      ↓
Stop until next scroll update
```

Do not use:

```text
scroll event
→ setState
→ React render
→ image element
→ browser paint
```

for every frame.

Canvas exists specifically to avoid that overhead.

---

# 61. Canvas Drawing Requirements

Before drawing:

```js
ctx.clearRect(...)
```

Then draw the frame.

Do not accumulate previous frames.

The canvas should always represent exactly one frame.

---

# 62. Prevent Image Distortion

Never stretch:

```js
ctx.drawImage(image, 0, 0, canvas.width, canvas.height)
```

unless the source and canvas have identical aspect ratios.

Use the `cover` or `contain` helper.

Default:

```text
cover
```

because a product hero usually benefits from filling the viewport.

---

# 63. Avoid Layout Shift

Reserve the animation section's height from the beginning.

Do not calculate the section height only after images load.

The section should already have its scroll height.

Example:

```css
.scroll-animation {
  height: 400vh;
}
```

---

# 64. Loading Placeholder

Before frame 1 loads:

```text
background: neutral/light
```

Then replace it with canvas content.

Keep the background simple.

Do not create a complex loading animation.

---

# 65. Image Decode Optimization

Where supported, use:

```js
if ("decode" in image) {
  await image.decode();
}
```

This can help ensure an image is decoded before drawing.

Do not make `decode()` failure fatal.

Use:

```js
try {
  await image.decode();
} catch {
  // Browser can still attempt normal rendering.
}
```

---

# 66. Preload Strategy — Concrete Implementation

Initial preload:

```text
frame 1
frames 2–12
```

Then progressively load:

```text
13–30
31–60
61–90
91–120
121–150
151–180
```

But loading must not freeze the main thread.

Use asynchronous image requests.

Do not decode hundreds of images synchronously.

---

# 67. Better Loading Priority During Scroll

If the user rapidly scrolls to frame 140 while only frames 1–50 are loaded:

Immediately prioritize:

```text
140
139
141
138
142
...
```

Do not wait for frames 51–139 first.

This is essential for a responsive scroll experience.

---

# 68. Optional Abort Strategy

If using `fetch()` for image blobs, consider `AbortController`.

However, do not introduce fetch/blob complexity unless required.

For a first implementation, normal `Image()` loading is acceptable.

---

# 69. Performance Measurement

After implementation, test:

### DevTools

Open:

```text
Chrome DevTools → Performance
```

Record:

1. page load
2. scrolling from top to bottom
3. rapid scrolling
4. resizing
5. mobile emulation

Look for:

- long main-thread tasks
- excessive React renders
- image decode spikes
- layout thrashing
- dropped frames

---

# 70. Memory Measurement

Use:

```text
Chrome DevTools → Memory
```

Check whether memory grows continuously.

If memory is excessive:

1. reduce WebP dimensions
2. reduce frame count if visually acceptable
3. reduce quality
4. implement progressive eviction
5. use mobile-specific frames

Do not immediately add complex caching logic.

---

# 71. Network Measurement

Check:

```text
Chrome DevTools → Network → Img
```

Confirm:

- WebP is served
- no PNG frames are requested
- filenames are sequential
- frames load progressively
- cache works
- no duplicate requests occur

---

# 72. Performance Acceptance Criteria

The implementation is accepted only if:

### Functionality

- [ ] At least 120 frames exist.
- [ ] Frames are sequential.
- [ ] Frames are WebP.
- [ ] Canvas displays frame 1 initially.
- [ ] Scrolling advances frames.
- [ ] End of scroll displays final frame.
- [ ] Rapid scrolling does not crash.
- [ ] Missing frames do not crash the app.

### Responsiveness

- [ ] Works at 320px width.
- [ ] Works at 768px width.
- [ ] Works at desktop widths.
- [ ] No horizontal overflow.
- [ ] Canvas maintains aspect ratio.

### Performance

- [ ] No React state update for every scroll tick.
- [ ] Uses `requestAnimationFrame`.
- [ ] Does not redraw the same frame unnecessarily.
- [ ] DPR is capped.
- [ ] Images are loaded progressively.
- [ ] WebP assets are used.
- [ ] No large synchronous loops on the main thread.

### Accessibility

- [ ] Reduced motion is respected.
- [ ] Canvas has accessible context.
- [ ] Page remains understandable without animation.

### Code quality

- [ ] No unnecessary dependencies.
- [ ] No duplicated frame-loading logic.
- [ ] No giant component.
- [ ] Cleanup exists for listeners/RAF/observers.
- [ ] Existing product/3D functionality remains intact.

---

# 73. Build Validation

After implementation:

```bash
npm run build
```

The build must succeed.

Then:

```bash
npm run dev
```

Verify the route manually.

Also run the project's existing lint command if one exists.

Do not introduce new lint errors.

---

# 74. Git Hygiene

Do not commit:

```text
input.mp4
frames/*.png
temporary exports
large debug files
```

unless explicitly requested.

Only commit final optimized WebP assets if the application requires them in the repository.

If the frame sequence is too large for Git, recommend hosting it through:

- CDN
- object storage
- static asset server

Do not silently add Git LFS.

---

# 75. Optional FFmpeg One-Liner

For a quick test:

```bash
ffmpeg \
  -i input.mp4 \
  -vf "fps=30,scale='min(1920,iw)':-2" \
  -q:v 2 \
  frames/frame_%04d.png
```

Then:

```bash
for file in frames/*.png; do
  cwebp -q 82 "$file" -o "${file%.png}.webp"
done
```

Move final WebP files into:

```text
frontend/public/animations/product/
```

---

# 76. More Efficient Direct FFmpeg → WebP

If ImageMagick/cwebp is available and the PNG intermediate is not needed, FFmpeg can write WebP directly:

```bash
ffmpeg \
  -i input.mp4 \
  -vf "fps=30,scale='min(1920,iw)':-2" \
  -c:v libwebp \
  -q:v 70 \
  -compression_level 6 \
  public/animations/product/frame_%04d.webp
```

However, test quality carefully.

For the primary workflow, keep PNG as an intermediate if visual inspection is important.

---

# 77. Frame Count Planning

Use this formula:

```text
frame_count ≈ video_duration × fps
```

Examples:

| Video duration | FPS | Approx. frames |
|---:|---:|---:|
| 4 sec | 30 | 120 |
| 5 sec | 30 | 150 |
| 6 sec | 30 | 180 |
| 8 sec | 30 | 240 |
| 10 sec | 24 | 240 |

For a product hero animation, start around:

```text
5–8 seconds
24–30 FPS
120–240 frames
```

Then optimize based on actual file size and scroll quality.

---

# 78. Choosing 24 vs 30 FPS

Use 30 FPS when:

- motion is fast
- the source has enough detail
- smooth frame progression matters

Use 24 FPS when:

- asset size is a concern
- motion is slower
- the animation still feels smooth

The goal is not to preserve video playback FPS.

The goal is to provide enough visual samples for scroll-driven interpolation.

---

# 79. Important Scroll Animation Principle

A scroll-driven animation does not need to play at real-time video speed.

The user controls the timeline.

Therefore:

```text
scroll distance = timeline
frame index = timeline position
```

Do not attempt to synchronize the canvas with an HTML `<video>` element.

The canvas is the timeline.

---

# 80. Avoid `scrollTop`-Only Logic

Do not calculate the animation exclusively from:

```js
window.scrollY / document.body.scrollHeight
```

because the page may contain other sections.

Calculate progress relative to the actual animation section.

Correct:

```text
section top
section height
viewport height
```

---

# 81. Multiple Animation Sections

Do not implement multiple sequences unless required.

If multiple sequences are later needed, create reusable configuration:

```js
const animations = {
  product: {
    frameCount: 180,
    framePath: "/animations/product/frame_",
  },
  anotherProduct: {
    frameCount: 150,
    framePath: "/animations/another-product/frame_",
  },
};
```

The same component should handle both.

---

# 82. Do Not Couple Animation to Product3D Backend

The current backend has a separate 3D reconstruction pipeline.

Do not add:

```text
Laravel → Flask → GLB → canvas frames
```

to this task.

This task assumes that the WebP sequence already exists.

If the future requirement is:

```text
GLB → rendered frame sequence → scroll animation
```

that should be specified separately.

---

# 83. Claude Code Execution Instructions

Claude Code should execute the task in this order.

### Step 1 — Inspect

Inspect:

```text
package.json
vite.config.js
src/
routing
Tailwind/CSS setup
```

Do not modify anything yet.

### Step 2 — Decide integration point

Identify the cleanest route/page/component location.

### Step 3 — Create media scripts

Create:

```text
scripts/extract-frames.sh
scripts/convert-webp.sh
```

or place them according to the repository's conventions.

### Step 4 — Prepare frame directory

Create:

```text
public/animations/product/
```

if appropriate.

### Step 5 — Implement hook

Create:

```text
useImageSequence.js
```

### Step 6 — Implement canvas component

Create:

```text
ScrollCanvasAnimation.jsx
```

### Step 7 — Implement page

Create:

```text
ScrollAnimationPage.jsx
```

### Step 8 — Add route

Add only the required route.

### Step 9 — Add styling

Use the existing Tailwind/CSS conventions.

Keep the design minimal and premium.

### Step 10 — Build

Run:

```bash
npm run build
```

### Step 11 — Fix errors

Resolve all compile/lint errors caused by the implementation.

### Step 12 — Test

Verify:

- initial frame
- scrolling
- rapid scrolling
- resize
- mobile
- reduced motion
- missing frame
- loading state

### Step 13 — Report

Return:

1. files created
2. files modified
3. commands used
4. frame count
5. WebP quality
6. estimated asset size
7. build result
8. remaining limitations

---

# 84. Claude Code Must Not Do

Do NOT:

- rewrite unrelated components
- modify Laravel backend
- modify Flask 3D reconstruction
- replace Redux architecture
- introduce a large animation library
- add unnecessary dependencies
- create 120 React components
- create 120 `<img>` elements in the DOM
- use React state for every frame
- redraw every scroll event synchronously
- load 4K images without optimization
- commit source video unnecessarily
- break existing Product3D routes
- remove existing Product3D functionality
- create unnecessary abstractions

---

# 85. Preferred Implementation Style

Keep the code readable.

Prefer:

```text
one component → canvas rendering
one hook → image loading
one page → composition
one or two scripts → media preparation
```

Avoid a 500-line component.

If a function is doing several unrelated things, split it.

---

# 86. Suggested Final File Tree

A good final result may look like:

```text
frontend/
├── public/
│   └── animations/
│       └── product/
│           ├── frame_0001.webp
│           ├── frame_0002.webp
│           ├── ...
│           └── frame_0180.webp
│
├── scripts/
│   ├── extract-frames.sh
│   └── convert-webp.sh
│
└── src/
    ├── components/
    │   └── scroll-animation/
    │       ├── ScrollCanvasAnimation.jsx
    │       ├── useImageSequence.js
    │       └── scrollAnimation.css
    │
    └── pages/
        └── ScrollAnimationPage.jsx
```

Adapt this to the existing repository rather than blindly creating duplicate structures.

---

# 87. Final Definition of Done

The feature is complete when a developer can:

1. Take a source MP4.
2. Run the FFmpeg extraction script.
3. Produce at least 120 sequential frames.
4. Convert them to optimized WebP.
5. Place them in the configured animation directory.
6. Start the React application.
7. Open the animation route.
8. See the first frame without waiting for the entire sequence.
9. Scroll down.
10. See the canvas progress smoothly through the sequence.
11. Reach the final frame at the end of the section.
12. Resize the browser without breaking the animation.
13. Use the page on mobile.
14. Enable reduced motion and receive a static/non-animated experience.
15. Confirm that existing product and Product3D functionality still works.
16. Run the production build successfully.

---

# 88. Final Implementation Principle

**Optimize the assets first, then optimize the browser rendering.**

The correct pipeline is:

```text
Source MP4
   ↓
FFmpeg
   ↓
120–240 sequential frames
   ↓
Resize if necessary
   ↓
WebP quality optimization
   ↓
Static assets
   ↓
Progressive browser loading
   ↓
Single Canvas
   ↓
Scroll progress
   ↓
Frame index
   ↓
requestAnimationFrame
   ↓
Smooth responsive animation
```

The goal is a visually impressive result with a technically simple implementation.

Do not optimize prematurely with complicated infrastructure.

Start with:

- 120–180 WebP frames
- 1920px maximum desktop dimension
- quality around 82
- one canvas
- progressive loading
- `requestAnimationFrame`
- sticky section
- capped DPR
- reduced-motion support

Then profile the real application and optimize only where measurements show a problem.
