import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import ScrollCanvasAnimation from "../components/scroll-animation/ScrollCanvasAnimation";

const base = import.meta.env.BASE_URL || "/";

/* Text shown over the animation (from/to = scroll progress, 0 to 1) */
const chapters = [
  {
    from: 0.03,
    to: 0.28,
    title: "Made by hand.",
    text: "Shaped and painted one piece at a time.",
  },
  {
    from: 0.32,
    to: 0.58,
    title: "Made to be used.",
    text: "Tajines for the stove, bowls and plates for the table, vases for the shelf.",
  },
  {
    from: 0.62,
    to: 0.86,
    title: "Lift the lid.",
    text: "Start with the tajine, then explore the rest of the collection.",
  },
  {
    from: 0.9,
    to: 1,
    title: "Find your piece.",
    text: "Create an account to browse the full catalog and order.",
    cta: true,
  },
];

const categories = ["Tajine", "Tanjiya", "Bowls", "Cups", "Plates", "Vases", "Pots"];

/* Tracks scroll progress inside the animated section, without touching the canvas component */
function useSectionProgress(ref) {
  const [active, setActive] = useState(-1);
  const [started, setStarted] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    let raf = 0;

    const update = () => {
      raf = 0;
      const rect = el.getBoundingClientRect();
      const total = rect.height - window.innerHeight;
      const p = total > 0 ? Math.min(1, Math.max(0, -rect.top / total)) : 0;
      el.style.setProperty("--p", p.toFixed(4));
      setActive(chapters.findIndex((c) => p >= c.from && p <= c.to));
      setStarted(p > 0.02);
    };
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(update);
    };

    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, [ref]);

  return { active, started };
}

export default function ScrollAnimationPage() {
  const animRef = useRef(null);
  const { active, started } = useSectionProgress(animRef);

  return (
    <div className="lp">
      <style>{css}</style>

      <a href="#animation" className="lp-skip">
        Skip to the animation
      </a>

<header className="fixed inset-x-0 top-0 z-30 flex items-center justify-between border-b border-neutral-200 bg-white/90 px-5 py-3 backdrop-blur md:px-12">
  <Link to="/" className="flex items-center rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-blue-600">
    <img
      src={`${base}logo_articia.png`}
      alt=""
      className="h-16 w-auto md:h-20"
    />
  </Link>

  <Link
    to="/auth/login"
    className="inline-flex min-h-[40px] items-center justify-center rounded-lg border border-neutral-200 bg-white px-5 text-sm font-semibold text-neutral-900 transition-colors hover:border-neutral-300 hover:bg-neutral-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600"
  >
    Sign in
  </Link>
</header>

      <main>
        {/* Hero */}
        <section className="lp-hero" aria-labelledby="lp-title">
          <div className="lp-hero__inner">
            <h1 id="lp-title">Handmade ceramics for your table and home.</h1>
            <p>
              Tajines, plates, bowls, cups, vases and pots, shaped and painted
              by hand.
            </p>
            <div className="lp-actions lp-actions--center">
              <Link to="/auth/register" className="lp-btn lp-btn--solid">
                Create an account
              </Link>
              <a href="#animation" className="lp-btn lp-btn--ghost">
                Scroll to explore
              </a>
            </div>
          </div>
        </section>

        {/* Animation + overlaid text */}
        <div ref={animRef} id="animation" className="lp-anim">
          <ScrollCanvasAnimation
            frameCount={180}
            framePath={`${base}animations/product/v1/frame_`}
            sectionHeight="400vh"
          >
            <p className="lp-hint" data-hidden={started}>
              Keep scrolling
            </p>
          </ScrollCanvasAnimation>

          <div className="lp-overlay">
            <div className="lp-overlay__stage">
              <div className="lp-scrim" aria-hidden="true" />

              {chapters.map((c, i) => (
                <div
                  key={c.title}
                  className="lp-chapter"
                  data-active={i === active}
                >
                  <h2>{c.title}</h2>
                  <p>{c.text}</p>
                  {c.cta && (
                    <div className="lp-actions">
                      <Link
                        to="/auth/register"
                        className="lp-btn lp-btn--light"
                        tabIndex={i === active ? 0 : -1}
                      >
                        Create an account
                      </Link>
                      <Link
                        to="/auth/login"
                        className="lp-btn lp-btn--outline-light"
                        tabIndex={i === active ? 0 : -1}
                      >
                        Sign in
                      </Link>
                    </div>
                  )}
                </div>
              ))}

              <div className="lp-rail" aria-hidden="true">
                <span />
              </div>
            </div>
          </div>
        </div>

      </main>
    </div>
  );
}

const css = `
.lp {
  --bg: #ffffff; --soft: #f6f6f7; --ink: #111318; --muted: #6b7280;
  --line: #e9e9ec; --blue: #2f6fd6;
  background: var(--bg); color: var(--ink);
  font-family: Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; line-height: 1.55;
}
.lp a:focus-visible { outline: 3px solid var(--blue); outline-offset: 3px; }

.lp-skip { position: absolute; left: -999px; top: .5rem; background: var(--ink); color: #fff;
  padding: .5rem 1rem; border-radius: 10px; font-weight: 600; text-decoration: none; }
.lp-skip:focus { left: .5rem; z-index: 40; }

.lp-topbar { position: fixed; inset: 0 0 auto 0; z-index: 30; display: flex; align-items: center;
  justify-content: space-between; padding: .75rem clamp(1.25rem, 4vw, 3rem);
  background: rgba(255,255,255,.92); backdrop-filter: blur(8px); border-bottom: 1px solid var(--line); }
.lp-brand { font-size: 1.35rem; font-weight: 700; font-style: italic; letter-spacing: -.01em;
  color: var(--ink); text-decoration: none; }

/* Buttons */
.lp-btn { display: inline-flex; align-items: center; justify-content: center; min-height: 44px;
  padding: .6rem 1.25rem; border-radius: 10px; border: 1px solid transparent;
  font: 600 .95rem/1 Inter, system-ui, sans-serif; text-decoration: none;
  transition: background-color .2s, border-color .2s, color .2s; }
.lp-btn--solid { background: var(--ink); color: #fff; }
.lp-btn--solid:hover { background: #2a2f3a; }
.lp-btn--ghost { background: #fff; color: var(--ink); border-color: var(--line); }
.lp-btn--ghost:hover { background: var(--soft); border-color: #d6d6db; }
.lp-btn--light { background: #fff; color: var(--ink); }
.lp-btn--light:hover { background: #e9e9ec; }
.lp-btn--outline-light { background: transparent; color: #fff; border-color: rgba(255,255,255,.6); }
.lp-btn--outline-light:hover { background: rgba(255,255,255,.14); }

/* Hero */
.lp-hero { min-height: 100svh; display: grid; place-items: center; text-align: center;
  padding: 6rem clamp(1.25rem, 6vw, 5rem) 4rem; background: var(--bg); }
.lp-hero__inner { max-width: 44rem; }
.lp-hero h1 { margin: 0 0 1rem; font-weight: 700; font-size: clamp(2.2rem, 6vw, 4rem);
  line-height: 1.08; letter-spacing: -.025em; animation: lp-rise .7s ease-out both; }
.lp-hero p { margin: 0 auto 2rem; max-width: 32rem; color: var(--muted); font-size: clamp(1.05rem, 2.2vw, 1.25rem);
  animation: lp-rise .7s .1s ease-out both; }
.lp-hero .lp-actions { animation: lp-rise .7s .2s ease-out both; }
@keyframes lp-rise { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: none; } }

/* Animation: the wrapper is the reference, the overlay stays pinned to the screen while scrolling */
.lp-anim { position: relative; }
.lp-overlay { position: absolute; inset: 0; pointer-events: none; z-index: 5; }
.lp-overlay__stage { position: sticky; top: 0; height: 100vh; height: 100svh; }
.lp-scrim { position: absolute; inset: 0;
  background: linear-gradient(to top, rgba(17,19,24,.78), transparent 50%),
              linear-gradient(to bottom, rgba(17,19,24,.35), transparent 20%); }

.lp-chapter { position: absolute; left: clamp(1.25rem, 6vw, 5rem); right: clamp(1.25rem, 6vw, 5rem);
  bottom: clamp(2.5rem, 12vh, 6rem); max-width: 32rem; color: #fff; opacity: 0; transform: translateY(12px);
  transition: opacity .45s ease, transform .45s ease; }
.lp-chapter[data-active="true"] { opacity: 1; transform: none; pointer-events: auto; }
.lp-chapter h2 { margin: 0 0 .5rem; font-weight: 700; font-size: clamp(1.8rem, 5vw, 3rem);
  line-height: 1.08; letter-spacing: -.02em; }
.lp-chapter p { margin: 0; max-width: 28rem; color: rgba(255,255,255,.85); font-size: clamp(1rem, 2vw, 1.15rem); }

.lp-actions { display: flex; flex-wrap: wrap; gap: .75rem; margin-top: 1.5rem; }
.lp-hero .lp-actions { margin-top: 0; }
.lp-actions--center { justify-content: center; }

.lp-rail { position: absolute; right: clamp(.75rem, 2vw, 1.5rem); top: 50%; width: 3px; height: 30vh;
  translate: 0 -50%; border-radius: 3px; background: rgba(255,255,255,.3); overflow: hidden; }
.lp-rail span { display: block; width: 100%; height: 100%; background: #fff;
  transform-origin: top; transform: scaleY(var(--p, 0)); }

.lp-hint { margin: 0; color: rgba(255,255,255,.85); transition: opacity .4s; }
.lp-hint[data-hidden="true"] { opacity: 0; }

/* Categories */
.lp-cats { padding: clamp(3.5rem, 9vw, 6rem) clamp(1.25rem, 6vw, 5rem); background: var(--soft); }
.lp-cats__inner { max-width: 60rem; margin: 0 auto; text-align: center; }
.lp-cats h2 { margin: 0 0 .5rem; font-weight: 700; font-size: clamp(1.8rem, 4vw, 2.6rem); letter-spacing: -.02em; }
.lp-cats p { margin: 0 0 2rem; color: var(--muted); }
.lp-cats__grid { list-style: none; margin: 0 0 2.5rem; padding: 0; display: grid; gap: .875rem;
  grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr)); }
.lp-cat { display: block; padding: 1.1rem 1rem; border: 1px solid var(--line); border-radius: 16px;
  background: #fff; color: var(--ink); font-weight: 600; text-decoration: none;
  box-shadow: 0 1px 3px rgba(17,19,24,.05); transition: border-color .2s, box-shadow .2s; }
.lp-cat:hover { border-color: #cfcfd6; box-shadow: 0 4px 12px rgba(17,19,24,.08); }
.lp-cats .lp-actions { margin-top: 0; }

@media (max-width: 600px) { .lp-rail { display: none; } .lp-chapter { max-width: none; } }
@media (prefers-reduced-motion: reduce) {
  .lp-hero h1, .lp-hero p, .lp-hero .lp-actions { animation: none; }
  .lp-chapter { transition: none; transform: none; }
}
`;
