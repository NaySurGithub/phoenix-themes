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
    border: pick(tokens, d, "border-subtle", "background-mod-subtle"),
  };
  return Object.entries(vars)
    .map(([k, v]) => `--${k}:${/^#[0-9a-f]{3,8}$/i.test(v) ? v : "transparent"}`)
    .join(";");
}

const PREVIEW = `
  <div class="pv-rail"><i></i><i></i><i></i><i></i><i></i></div>
  <div class="pv-side">
    <div class="pv-head"><b></b></div>
    <div class="pv-ch"><s style="width:52%"></s></div>
    <div class="pv-ch sel"><s style="width:40%"></s></div>
    <div class="pv-ch"><s style="width:60%"></s></div>
    <div class="pv-ch"><s style="width:34%"></s></div>
    <div class="pv-ch"><s style="width:48%"></s></div>
    <div class="pv-user"><i></i><s></s></div>
  </div>
  <div class="pv-chat">
    <div class="pv-head"><b></b></div>
    <div class="pv-msgs">
      <div class="pv-msg"><i></i><b></b><s></s><s></s></div>
      <div class="pv-msg mention"><i></i><b></b><s></s><a></a></div>
      <div class="pv-msg"><i></i><b></b><s></s><s></s></div>
    </div>
    <div class="pv-input"><s></s></div>
  </div>
  <div class="pv-members"><s></s>
    <div class="pv-mem"><i></i><s></s></div>
    <div class="pv-mem"><i></i><s></s></div>
    <div class="pv-mem"><i></i><s></s></div>
  </div>`;

function el(tag, attrs = {}, text) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text != null) node.textContent = text;
  return node;
}

function card(theme) {
  const mode = theme.modes.includes(state.mode) ? state.mode : theme.modes[0];
  const root = el("article", { class: "card" });

  const pv = el("div", { class: "pv", role: "img", "aria-label": `${theme.name} in Phoenix, ${mode} mode`, style: previewStyle(theme, mode) });
  pv.innerHTML = PREVIEW;
  root.append(pv);

  const body = el("div", { class: "card-body" });
  body.append(el("h2", {}, theme.name), el("div", { class: "by" }, `by ${theme.author}`));

  const badges = el("div", { class: "badges" });
  if (theme.native) badges.append(el("span", { class: "badge native" }, "Made for Phoenix"));
  badges.append(
    theme.grade === "full"
      ? el("span", { class: "badge full" }, "Full palette")
      : el("span", { class: "badge", title: "Recolors part of the window; the rest keeps Phoenix's colors" }, `Partial · ${Math.max(theme.coverage.dark, theme.coverage.light)}/${theme.core} key colors`)
  );
  if (theme.modes.length === 1) badges.append(el("span", { class: "badge" }, `${theme.modes[0] === "dark" ? "Dark" : "Light"} only`));
  if (theme.background_image && !theme.native) badges.append(el("span", { class: "badge note", title: "Phoenix themes can't show pictures, so only the colors come across" }, "No background image"));
  body.append(badges);

  if (theme.description) body.append(el("p", { class: "desc" }, theme.description));

  const meta = el("div", { class: "meta" });
  if (theme.downloads) meta.append(el("span", { title: "Downloads on the BetterDiscord store" }, `↓ ${number.format(theme.downloads)}`));
  if (theme.stars) meta.append(el("span", { title: "Stars on GitHub" }, `★ ${number.format(theme.stars)}`));
  meta.append(el("span", {}, theme.origin === "betterdiscord" ? "BetterDiscord store" : "GitHub"));
  body.append(meta);

  const actions = el("div", { class: "actions" });
  const copy = el("button", { class: "btn primary", type: "button" }, "Copy link");
  copy.addEventListener("click", () => copyLink(theme));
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

async function copyLink(theme) {
  try {
    await navigator.clipboard.writeText(theme.install);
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

  const grid = $("grid");
  grid.replaceChildren(...list.map(card));
  $("count").textContent = `${list.length} ${list.length === 1 ? "theme" : "themes"}`;
  $("empty").hidden = list.length > 0;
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
  $("sort").addEventListener("change", (e) => { state.sort = e.target.value; render(); });
  let timer;
  $("q").addEventListener("input", (e) => {
    clearTimeout(timer);
    timer = setTimeout(() => { state.q = e.target.value; render(); }, 120);
  });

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
    $("stats").textContent = "The theme list could not be loaded. Try reloading the page.";
    console.error(err);
  }
}

main();
