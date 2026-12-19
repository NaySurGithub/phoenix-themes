"use strict";

// Phoenix's own colors, used for whatever a theme leaves unset, as Phoenix does.
const DEFAULTS = {
  dark: {
    "background-base-lowest": "#121214",
    "background-base-lower": "#18181b",
    "background-base-low": "#1d1d21",
    "background-surface-high": "#26262b",
    "background-surface-higher": "#2e2e34",
    "background-floating": "#202024",
    "background-brand": "#5865f2",
    "text-default": "#dbdee1",
    "text-muted": "#8e9099",
    "text-strong": "#f2f3f5",
    "text-link": "#00a8fc",
    "icon-default": "#b5bac1",
    "background-modifier-selected": "#ffffff14",
    "mention-background": "#f0b2321a",
    "border-subtle": "#ffffff12",
    "status-danger": "#f23f43",
    "background-mod-strong": "#ffffff1f",
  },
  light: {
    "background-base-lowest": "#e3e5e8",
    "background-base-lower": "#f2f3f5",
    "background-base-low": "#ffffff",
    "background-surface-high": "#ffffff",
    "background-surface-higher": "#ebedef",
    "background-floating": "#ebedef",
    "background-brand": "#5865f2",
    "text-default": "#313338",
    "text-muted": "#5c5e66",
    "text-strong": "#060607",
    "text-link": "#006ce7",
    "icon-default": "#4e5058",
    "background-modifier-selected": "#0000000f",
    "mention-background": "#f0b23226",
    "border-subtle": "#00000014",
    "status-danger": "#da373c",
    "background-mod-strong": "#0000001f",
  },
};

const state = { themes: [], kind: "all", mode: "dark", full: false, sort: "popular", q: "" };
const $ = (id) => document.getElementById(id);
const number = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });

function pick(tokens, defaults, ...names) {
  for (const name of names) if (tokens[name]) return tokens[name];
  for (const name of names) if (defaults[name]) return defaults[name];
  return "transparent";
}

function previewStyle(theme, mode) {
  const tokens = theme.preview[mode] || {};
  const d = DEFAULTS[mode];
  const vars = {
    lowest: pick(tokens, d, "background-base-lowest"),
    lower: pick(tokens, d, "background-base-lower"),
    chat: pick(tokens, d, "chat-background-default", "background-base-low"),
    surface: pick(tokens, d, "background-surface-high", "background-surface-higher"),
    "surface-high": pick(tokens, d, "background-surface-high"),
    "surface-higher": pick(tokens, d, "background-surface-higher"),
    floating: pick(tokens, d, "background-floating", "background-base-lowest"),
    input: pick(tokens, d, "channeltextarea-background", "background-surface-high"),
    brand: pick(tokens, d, "background-brand", "text-brand"),
    "brand-text": pick(tokens, d, "text-brand", "background-brand"),
    text: pick(tokens, d, "text-default", "interactive-text-default"),
    muted: pick(tokens, d, "text-muted", "interactive-text-default"),
    strong: pick(tokens, d, "text-strong", "interactive-text-active", "text-default"),
    link: pick(tokens, d, "text-link"),
    icon: pick(tokens, d, "icon-default", "icon-muted"),
    selected: pick(tokens, d, "background-modifier-selected", "background-mod-normal"),
    mention: pick(tokens, d, "mention-background"),
    "mention-fg": pick(tokens, d, "mention-foreground", "text-brand", "background-brand"),
    border: pick(tokens, d, "border-subtle", "background-mod-subtle"),
    channel: pick(tokens, d, "channels-default", "interactive-text-default", "text-muted"),
    placeholder: pick(tokens, d, "input-placeholder-text-default", "text-muted"),
    header: pick(tokens, d, "header-primary", "text-strong"),
    danger: pick(tokens, d, "status-danger"),
    hover: pick(tokens, d, "background-mod-strong", "background-modifier-hover", "background-mod-normal"),
  };
  return Object.entries(vars)
    .map(([k, v]) => `--${k}:${/^#[0-9a-f]{3,8}$/i.test(v) ? v : "transparent"}`)
    .join(";");
}

// A drawing of Phoenix's window at 1000×620, scaled to fit. Every color
// comes from the theme; names, avatars and servers are made up.
const ic = (name, cls = "") => `<svg class="ic ${cls}"><use href="#i-${name}"/></svg>`;
const av = (letter, color) => `<span class="av" style="--c:${color}">${letter}</span>`;
const PREVIEW = `
<div class="d-title">
  <span class="d-lights"><i></i><i></i><i></i></span>
  <span class="d-arrows">${ic("back")}${ic("fwd")}</span>
  <span class="d-tt"><b>PT</b>Phoenix Themes</span>
  <span class="d-tr">${ic("inbox")}${ic("help")}</span>
</div>
<div class="d-main">
  <nav class="d-rail">
    <span class="srv home">${ic("chat")}<em>12</em></span>
    <hr>
    <span class="srv" style="--c:#c2410c">PT</span>
    <span class="srv sel" style="--c:#3157c4">GD</span>
    <span class="srv" style="--c:#1d7a4f">AR<em>3</em></span>
    <span class="srv" style="--c:#7a3d9e">LO</span>
    <span class="srv" style="--c:#8a5f00">MC</span>
    <span class="srv add">${ic("plus")}</span>
  </nav>
  <aside class="d-side">
    <header>Phoenix Themes ${ic("down", "sm")}</header>
    <div class="d-chs">
      <div class="ch">${ic("cal")}Events</div>
      <hr>
      <div class="ch">${ic("hash")}welcome</div>
      <div class="ch sel">${ic("hash")}general</div>
      <div class="ch unread">${ic("hash")}themes</div>
      <div class="ch">${ic("hash")}showcase</div>
      <div class="ch">${ic("voice")}Lounge</div>
    </div>
    <footer class="d-user">
      ${av("Y", "#c2410c")}<span class="u"><b>you</b><small>Online</small></span>
      <span class="d-tools">${ic("mic")}${ic("head")}${ic("gear")}</span>
    </footer>
  </aside>
  <section class="d-chat">
    <header>${ic("hash")}<b>general</b><span class="d-hi">${ic("thread")}${ic("bell")}${ic("pin")}${ic("people")}</span><span class="d-search">Search Phoenix Themes ${ic("search", "sm")}</span></header>
    <div class="d-msgs">
      <div class="msg">${av("M", "#1d7a4f")}<div><p class="h"><b style="color:#43b581">mira</b><time>Yesterday at 8:35 PM</time></p><p>has anyone tried the new themes on Phoenix?</p><p>the native client is so much faster</p></div></div>
      <div class="msg mention"><span class="reply"><i></i>${av("M", "#1d7a4f")}<b style="color:#43b581">mira</b> has anyone tried the new themes on Phoenix?</span>${av("K", "#3157c4")}<div><p class="h"><b>kai</b><time>Yesterday at 8:36 PM</time></p><p><span class="at">@you</span> this one looks great in dark mode</p></div></div>
      <div class="msg">${av("Y", "#c2410c")}<div><p class="h"><b class="me">you</b><time>Yesterday at 8:38 PM</time></p><p>installing it now, the link is <a>naysurgithub.github.io/phoenix-themes</a></p></div></div>
      <div class="d-new"><span>December 19, 2026</span><em>NEW</em></div>
      <div class="msg">${av("L", "#7a3d9e")}<div><p class="h"><b style="color:#f0b232">lou</b><time>12:37 AM</time></p><p>the shader ones are wild 🔥</p></div></div>
    </div>
    <div class="d-input">${ic("plus")}<span>Message #general</span><span class="d-ii">${ic("gift")}${ic("gif")}${ic("smile")}</span></div>
  </section>
  <aside class="d-members">
    <div class="grp">Online · 3</div>
    <div class="mem">${av("M", "#1d7a4f")}<b style="color:#43b581">mira</b></div>
    <div class="mem">${av("K", "#3157c4")}<span><b>kai</b><small>Playing a game</small></span></div>
    <div class="mem">${av("Y", "#c2410c")}<b>you</b></div>
    <div class="grp">Offline · 2</div>
    <div class="mem off">${av("L", "#7a3d9e")}<b>lou</b></div>
    <div class="mem off">${av("S", "#8a5f00")}<b>sam</b></div>
  </aside>
</div>`;

function stat(icon, value, title) {
  const node = el("span", { title });
  node.innerHTML = `<svg class="ic-inline" aria-hidden="true"><use href="#i-${icon}"/></svg>`;
  node.append(document.createTextNode(value));
  return node;
}

function el(tag, attrs = {}, text) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text != null) node.textContent = text;
  return node;
}

function card(theme) {
  const mode = theme.modes.includes(state.mode) ? state.mode : theme.modes[0];
  const root = el("article", { class: "card" });

  const pv = el("button", { class: "pv", type: "button", "aria-expanded": "false", "aria-label": `${theme.name} in Phoenix, ${mode} mode. Show larger` });
  const drawing = el("div", { class: "pvx", style: previewStyle(theme, mode), "aria-hidden": "true" });
  drawing.innerHTML = PREVIEW;
  pv.append(drawing);
  pv.addEventListener("click", () => toggleOpen(root, pv));
  root.append(pv);

  const body = el("div", { class: "card-body" });
  body.append(el("h2", {}, theme.name), el("div", { class: "by" }, `by ${theme.author}`));

  const badges = el("div", { class: "badges" });
  if (theme.native) badges.append(el("span", { class: "badge native" }, "Made for Phoenix"));
  badges.append(
    theme.grade === "full"
      ? el("span", { class: "badge" }, "Full palette")
      : el("span", { class: "badge", title: "Recolors part of the window; the rest keeps Phoenix's colors" }, `Partial · ${Math.max(theme.coverage.dark, theme.coverage.light)}/${theme.core} key colors`)
  );
  if (theme.adapted) {
    badges.append(el("span", {
      class: "badge note",
      title: theme.adapted.generated_backgrounds
        ? `This ${theme.adapted.family}-style theme shows a picture behind Discord. Its colors are kept, and matching backgrounds were generated for Phoenix.`
        : `This ${theme.adapted.family}-style theme uses its own color names; they were matched to Phoenix's.`,
    }, theme.adapted.generated_backgrounds ? "Adapted · backgrounds generated" : "Adapted"));
  }
  if (theme.modes.length === 1) badges.append(el("span", { class: "badge" }, `${theme.modes[0] === "dark" ? "Dark" : "Light"} only`));
  if (theme.background_image && !theme.native && !(theme.adapted && theme.adapted.generated_backgrounds)) badges.append(el("span", { class: "badge note", title: "Phoenix themes can't show pictures, so only the colors come across" }, "No background image"));
  body.append(badges);

  if (theme.description) body.append(el("p", { class: "desc" }, theme.description));

  const meta = el("div", { class: "meta" });
  if (theme.downloads) meta.append(stat("dl", number.format(theme.downloads), "Downloads on the BetterDiscord store"));
  if (theme.stars) meta.append(stat("star", number.format(theme.stars), "Stars on GitHub"));
  meta.append(el("span", {}, theme.origin === "betterdiscord" ? "BetterDiscord store" : "GitHub"));
  body.append(meta);

  const actions = el("div", { class: "actions" });
  const copy = el("button", { class: "btn primary", type: "button" }, "Copy link");
  copy.addEventListener("click", () => copyLink(theme, copy));
  actions.append(copy);
  if (theme.download) actions.append(el("a", { class: "btn", href: theme.download, download: `${theme.id}.theme.css` }, "Download"));
  actions.append(el("a", { class: "btn", href: theme.page, rel: "noopener" }, "Source"));
  body.append(actions);

  root.append(body);
  return root;
}

let toastTimer;
function toast(message) {
  const node = $("toast");
  node.textContent = message;
  node.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => node.classList.remove("show"), 3600);
}

async function copyLink(theme, button) {
  try {
    await navigator.clipboard.writeText(theme.install);
    if (button) {
      button.textContent = "Copied";
      button.classList.add("done");
      setTimeout(() => { button.textContent = "Copy link"; button.classList.remove("done"); }, 2200);
    }
    toast(`Link copied. In Sunbird → Themes, click Install from URL and paste it.`);
  } catch {
    window.prompt("Copy this link, then paste it in Sunbird → Themes → Install from URL:", theme.install);
  }
}

function popularity(t) {
  return (t.downloads || 0) + (t.stars || 0) * 400;
}

function render() {
  const q = state.q.trim().toLowerCase();
  let list = state.themes.filter((t) => {
    if (state.kind === "native" && !t.native) return false;
    if (state.kind === "converted" && t.native) return false;
    if (state.full && t.grade !== "full") return false;
    if (q && !`${t.name} ${t.author} ${t.description || ""} ${(t.tags || []).join(" ")}`.toLowerCase().includes(q)) return false;
    return true;
  });
  const sorters = {
    popular: (a, b) => (b.native - a.native) || popularity(b) - popularity(a),
    name: (a, b) => a.name.localeCompare(b.name, "en", { sensitivity: "base" }),
    coverage: (a, b) => Math.max(b.coverage.dark, b.coverage.light) - Math.max(a.coverage.dark, a.coverage.light) || popularity(b) - popularity(a),
  };
  list = list.slice().sort(sorters[state.sort]);

  state.list = list;
  state.shown = 0;
  $("grid").replaceChildren();
  showMore();
  $("count").textContent = `${list.length} ${list.length === 1 ? "theme" : "themes"}`;
  $("empty").hidden = list.length > 0;
  if (!list.length) {
    $("empty-text").textContent = state.q.trim()
      ? `No theme matches “${state.q.trim()}” with these filters.`
      : "No theme matches these filters.";
  }
}

// Cards are added a page at a time as the visitor scrolls.
const PAGE = 36;
function showMore() {
  const next = state.list.slice(state.shown, state.shown + PAGE);
  state.shown += next.length;
  $("grid").append(...next.map(card));
  $("more").hidden = state.shown >= state.list.length;
  fitPreviews();
}

// The drawing is laid out at 1000px wide; each preview scales it to its own width.
function fitPreviews(root = document) {
  const first = root.querySelector(".card:not(.open):not(.skeleton) .pv");
  if (first) document.documentElement.style.setProperty("--pv-scale", String(first.clientWidth / 1000));
}

// Opening a card spans it across the grid and draws its preview large, in place.
function toggleOpen(card, pv) {
  const open = !card.classList.contains("open");
  document.querySelectorAll(".card.open").forEach((c) => {
    c.classList.remove("open");
    c.querySelector(".pv").style.removeProperty("--pv-scale");
    c.querySelector(".pv").setAttribute("aria-expanded", "false");
  });
  if (!open) return;
  card.classList.add("open");
  pv.setAttribute("aria-expanded", "true");
  pv.style.setProperty("--pv-scale", String(pv.clientWidth / 1000));
  card.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}

function bindSegment(attr, key) {
  document.querySelectorAll(`[data-${attr}]`).forEach((button) => {
    button.addEventListener("click", () => {
      state[key] = button.dataset[attr];
      document.querySelectorAll(`[data-${attr}]`).forEach((b) => b.setAttribute("aria-checked", String(b === button)));
      render();
    });
  });
}

function resetFilters() {
  Object.assign(state, { kind: "all", full: false, q: "" });
  $("q").value = "";
  $("full").checked = false;
  document.querySelectorAll("[data-kind]").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.kind === "all")));
  render();
}

// Placeholder cards while the catalog loads.
function showSkeletons() {
  const shell = `<div class="pv"></div><div class="card-body"><div class="line title"></div><div class="line short"></div><div class="line"></div></div>`;
  $("grid").replaceChildren(...Array.from({ length: 6 }, () => {
    const node = el("div", { class: "card skeleton", "aria-hidden": "true" });
    node.innerHTML = shell;
    return node;
  }));
}

// Links can open a filtered view: ?kind=native|converted&mode=light&q=nord
function readParams() {
  const params = new URLSearchParams(location.search);
  const kind = params.get("kind");
  const mode = params.get("mode");
  if (["all", "native", "converted"].includes(kind)) state.kind = kind;
  if (["dark", "light"].includes(mode)) state.mode = mode;
  if (params.get("q")) state.q = $("q").value = params.get("q");
  document.querySelectorAll("[data-kind]").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.kind === state.kind)));
  document.querySelectorAll("[data-mode]").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.mode === state.mode)));
}

async function main() {
  readParams();
  bindSegment("kind", "kind");
  bindSegment("mode", "mode");
  $("full").addEventListener("change", (e) => { state.full = e.target.checked; render(); });
  new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting) && state.list && state.shown < state.list.length) showMore();
  }, { rootMargin: "800px" }).observe($("more"));
  $("more").addEventListener("click", showMore);
  new ResizeObserver(() => fitPreviews()).observe($("grid"));
  $("reset").addEventListener("click", resetFilters);
  $("retry").addEventListener("click", () => location.reload());
  $("sort").addEventListener("change", (e) => { state.sort = e.target.value; render(); });
  let timer;
  $("q").addEventListener("input", (e) => {
    clearTimeout(timer);
    timer = setTimeout(() => { state.q = e.target.value; render(); }, 120);
  });

  showSkeletons();
  try {
    const data = window.__THEMES__ || (await (await fetch("data/themes.json", { cache: "no-cache" })).json());
    state.themes = data.themes;
    const native = data.themes.filter((t) => t.native).length;
    const full = data.themes.filter((t) => t.grade === "full").length;
    $("stats").textContent = `${data.themes.length} themes · ${native} made for Phoenix · ${full} with a full palette · ${data.checked} checked`;
    const when = new Date(data.generated);
    $("updated").textContent = `Last rebuilt ${when.toLocaleString("en", { dateStyle: "medium", timeStyle: "short" })}.`;
    render();
  } catch (err) {
    $("grid").replaceChildren();
    $("stats").textContent = "";
    $("error").hidden = false;
    console.error(err);
  }
}

main();
