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
  mic,
}: {
  track?: Track;
  mic?: {current:number};
}) {
  const bars = useRef<HTMLDivElement>(null),
    clock = useRef<HTMLTimeElement>(null);
  useEffect(() => {
    let disposed=false;
    const start=performance.now();
    const levels=Array(44).fill(0);
    function tick() {
      if (disposed || !bars.current || !clock.current) return;
      const time = mic
        ? (performance.now() - start) / 1000
        : track?.audio.currentTime || 0;
      let energy = 0,
        n = 0;
      if(mic){
        energy=mic.current**2;
        n=1;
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
