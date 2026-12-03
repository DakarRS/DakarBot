import { useEffect, useRef, useState } from "react";
import { mountHero } from "./ascii/mount.js";

export function HeroScene() {
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef<ReturnType<typeof mountHero> | null>(null);
  const [lights, setLights] = useState(false);

  useEffect(() => {
    const mounted = mountHero(canvas.current!);
    scene.current = mounted;
    const timer = setTimeout(() => setLights(true), 1500);
    return () => { clearTimeout(timer); mounted.stop(); };
  }, []);
  useEffect(() => scene.current?.setLights(lights), [lights]);

  return (
    <>
      <canvas className="ascii" ref={canvas} aria-hidden="true" />
      <div className="hero-shade" aria-hidden="true" />
      <button className="lights mono" aria-pressed={lights} onClick={() => setLights(!lights)}>
        <span className="lights-dot" aria-hidden="true" />{lights ? "Fold the headlights" : "Pop the headlights"}
      </button>
    </>
  );
}
