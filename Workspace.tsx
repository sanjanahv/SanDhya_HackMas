import React, { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Images,
  Mic, SlidersHorizontal,
  Search,
  Users,
  X,
  History,
} from "lucide-react";
import { media } from "./api";

export function AskBar({
  q,
  type,
  results,
  clear,
  voice, settings,
  search,
  clients,
  modal,
  pending,
  listener,
}) {
  const box = useRef<HTMLInputElement>(null);
  const [expanded, expand] = useState(false),
    [index, pick] = useState(-1);
  useEffect(() => {
    function shortcut(e: KeyboardEvent) {
      if (modal || listener || e.defaultPrevented) return;
      if (
        ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") ||
        (e.key === "/" &&
          !/INPUT|TEXTAREA|SELECT/.test((e.target as Element)?.tagName))
      ) {
        e.preventDefault();
        box.current?.focus();
        box.current?.select();
        expand(true);
      }
    }
    document.addEventListener("keydown", shortcut);
    return () => document.removeEventListener("keydown", shortcut);
  }, [modal, listener]);
  const examples = [
    { icon: CalendarDays, label: "Upcoming meetings" },
    { icon: History, label: "Latest sale" },
    { icon: Images, label: "Property photographs" },
    { icon: Users, label: "Confirmed clients" },
  ];
  const term = q.trim().toLowerCase();
  const items =
    term.length < 2
      ? examples
      : [
          ...clients
            .filter((c) => c.name.toLowerCase().includes(term))
            .slice(0, 3)
            .map((c) => ({ icon: Users, label: "Status of " + c.name })),
          ...examples.filter((x) => x.label.toLowerCase().includes(term)),
        ];
  const visible =
    expanded && !pending && !listener && !modal && items.length > 0;
  function choose(e, label) {
    expand(false);
    pick(-1);
    box.current?.blur();
    search(e, label);
  }
  return (
    <form
      className={"search" + (pending ? " working" : "")}
      onSubmit={(e) =>
        choose(e, visible && items[index] ? items[index].label : q)
      }
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node)) expand(false);
      }}
    >
      <button title="Search">
        <Search />
      </button>
      <input
        ref={box}
        id="query"
        role="combobox"
        aria-label="Ask about properties"
        aria-autocomplete="list"
        aria-controls="askChoices"
        aria-expanded={visible}
        autoComplete="off"
        aria-activedescendant={
          visible && items[index] ? "ask-" + index : undefined
        }
        placeholder="Ask about plots, clients or meetings…"
        value={q}
        onFocus={() => {
          pick(-1);
          expand(true);
        }}
        onClick={() => expand(true)}
        onChange={(e) => {
          type(e.target.value);
          expand(true);
          pick(-1);
        }}
        onKeyDown={(e) => {
          if (e.key === "Escape") {
            e.stopPropagation();
            expand(false);
            pick(-1);
            box.current?.blur();
          }
          if (visible && ["ArrowDown", "ArrowUp"].includes(e.key)) {
            e.preventDefault();
            pick(
              e.key === "ArrowDown"
                ? (index + 1) % items.length
                : index <= 0
                  ? items.length - 1
                  : index - 1,
            );
          }
        }}
      />
      {q || results ? (
        <button
          type="button"
          title="Clear"
          onClick={() => {
            clear();
            expand(false);
            pick(-1);
          }}
        >
          <X />
        </button>
      ) : (
        <kbd>Ctrl K</kbd>
      )}
      <button type="button" title="Voice settings" onClick={()=>{expand(false);settings()}}><SlidersHorizontal/></button>
      <button
        type="button"
        title="Voice search"
        className="micButton"
        onClick={() => {
          expand(false);
          voice();
        }}
      >
        <Mic />
      </button>
      {visible && (
        <div
          id="askChoices"
          className="suggest"
          role="listbox"
          aria-label="Suggested searches"
        >
          <div className="caption">
            {term.length > 1 ? "Suggestions" : "Try asking"}
          </div>
          {items.map(({ icon: Icon, label }, i) => (
            <button
              key={label + i}
              type="button"
              id={"ask-" + i}
              role="option"
              aria-selected={i === index}
              onPointerDown={(e) => e.preventDefault()}
              onClick={(e) => choose(e, label)}
            >
              <Icon />
              {label}
              <ArrowRight />
            </button>
          ))}
        </div>
      )}
    </form>
  );
}

export function PhotoDock({ items, filtered, open, previewPhoto }) {
  const reel = useRef<HTMLDivElement>(null);
  const [edges, setEdges] = useState([true, false]);
  const first = items[0]?.id;
  useEffect(() => {
    const r = reel.current;
    function check() {
      setEdges([
        r.scrollLeft < 2,
        r.scrollLeft + r.clientWidth >= r.scrollWidth - 2,
      ]);
    }
    previewPhoto("");
    r.scrollLeft = 0;
    check();
    const observer = new ResizeObserver(check);
    observer.observe(r);
    r.addEventListener("scroll", check);
    return () => {
      observer.disconnect();
      r.removeEventListener("scroll", check);
    };
  }, [first, items.length, filtered]);
  function shift(dir) {
    const r = reel.current;
    r.scrollBy({
      left: dir * (r.clientWidth + 8),
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "auto"
        : "smooth",
    });
  }
  return (
    <div className="strip">
      <div className="row">
        <b>
          <Images />
          {filtered ? "Nearest images" : "Plot photos"}
          <sup>{items.length}</sup>
        </b>
        <div className="dockActions">
          {[-1, 1].map((dir, i) => (
            <button
              key={dir}
              title={i ? "Next photos" : "Previous photos"}
              disabled={edges[i]}
              onClick={() => shift(dir)}
            >
              {i ? <ChevronRight /> : <ChevronLeft />}
            </button>
          ))}
          <button
            onClick={() => open(filtered ? "Search results" : "Photo library")}
          >
            View all <ArrowRight />
          </button>
        </div>
      </div>
      <div ref={reel} className="reel" key={first}>
        {items.map((m, i) => (
          <button
            key={m.id}
            onPointerEnter={(e) => {
              if (e.pointerType === "mouse" && m.ref) previewPhoto(m.id);
            }}
            onPointerLeave={() => previewPhoto("")}
            onFocus={(e) => {
              if (e.currentTarget.matches(":focus-visible") && m.ref)
                previewPhoto(m.id);
            }}
            onBlur={() => previewPhoto("")}
            onClick={() => {
              previewPhoto("");
              open("Photograph", m);
            }}
            title={m.landmark || m.address}
            aria-label={m.site + " " + (m.landmark || m.address || "")}
          >
            <img
              src={media(m)}
              alt={m.landmark || m.address || "Plot"}
              loading="lazy"
            />
            <span>
              {m.site?.startsWith("PHOTO-")
                ? "#" + m.site.slice(6)
                : m.site || "#" + (i + 1)}
            </span>
          </button>
        ))}
        {!items.length && <small>No photos to display</small>}
      </div>
    </div>
  );
}
