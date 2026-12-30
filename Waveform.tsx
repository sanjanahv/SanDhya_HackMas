import React, { useRef, useEffect } from "react";

export type Track = {
  audio: HTMLAudioElement;
  samples?: Float32Array;
  rate?: number;
};
export async function decodeTrack(track: Track, blob: Blob) {
  const ctx = new OfflineAudioContext(1, 1, 22050);
  const data = await ctx.decodeAudioData(await blob.arrayBuffer());
  track.samples = data.getChannelData(0);
  track.rate = data.sampleRate;
}

export function Waveform({
  track,
  mic = false,
}: {
  track?: Track;
  mic?: boolean;
}) {
  const bars = useRef<HTMLDivElement>(null),
    clock = useRef<HTMLTimeElement>(null);
  useEffect(() => {
    let disposed = false,
      stream: MediaStream,
      ctx: AudioContext,
      analyser: AnalyserNode;
    const start = performance.now(),
      buffer = new Float32Array(1024);
    const levels = Array(44).fill(0);
    async function listen() {
      try {
        ctx = new AudioContext();
        await ctx.resume();
        if (disposed) return;
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (disposed) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        analyser = ctx.createAnalyser();
        analyser.fftSize = buffer.length;
        ctx.createMediaStreamSource(stream).connect(analyser);
      } catch {
        /* Speech recognition can still run without a level meter. */
      }
    }
    if (mic) void listen();
    function tick() {
      if (disposed || !bars.current || !clock.current) return;
      const time = mic
        ? (performance.now() - start) / 1000
        : track?.audio.currentTime || 0;
      let energy = 0,
        n = 0;
      if (analyser) {
        analyser.getFloatTimeDomainData(buffer);
        for (const v of buffer) energy += v * v;
        n = buffer.length;
      } else if (track?.samples && !track.audio.paused) {
        const end = Math.floor(time * track.rate);
        for (
          let i = Math.max(0, end - Math.ceil(track.rate * 0.055));
          i < Math.min(end, track.samples.length);
          i++
        ) {
          energy += track.samples[i] ** 2;
          n++;
        }
      }
      levels.shift();
      levels.push(n ? Math.min(1, Math.sqrt(energy / n) * (mic ? 9 : 5)) : 0);
      Array.from(bars.current.children).forEach((el: HTMLElement, i) => {
        el.style.height = 3 + levels[i] * 29 + "px";
      });
      clock.current.textContent =
        Math.floor(time / 60) +
        ":" +
        String(Math.floor(time % 60)).padStart(2, "0");
    }
    const timer = setInterval(tick, 50);
    return () => {
      disposed = true;
      clearInterval(timer);
      stream?.getTracks().forEach((t) => t.stop());
      void ctx?.close();
    };
  }, [track, mic]);
  return (
    <div className="wave">
      <div ref={bars} aria-hidden="true">
        {Array.from({ length: 44 }, (_, i) => (
          <i key={i} />
        ))}
      </div>
      <time ref={clock}>0:00</time>
    </div>
  );
}
