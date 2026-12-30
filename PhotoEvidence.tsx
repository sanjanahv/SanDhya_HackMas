import React, { useState } from "react";
import { ScanLine } from "lucide-react";
import { media } from "./api";
import "./photo-evidence.css";

type Rect = [number, number, number, number];
type Region = { rect: Rect; label: string; side: string; colour?: string };
type Photo = {
  id: string;
  features?: {
    version: string;
    summary: string;
    detail: string;
    extracted: string;
    uncertainty: string;
    hints: { label: string }[];
    objects: Region[];
    ocr: { status: string; lines: { text: string; rect: Rect }[] };
  };
  evidence?: { matched?: string[]; unverified?: string[] };
};

export function PhotoView({ photo, marked }: { photo: Photo; marked: boolean }) {
  const [boxes, show] = useState(false);
  const f = photo.features;
  const regions = [
    ...(f?.objects || []),
    ...(f?.ocr.lines || []).filter(l=>l.text.length>=3 || /\d/.test(l.text)).map(l => ({ rect: l.rect, label: "Text" })),
  ];
  return <>
    <div className="ff-photo">
      <img key={String(marked && !boxes)} className="full"
        src={media(photo, marked && !boxes ? ".jpg" : "")}
        alt={f?.summary || "Property photograph"} />
      {boxes && regions.map(({rect: [x, y, r, b], label}, i) =>
        <span className="ff-region" key={i} title={label} style={{
          left: x*100+"%", top: y*100+"%", width: (r-x)*100+"%", height: (b-y)*100+"%"
        }}><b>{label}</b></span>)}
    </div>
    {!!regions.length && <button className="outline" aria-pressed={boxes} onClick={()=>show(!boxes)}>
      <ScanLine size={16} /> {boxes ? "Hide regions" : "Inspect detected regions"}
    </button>}
  </>;
}

export function Evidence({ photo, full=false }: { photo: Photo; full?: boolean }) {
  const {features:f, evidence:e} = photo;
  if (!f && !e?.matched) return null;
  return <details className="ff-evidence" open={full}>
    <summary>{full ? "Image analysis" : "Why this matched"}</summary>
    {e?.matched?.map((m,i) => <div key={i} className="ff-hit">✓ {m}</div>)}
    {!!e?.unverified?.length && <div>Unverified · {e.unverified.join(" · ")}</div>}
    {f ? <>
      <strong>{f.summary}</strong>
      <div>{f.detail}</div>
      <div className="ff-tags">{f.hints.map(h => <span key={h.label}>{h.label}?</span>)}</div>
      <div>Visible text · {f.ocr.lines.filter(l=>l.text.length>=3 || /\d/.test(l.text)).map(l=>l.text).join(" / ") ||
        (f.ocr.status==="read" ? "None legible" : f.ocr.status)}</div>
      <small>{f.uncertainty}</small>
      {full && <small>{f.version} · {new Date(f.extracted).toLocaleString()}</small>}
    </> : <small>Legacy index · Reindex a copy to inspect regions and text.</small>}
  </details>;
}
