// Small helpers that every screen uses.
/* The texts in the language of the person; studio/words.py explains it. t("...") or t`... ${value} ...`. */
export const language = await (await fetch("/api/words")).json();
export function t(text, ...values) {
  const key = typeof text === "string" ? text : text.reduce((all, part, at) => `${all}{${at - 1}}${part}`);
  return (language.words[key] || key).replace(/\{(\d+)\}/g, (_, at) => values[at] ?? "");
}
document.documentElement.lang = language.now;

/* What the programs beside this window say is Korean (studio/words.py, OUTSIDE). It is translated as it comes in. */
const escaped = text => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const pattern = text => new RegExp(`^${escaped(text).replace(/\\\{\d+\\\}/g, "([\\s\\S]*?)")}$`);
const bare = text => text.replace(/\{\d+\}/g, "").length;
const heardOf = language.now === "ko" ? [] : [...language.outside].sort((a, b) => bare(b) - bare(a)).map(key => [pattern(key), key]);
function told(text, depth = 0) {
  if (!heardOf.length || !/[가-힣]/.test(text)) return text;
  return text.split("\n").map(line => {
    const [, before, body, after] = line.match(/^(\s*)([\s\S]*?)(\s*)$/);
    const [, kind = "", said] = body.match(/^(\w+(?:Error|Exception): )?([\s\S]*)$/);
    for (const [looks, key] of heardOf) {
      const found = said.match(looks);
      if (found) return before + kind + t(key, ...found.slice(1).map(part => depth < 2 ? told(part, depth + 1) : part)) + after;
    }
    return depth && body.includes(", ") ? before + body.split(", ").map(part => told(part, depth + 1)).join(", ") + after : line;
  }).join("\n");
}
const SPOKEN = new Set(["error", "note", "log", "problem", "missing", "said"]);  // the fields that hold such messages
const spoken = (value, message = false) => typeof value === "string" ? message ? told(value) : value
  : Array.isArray(value) ? value.map(one => spoken(one, message))
  : value && typeof value === "object" ? Object.fromEntries(Object.entries(value).map(([key, one]) => [key, spoken(one, SPOKEN.has(key))])) : value;
/* Whether a line is meant for the person, not the trace of a mistake. */
let ours;
export const readable = line => /[가-힣]/.test(line) || (ours ||= Object.values(language.words).filter(value => bare(value) >= 6).map(pattern)).some(looks => looks.test(line));
export const $ = id => document.getElementById(id);
export function make(tag, props = {}, ...children) {
  const {dataset, style, ...rest} = props, e = Object.assign(document.createElement(tag), rest);
  if (dataset) Object.assign(e.dataset, dataset);
  if (style) e.style.cssText = style;
  e.append(...children.flat().filter(c => c != null && c !== false));
  return e;
}
export const button = (text, work, props = {}) => make("button", {textContent: text, onclick: act(work), ...props});
export const number = n => Math.round(n).toLocaleString(language.now);
export const url = (kind, name, key, more = "") => `/${kind}?name=${encodeURIComponent(name)}&key=${encodeURIComponent(key)}${more}`;
export const pressed = (e, on) => { e.setAttribute("aria-pressed", on); return e; };

export async function ask(path, body) {
  let reply;
  try {
    reply = await fetch(path, body ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {});
  } catch { throw new Error(t("프로그램이 꺼져 있습니다. FrameForge를 다시 켜 주세요.")); }
  const data = await reply.json();
  if (!reply.ok) throw Object.assign(new Error(told(data.error || "") || t("잘못된 응답입니다.")), {unexpected: data.unexpected});
  return heardOf.length ? spoken(data, path.startsWith("/api/log")) : data;
}
export const get = (what, query = {}) => ask(`/api/${what}?${new URLSearchParams(query)}`);

let gone = 0;
export function say(text, bad = false) {
  const toast = $("toast");
  toast.textContent = text; toast.className = bad ? "bad" : ""; 
  if (toast.matches(":popover-open")) toast.hidePopover();
  toast.showPopover();  // above an open dialog too
  clearTimeout(gone); gone = setTimeout(() => toast.hidePopover(), bad ? 9000 : 4000);
}
/* A message about what the person can put right is a line at the bottom; a mistake of the program gets the window for it. */
const heard = {trouble: null};
export const onTrouble = show => { heard.trouble = show; };
export function complain(problem) {
  if (problem.name !== "Error" || problem.unexpected) heard.trouble?.({what: t("방금 누른 일을 하다가 문제가 생겼습니다."), todo: t("한 번 더 눌러 보세요. 또 그러면 프로그램을 껐다 켜 주세요. 저장된 것은 그대로 있습니다."), detail: problem.stack || problem.message});
  else say(problem.message, true);
}
export const act = work => async event => {
  event?.preventDefault?.();
  try { await work(event); } catch (problem) { complain(problem); }
};

export function time(seconds) {
  const minutes = Math.max(1, Math.round(seconds / 60));
  return minutes < 60 ? t`${minutes}분` : t`${Math.floor(minutes / 60)}시간 ${minutes % 60}분`;
}

/* One save after the other, so that a quick undo never overtakes what it undoes. */
let chain = Promise.resolve(), waiting = 0, lost = 0;
const tell = () => ask("/api/saving", {waiting}).catch(() => {});  // forge.py lets these finish before the window goes
export function save(path, body) {
  waiting++; tell();
  const mine = chain.then(() => ask(path, body));
  chain = mine.catch(() => {}).then(() => { waiting--; tell(); });
  return mine.catch(problem => { lost++; say(t("저장하지 못했습니다. ") + problem.message, true); throw problem; });
}
export const saved = () => chain;
export const unsaved = () => lost;  // how many saves have failed so far
/* The tag editor of step 4 is a page of its own inside this one. Its saves stand in the same line, so that leaving the screen does not lose them. */
window.keep = body => save("/api/tags", body);

/* Thousands of pictures: cells are made as the person scrolls towards them. `items` may hold headings made by the screen. */
export function fill(box, items, draw, first = 150) {
  let at = 0;
  const end = make("i", {style: "grid-column:1/-1;height:1px"});
  const more = count => { const cells = items.slice(at, at + count).map(draw); at += cells.length; end.before(...cells); if (at >= items.length) { watch.disconnect(); end.remove(); } };
  const watch = new IntersectionObserver(seen => seen.some(s => s.isIntersecting) && more(first), {root: box.closest(".scroll"), rootMargin: "1200px"});
  box.replaceChildren(end);
  more(first);
  if (end.isConnected) watch.observe(end);
  return {until: index => { if (index >= at) more(index - at + 1); }, stop: () => watch.disconnect()};
}

/* The picture itself in its own size, not what the window shows of it. The clipboard only takes PNG. */
async function png(src) {
  const reply = await fetch(src);
  if (!reply.ok) throw new Error(t("그림을 찾지 못했습니다."));
  const file = await reply.blob();
  if (file.type === "image/png") return file;
  const picture = await createImageBitmap(file), sheet = make("canvas", {width: picture.width, height: picture.height});
  sheet.getContext("2d").drawImage(picture, 0, 0);
  return new Promise((good, bad) => sheet.toBlob(made => made ? good(made) : bad(new Error(t("그림을 복사하지 못했습니다."))), "image/png"));
}
const copy = act(async () => {
  const src = $("zoom").querySelector("img").getAttribute("src");
  try { await navigator.clipboard.write([new ClipboardItem({"image/png": png(src)})]); }  // a promise, so that a slow picture still counts as this press
  catch (problem) { console.warn(problem); throw new Error(t("그림을 복사하지 못했습니다. 한 번 더 눌러 보세요.")); }
  say(t("복사했습니다"));
});

/* The picture as large as the window. `list` holds {src, text}; the arrow keys go through it, a right click offers to copy it. */
export function zoom(list, at = 0) {
  const box = $("zoom");
  const show = () => box.replaceChildren(make("div", {className: "row"}, make("strong", {className: "grow", textContent: list[at].text || ""}),
    list.length > 1 && make("span", {className: "sub", textContent: t`${at + 1} / ${list.length}, 방향키로 넘깁니다`}), button(t("닫기 (Esc)"), () => box.close())),
    make("img", {src: list[at].src, alt: list[at].text || "", onclick: () => { if (!open) box.close(); }}));
  let open = false;  // whether the menu was there when the mouse went down: that click only closes it
  box.onpointerdown = () => { open = !!box.querySelector(".menu:popover-open"); };
  box.oncontextmenu = event => {
    if (event.target.tagName !== "IMG") return;
    event.preventDefault(); box.querySelector(".menu")?.remove();
    const item = (text, work) => button(text, event => { menu.remove(); box.focus(); return work(event); });
    const menu = make("div", {className: "menu", popover: "auto"}, item(t("이미지 복사 (Ctrl+C)"), copy), item(t("폴더에서 보기"), () => ask("/api/reveal", {src: list[at].src})));
    box.append(menu); menu.showPopover();
    menu.style.left = Math.min(event.clientX, innerWidth - menu.offsetWidth - 8) + "px"; menu.style.top = Math.min(event.clientY, innerHeight - menu.offsetHeight - 8) + "px";
    menu.firstChild.focus();
  };
  box.onkeydown = event => {
    if ((event.ctrlKey || event.metaKey) && event.code === "KeyC") { event.stopPropagation(); if (!event.repeat) copy(event); return; }
    const step = {ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}[event.key];
    if (step) { event.preventDefault(); event.stopPropagation(); at = (at + step + list.length) % list.length; show(); box.focus(); }
  };
  show(); if (!box.open) box.showModal();
}
export const typing = event => event.target.matches?.("input:not([type=checkbox]):not([type=radio]):not([type=range]),textarea,select") || $("zoom").open;
