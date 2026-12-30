// A running local Python process can outlive a web bundle update.
// Never display an unrelated directory or appointment list from an older API.
const clean = (s: string) =>
  s
    .toLowerCase()
    .replace(/['’]s\b/g, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
export function checkAnswer(query: string, state: any, answer: any) {
  // Older local processes cannot order sale confirmations. Only use dated
  // evidence for current site/client pairs and keep undated records explicit.
  if (answer.lookupVersion >= 3) return answer;
  const q = clean(query);
  if (
    /\b(sold|sell|sale|sales|bought|buy|purchased|buyer|buyers|purchaser|deal|deals)\b/.test(
      q,
    ) &&
    /\b(last|latest|most recent|first|earliest|oldest|newest|most recently)\b/.test(
      q,
    ) &&
    !/\b(photos?|pictures?|images?|meetings?|visits?|calls?|appointments?|not sold)\b/.test(
      q,
    )
  ) {
    const result = (text, rows = []) => ({
      query,
      text,
      kind: "history",
      source: "FlowFiles",
      clients: [...new Set(rows.map((r) => r.t.client))],
      sites: rows.map((r) => r.t.id),
    });
    if (
      /\b(month|week|year|yesterday|today|in|from|before|after|between|last \d+|last two|last three|how many|count)\b/.test(
        q,
      ) &&
      !q.includes("from us")
    )
      return result(
        "Restart FlowFiles to apply date, location or count filters to sales.",
      );
    const first = /\b(first|earliest|oldest)\b/.test(q);
    const names = state.clients.filter((c) =>
      (" " + q + " ").includes(" " + clean(c.name) + " "),
    );
    const id = q.match(/\bbda ?0*(\d+)\b/);
    const sites = state.sites.filter(
      (t) =>
        t.status === "Sold" &&
        (!names.length || names.some((c) => c.id === t.client)) &&
        (!id || Number(t.id.slice(4)) === Number(id[1])),
    );
    const dated = sites
      .map((t) => {
        const dates = state.meetings
          .filter(
            (e) =>
              e.site === t.id &&
              e.client === t.client &&
              e.outcome === "Confirmed" &&
              e.completed,
          )
          .map((e) => e.completed)
          .sort();
        return { t, time: Date.parse(t.soldAt || dates[0]) };
      })
      .filter((r) => Number.isFinite(r.time) && r.time <= Date.now())
      .sort((a, b) => (first ? a.time - b.time : b.time - a.time));
    const unknown = sites.length - dated.length;
    const caveat = unknown
      ? " " +
        unknown +
        " sold " +
        (unknown === 1 ? "site has" : "sites have") +
        " no recorded sale date."
      : "";
    if (!dated.length)
      return result("No dated sale confirmations found." + caveat);
    const rows = dated.filter((r) => r.time === dated[0].time);
    const date = new Date(rows[0].time).toLocaleDateString("en-GB", {
      day: "numeric",
      month: "long",
      year: "numeric",
    });
    const buyers = rows
      .map(
        ({ t }) =>
          (state.clients.find((c) => c.id === t.client)?.name ||
            "Unknown buyer") +
          " · " +
          t.id +
          " (site " +
          t.number +
          ")",
      )
      .join(", ");
    return result(
      (first ? "Earliest" : "Latest") +
        " recorded sale confirmation — " +
        buyers +
        " on " +
        date +
        "." +
        caveat,
      rows,
    );
  }
  if (answer.lookupVersion >= 2) return answer;

  const reply = (text: string, extra = {}) => ({
    kind: "records",
    source: "FlowFiles",
    query,
    text,
    clients: [],
    ...extra,
  });
  if (
    /\b(projects?|developments?)\b/.test(q) &&
    !/\b(meetings?|appointments?|visits?|calls?|events?|photos?|images?)\b/.test(
      q,
    )
  )
    return reply(
      "FlowFiles doesn't track project completions, so I can't give a project count. I can count completed meetings or confirmed clients.",
    );
  const named = q.match(
    /\b(?:clients?|buyers?|leads?) (?:named|called|by the name of|with the name|name is|name) (.+)$/,
  );
  const status = q.match(
    /\b(?:status|details) (?:of|for) (?:(?:the|my|a) )?(?:client |buyer |lead )?(.+)$/,
  );
  const candidate = (named || status)?.[1].split(
    / (?:s|today|tomorrow|yesterday|please|at|on|for|with|in|from|who|and|is|has|next|last|this|right now|currently|status|plot|site|meeting|appointment)\b/,
  )[0];
  if (
    candidate &&
    (named ||
      (answer.clients?.length === state.clients.length &&
        !/\b(all|clients|customers|buyers|leads|plots|sites|meetings|client|confirmed|rejected|reserved|available)\b/.test(
          candidate,
        )))
  ) {
    const matches = state.clients.filter((c) =>
      (" " + clean(c.name) + " ").includes(" " + candidate + " "),
    );
    if (!matches.length)
      return reply(
        "No clients found for " +
          candidate.replace(/(^| )\p{L}/gu, (l) => l.toUpperCase()) +
          ".",
        { missingClient: true },
      );
    if (matches.length > 1)
      return reply(
        "Which client do you mean? Choose a full name to continue.",
        { kind: "clarify", clients: matches.map((c) => c.id) },
      );
    const person = matches[0];
    if (
      /\bstatus\b/.test(q) &&
      !(answer.clients?.length === 1 && answer.clients[0] === person.id)
    )
      return reply(person.name + " — " + person.stage + ".", {
        clients: [person.id],
        sites: state.sites
          .filter((s) => s.interests?.[person.id])
          .map((s) => s.id),
      });
  }
  if (
    answer.kind === "calendar" &&
    /\b(?:how many|count|total)\b/.test(q) &&
    /\b(?:complete|completed|done|finish|finished|wrapped up)\b/.test(q) &&
    /\bmeetings?\b/.test(q)
  ) {
    // Legacy responses may have already truncated the calendar to 50 entries.
    if (
      !/\b(last week|this week|today|yesterday)\b/.test(q) ||
      answer.clients?.length ||
      /\bwith\b/.test(q)
    )
      return reply(
        "Restart FlowFiles to count completed meetings for these filters.",
      );
    const start = new Date();
    start.setHours(0, 0, 0, 0);
    const week = q.includes("week");
    start.setDate(
      start.getDate() -
        (week
          ? ((start.getDay() + 6) % 7) + (q.includes("last week") ? 7 : 0)
          : q.includes("yesterday")
            ? 1
            : 0),
    );
    const end = new Date(start);
    end.setDate(start.getDate() + (week ? 7 : 1));
    const events = state.meetings
      .filter(
        (e) =>
          e.completed &&
          new Date(e.completed) >= start &&
          new Date(e.completed) < end,
      )
      .map((e) => ({ ...e, phase: "Completed" }));
    return reply(
      events.length +
        " completed meeting" +
        (events.length === 1 ? "" : "s") +
        ".",
      { events },
    );
  }
  return answer;
}
