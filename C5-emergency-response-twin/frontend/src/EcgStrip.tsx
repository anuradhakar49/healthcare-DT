import { useEffect, useRef } from "react";

export function EcgStrip({
  samples,
  rhythm,
}: {
  samples: number[];
  rhythm: string;
}) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || samples.length < 4) return;
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    ctx.fillStyle = "#05080c";
    ctx.fillRect(0, 0, w, h);

    ctx.strokeStyle = "rgba(62, 224, 198, 0.07)";
    ctx.lineWidth = 1;
    for (let x = 0; x < w; x += 16) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }
    for (let y = 0; y < h; y += 16) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }
    ctx.strokeStyle = "rgba(62, 224, 198, 0.14)";
    for (let x = 0; x < w; x += 80) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }

    const min = Math.min(...samples);
    const max = Math.max(...samples);
    const span = Math.max(0.45, max - min);
    const hot = rhythm === "VF" || rhythm === "VT" || rhythm === "STEMI";
    const color = hot ? "#ff4d6d" : "#3ee0c6";

    ctx.save();
    ctx.beginPath();
    samples.forEach((v, i) => {
      const x = (i / (samples.length - 1)) * w;
      const y = h * 0.52 - ((v - (min + span / 2)) / span) * h * 0.7;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = color;
    ctx.shadowColor = color;
    ctx.shadowBlur = 10;
    ctx.lineWidth = 1.8;
    ctx.lineJoin = "round";
    ctx.stroke();
    ctx.restore();

    ctx.fillStyle = color;
    const last = samples[samples.length - 1];
    const lx = w - 1;
    const ly = h * 0.52 - ((last - (min + span / 2)) / span) * h * 0.7;
    ctx.beginPath();
    ctx.arc(lx, ly, 2.2, 0, Math.PI * 2);
    ctx.fill();
  }, [samples, rhythm]);

  return <canvas ref={ref} className="ecg-canvas" />;
}
