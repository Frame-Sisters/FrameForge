// The page side of the FrameForge nodes. Each node keeps its settings as JSON in one hidden "data" widget,
// so they are saved with the workflow and with every picture.
import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { t, shown } from "./i18n.js";
import { complete } from "./complete.js";

const PROMPT = "FrameForgePrompt", LORA = "FrameForgeLora", DRAW = "FrameForgeDraw", XY = "FrameForgeXY";
const TIERS = [t("보통"), t("크게"), t("더 크게"), t("최대")];  // the largest stays near the 1536 x 1536 pixels of the Anima model card
const ANIMA_SHAPES = [  // ratio, what it is for, width and height in each tier
  ["9:16", t("폰 화면"), [[720, 1280], [864, 1536], [1008, 1792], [1152, 2048]]],
  ["2:3", t("1인 전신"), [[832, 1216], [1024, 1536], [1152, 1728], [1248, 1888]]],
  ["3:4", t("1인 기본"), [[896, 1152], [1120, 1440], [1248, 1600], [1344, 1728]]],
  ["5:6", t("2인 세로"), [[960, 1152], [1184, 1408], [1280, 1536], [1408, 1664]]],
  ["1:1", t("정사각"), [[1024, 1024], [1280, 1280], [1408, 1408], [1536, 1536]]],
  ["4:3", t("2인 가로"), [[1152, 896], [1440, 1120], [1600, 1248], [1728, 1344]]],
  ["3:2", t("넓은 장면"), [[1216, 832], [1536, 1024], [1728, 1152], [1888, 1248]]],
  ["16:9", t("배경화면"), [[1280, 720], [1536, 864], [1792, 1008], [2048, 1152]]],
];
const OWN_SHAPE = ["20:27", t("1인 크게"), [[1280, 1728]]];  // one size only
const SDXL_SHAPES = [  // the first tier is what SDXL models learned at; the larger the picture, the more often bodies come out doubled
  ["9:16", t("폰 화면"), [[768, 1344], [864, 1536], [928, 1664]]],
  ["2:3", t("1인 전신"), [[832, 1216], [960, 1408], [1024, 1536]]],
  ["3:4", t("1인 기본"), [[896, 1152], [1024, 1344], [1088, 1472]]],
  ["5:6", t("2인 세로"), [[960, 1152], [1056, 1280], [1152, 1376]]],
  ["1:1", t("정사각"), [[1024, 1024], [1152, 1152], [1248, 1248]]],
  ["4:3", t("2인 가로"), [[1152, 896], [1344, 1024], [1472, 1088]]],
  ["3:2", t("넓은 장면"), [[1216, 832], [1408, 960], [1536, 1024]]],
  ["16:9", t("배경화면"), [[1344, 768], [1536, 864], [1664, 928]]],
];
const RECENT = [[1280, 1728], [1120, 1440], [1280, 1280], [1536, 864]];  // used most before these nodes existed, newest first
const HIRES_PIXELS = 4_300_000;  // these two and hiresSize say the same as nodes.py
const evenRound = x => Math.round(x) - (x % 1 === 0.5 && Math.round(x) % 2 ? 1 : 0);  // as Python rounds a half
function hiresSize(width, height, times) {
  const real = Math.min(times, Math.max(1.5, Math.sqrt(HIRES_PIXELS / (width * height))));
  return { real, size: [width, height].map(side => evenRound(side * real / 8) * 8) };
}
const factor = times => t("{0}배", +times.toFixed(2));
const SECONDS = 0.88 / (1152 * 1728), SDXL_SECONDS = 0.19 / (1024 * 1024);  // for one step and one pixel on an RTX 5080
const SEEDS = 2 ** 50;
const SDXL = { shapes: SDXL_SHAPES, recent: [], seconds: SDXL_SECONDS };
const SDXL_DRAW = { steps: 28, cfg: 6, width: 896, height: 1152, text_encoder: "", vae: "", sampler: "euler_ancestral", scheduler: "normal" };
const parts = base => base === "anima" || base === "moss";  // model, text encoder and VAE are files of their own
const BASES = {  // draw, xy, quality and negative are what the panels start with; first tells which of several checkpoints is taken at first
  anima: {
    label: t("아니마"), shapes: [...ANIMA_SHAPES.slice(0, 3), OWN_SHAPE, ...ANIMA_SHAPES.slice(3)], recent: RECENT, seconds: SECONDS,
    draw: { steps: 30, cfg: 4.5, width: 1280, height: 1728, model: "anima-base-v1.0.safetensors", text_encoder: "qwen_3_06b_base.safetensors",
      vae: "qwen_image_vae.safetensors", sampler: "er_sde", scheduler: "sgm_uniform" },
    xy: { cfg: "3.5, 4.5, 5.5", steps: "20, 30, 40" },
    quality: "masterpiece, best quality, score_7", negative: "worst quality, low quality, score_1, score_2, score_3, blurry, jpeg artifacts, text, speech bubble",
  },
  moss: {
    label: "MOSS", own: true, shapes: ANIMA_SHAPES, recent: [], seconds: SECONDS,  // "own": its button shows only where MOSS is in use
    draw: { steps: 30, cfg: 4, width: 1120, height: 1440, model: "MossYume_v02_int8_convrot.safetensors", text_encoder: "qwen3.5_9b_w4a8_gptq.safetensors",
      vae: "flux2-vae.safetensors", sampler: "er_sde", scheduler: "simple" },
    xy: { cfg: "3, 4, 5", steps: "20, 30, 40" },
    quality: "anime illustration, masterpiece, best quality", negative: "worst quality, low quality, bad anatomy, bad hands, watermark, jpeg artifacts, text, speech bubble, realistic, photorealistic, photo",
  },
  illustrious: {
    ...SDXL, label: "IL", first: /(?<![a-z])wai/i, draw: { ...SDXL_DRAW, steps: 30 }, xy: { cfg: "5, 6, 7", steps: "20, 30, 40" },
    quality: "masterpiece, best quality", negative: "worst quality, bad quality, low quality, lowres, bad anatomy, bad hands, text, speech bubble, signature, watermark",
  },
  pony: {
    ...SDXL, label: t("포니"), first: /pony_?diffusion/i, draw: { ...SDXL_DRAW, cfg: 7 }, xy: { cfg: "6, 7, 8", steps: "20, 28, 36" },
    quality: "score_9, score_8_up, score_7_up, source_anime", negative: "score_4, score_5, score_6, worst quality, low quality, bad anatomy, text, speech bubble, signature, watermark",
  },
  sdxl: {
    ...SDXL, label: "SDXL", first: /sd_?xl_?base/i, draw: { ...SDXL_DRAW, steps: 30, sampler: "dpmpp_2m", scheduler: "karras" }, xy: { cfg: "5, 6, 7", steps: "20, 30, 40" },
    quality: "anime illustration, best quality", negative: "worst quality, low quality, lowres, bad anatomy, bad hands, text, signature, watermark",
  },
};
const COLORS = {
  [PROMPT]: ["#2c4341", "#1a2425"], [LORA]: ["#2a3d4a", "#1a2425"], [DRAW]: ["#324647", "#1a2425"], [XY]: ["#43402f", "#1a2425"],
};
const OLD_COLORS = { [PROMPT]: "#344540", [LORA]: "#35424d", [DRAW]: "#3b4548", [XY]: "#4a4333" };  // a colour the person picked is left alone
const DEFAULTS = {
  [PROMPT]: () => ({ positive: [section("전체")], negative: [section("전체")], removed: [] }),
  [LORA]: () => ({ loras: [] }),
  [DRAW]: () => ({ base: "anima", seed: 0, fixed: false, many: 9, xy: false, grow: "", hires: 0, redraw: 0.4, times: 1.5, ...BASES.anima.draw }),
  [XY]: () => ({ on: false, x: "cfg", y: "steps", ...BASES.anima.xy, loras: [], prompts: [], mix: ["", ""], shares: "0.7, 0.5, 0.3", rows: 1 }),
};

let files = null;  // what /frameforge/files says
const section = (name, text = "") => ({ name, text, on: true });
const short = name => name.replace(/\.(safetensors|pt|ckpt)$/i, "");
const fileName = name => short(name).split(/[\\/]/).at(-1);
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
const nodesOf = type => (app.graph?.nodes ?? app.graph?._nodes ?? []).filter(n => n.type === type);
const awake = node => (node.mode ?? 0) === 0;

// A handler set as a property that returns false cancels the key, so these are written with braces.
const enter = e => e.key === "Enter" && !e.isComposing;  // the Enter that only finishes a Korean syllable is not one
function el(tag, props = {}, ...children) {
  const { style, data, ...rest } = props, made = Object.assign(document.createElement(tag), rest);
  if (style) Object.assign(made.style, style);
  if (data) Object.assign(made.dataset, data);
  made.append(...children.filter(c => c !== null && c !== undefined && c !== false));
  return made;
}
const button = (text, title, onclick, className = "") => el("button", { type: "button", textContent: text, title, onclick, className });
function toggle(on, title, change) {
  const made = el("button", { type: "button", className: "ff-switch", title, onclick: () => change(!on) });
  made.setAttribute("role", "switch");
  made.setAttribute("aria-checked", on);
  return made;
}

async function loadFiles() {
  files = await (await api.fetchApi("/frameforge/files")).json();
  return files;
}

/* ---------- the base model ---------- */

const baseNow = () => nodesOf(DRAW)[0]?.ff?.state.base ?? "anima";
const madeFor = (kind, base) => kind === base || kind === "sdxl?" && !parts(base);  // "sdxl?": the file does not say which of the three
const kindName = kind => kind === "sdxl?" ? t("SDXL 계열") : BASES[kind]?.label ?? t("다른 모델");
function firstCheckpoint(base) {
  const fit = (files?.checkpoints ?? []).filter(([, kind]) => kind === base).map(([name]) => name);
  return fit.find(name => BASES[base].first.test(name)) ?? fit[0] ?? "";
}
const isQuality = { positive: s => /퀄리티|quality|品質|品质|画质|畫質|calidad/i.test(s.name), negative: s => /퀄리티|quality|기본|品質|品质|画质|畫質|calidad/i.test(s.name) };
const SIDES = ["positive", "negative"];  // a section without "fold" has not been folded or opened yet: only the quality one starts folded
const PER_BASE = {  // what each node remembers for every base, and what it starts with there
  [DRAW]: [Object.keys(BASES.anima.draw), base => ({ ...BASES[base].draw, ...(parts(base) ? {} : { model: firstCheckpoint(base) }) })],
  [LORA]: [["loras"], () => ({ loras: [] })],
  [XY]: [["cfg", "steps", "loras", "mix"], base => ({ ...BASES[base].xy, loras: [], mix: ["", ""] })],
};
function switchBase(to) {  // every panel puts away what it had for the old base and takes out what it had for the new one
  const from = baseNow();
  if (from === to) return;
  const changed = [];
  for (const [type, [keys, start]] of Object.entries(PER_BASE)) for (const { ff } of nodesOf(type)) {
    const kept = ff.state.kept ??= {};
    kept[from] = copy(Object.fromEntries(keys.map(key => [key, ff.state[key]])));
    Object.assign(ff.state, kept[to] ?? start(to));
    delete kept[to];
    if (type === DRAW) ff.state.base = to;
    changed.push(ff);
  }
  for (const { ff } of nodesOf(PROMPT)) {  // only the quality tags: each base was taught its own
    const kept = ff.state.kept ??= {}, now = {};
    for (const [side, start] of [["positive", BASES[to].quality], ["negative", BASES[to].negative]]) {
      const box = ff.state[side].find(isQuality[side]);
      if (!box) continue;
      now[side] = box.text;
      box.text = kept[to]?.[side] ?? start;
    }
    kept[from] = { ...kept[from], ...now };
    for (const side of Object.keys(now)) delete kept[to]?.[side];  // what found no box here waits for the next time
    if (kept[to] && !Object.keys(kept[to]).length) delete kept[to];
    changed.push(ff);
  }
  for (const ff of changed) ff.save();
}

/* ---------- what every node shares ---------- */

function setUp(node, draw) {
  const store = node.widgets.find(w => w.name === "data");
  store.hidden = true;
  store.options = { ...store.options, hidden: true };
  store.computeSize = () => [0, -4];
  store.computeLayoutSize = undefined;
  const root = el("div", { className: `ff ff-${node.type.slice(10).toLowerCase()}` }), holder = el("div", { className: "ff-holder" }, root, sizer(node));
  root.dataset.captureWheel = "true";
  // Scrolling inside a list or text box must not zoom the canvas.
  root.addEventListener("wheel", e => {
    if (e.ctrlKey || e.metaKey) return;
    for (let at = e.target; at && at !== root.parentElement; at = at.parentElement)
      if (at.scrollHeight > at.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(at).overflowY)) return e.stopPropagation();
  }, { passive: true });
  for (const type of ["pointerdown", "mousedown", "dblclick"]) root.addEventListener(type, e => e.button === 0 && e.stopPropagation());
  const ff = node.ff = {
    node,
    root, state: DEFAULTS[node.type](),
    save(redraw = true) {
      store.value = JSON.stringify(ff.state);
      app.graph?.setDirtyCanvas?.(true, true);
      if (redraw) ff.draw();
      window.dispatchEvent(new CustomEvent("frameforge-change", { detail: node }));
    },
    read() {
      try {
        ff.state = { ...DEFAULTS[node.type](), ...JSON.parse(store.value || "{}") };
      } catch {
        ff.state = DEFAULTS[node.type]();
      }
      ff.draw();
    },
    draw: () => draw(node, ff),
  };
  const widget = node.addDOMWidget("panel", "FF_PANEL", holder, { serialize: false, hideOnZoom: false, getMinHeight: () => 120 });
  widget.serialize = false;
  node.widgets_start_y = 4;  // the panel starts beside the plugs, which keep only their dots
  const bare = () => { for (const plug of [...(node.inputs ?? []), ...(node.outputs ?? [])]) plug.label = " "; };
  bare();
  node.onDrawBackground = () => {};  // ComfyUI would add a second copy of the picture here
  const configured = node.onConfigure;
  node.onConfigure = function (...args) {
    configured?.apply(this, args);
    if (node.color === OLD_COLORS[node.type] && node.bgcolor === "#2c3335") [node.color, node.bgcolor] = COLORS[node.type];
    bare();
    ff.read();
  };
  [node.color, node.bgcolor] = COLORS[node.type];
  ff.store = store;
  ff.save();
  return ff;
}

const START = { [PROMPT]: [800, 630], [LORA]: [800, 224], [DRAW]: [1000, 904], [XY]: [1500, 904] };
const SMALLEST = { [PROMPT]: [460, 400], [LORA]: [460, 180], [DRAW]: [700, 640], [XY]: [800, 560] };  // below this, things get cut off

function sizer(node) {  // a corner to drag that can be seen; ComfyUI's own is a few pixels under the panel
  const corner = el("div", { className: "ff-sizer", title: t("끌어서 크기 조절, 두 번 누르면 처음 크기") });
  const resize = (width, height) => {
    node.setSize([width, height]);  // onResize keeps it from getting too small
    app.graph?.setDirtyCanvas?.(true, true);
    app.graph?.change?.();  // so that ComfyUI sees the workflow as changed and saves it
  };
  const front = () => {  // a node made bigger must not slip under its neighbour, or its corner can't be reached again
    app.canvas.bringToFront?.(node);
    const nodes = app.graph?._nodes, at = nodes?.indexOf(node) ?? -1;
    if (at >= 0 && !window.LiteGraph?.vueNodesMode) nodes.push(...nodes.splice(at, 1));  // the panels stack in this order
  };
  let from = null;
  corner.addEventListener("pointerdown", e => {
    if (e.button !== 0) return;
    e.preventDefault();
    front(node);
    corner.setPointerCapture(e.pointerId);
    from = { x: e.clientX, y: e.clientY, size: [...node.size] };
    app.canvas.emitBeforeChange?.();
  });
  corner.addEventListener("pointermove", e => {
    if (from) resize(from.size[0] + (e.clientX - from.x) / app.canvas.ds.scale, from.size[1] + (e.clientY - from.y) / app.canvas.ds.scale);
  });
  for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) corner.addEventListener(type, () => {
    if (from) app.canvas.emitAfterChange?.();
    from = null;
  });
  corner.addEventListener("dblclick", () => resize(...START[node.type]));
  for (const type of ["pointerdown", "mousedown", "click", "dblclick"]) corner.addEventListener(type, e => e.stopPropagation());
  return corner;
}

/* ---------- prompt ---------- */

function drawPrompt(node, ff) {
  for (const side of SIDES) for (const s of ff.state[side]) s.fold ??= isQuality[side](s);
  const sides = [["positive", t("긍정")], ["negative", t("부정")]].map(([side, title]) => {
    const boxes = ff.state[side].map(s => sectionBox(ff, side, s));
    boxes[ff.state[side].findLastIndex(s => !s.fold)]?.classList.add("ff-last");  // it takes the room left over
    const list = el("div", { className: "ff-sections" }, ...boxes);
    return el("section", { className: `ff-side ff-${side}` },
      el("header", {}, el("strong", { textContent: title }), el("span", { className: "ff-grow" }),
        side === "positive" ? button(t("📐 청사진"), t("저장해 둔 청사진을 보고 태그와 LoRA를 꺼내 씁니다"), () => openBlueprints(ff)) : null,
        button(t("+ 칸 추가"), t("구분칸을 하나 더합니다"), () => {
          const made = section("새 칸");
          ff.state[side].push(made);
          ff.save();
          const name = [...ff.root.querySelectorAll(`.ff-${side} .ff-name`)].at(-1);
          name.focus();
          name.select();
        })), list);
  });
  const removed = ff.state.removed;
  ff.root.replaceChildren(...sides, ff.before ? el("footer", {}, el("span", { textContent: t("‘{0}’ 불러옴", ff.before.loaded) }),
    button(t("쓰던 것으로 되돌리기"), t("불러오기 전의 칸, LoRA, 설정으로 돌아갑니다"), () => { const { restore } = ff.before; ff.before = null; restore(); }),
    el("span", { className: "ff-grow" }), button("×", t("이 줄을 닫습니다"), () => { ff.before = null; ff.draw(); }, "ff-quiet")) : "", removed.length ? el("footer", {},
    el("span", { textContent: t("뺀 칸 {0}개", removed.length) }),
    button(t("‘{0}’ 되돌리기", shown(removed.at(-1).section.name)), t("마지막에 뺀 칸을 제자리에 다시 넣습니다"), () => {
      const last = removed.pop();
      ff.state[last.side].splice(last.at, 0, last.section);
      ff.save();
    }), el("span", { className: "ff-grow" }),
    button(t("비우기"), t("뺀 칸을 완전히 지웁니다"), () => { ff.state.removed = []; ff.save(); }, "ff-hot")) : "");
  fitSections(ff);
}

/* ---------- blueprints: what a picture they liked was drawn with ---------- */

const copy = value => JSON.parse(JSON.stringify(value));
const loadBlueprints = async () => (await api.fetchApi("/frameforge/blueprints")).json();
async function changeBlueprints(change) {
  const answer = await (await api.fetchApi("/frameforge/blueprints", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(change) })).json();
  if (answer.error) app.extensionManager?.toast?.add({ severity: "error", summary: t("청사진"), detail: answer.error, life: 6000 });
  return answer;
}
const OWN = t("내가 저장한 청사진");
function blueprintRows(all, words, row, wrap = rows => rows) {  // their own first, then the sets that came along
  const shown = all.filter(b => words.every(w => `${b.name} ${b.positive.map(s => s.text).join(" ")}`.toLowerCase().includes(w)));
  return [...new Set(shown.map(b => b.group))].flatMap(group => [el("h4", { textContent: group || OWN }), ...wrap(shown.filter(b => b.group === group).map(row))]);
}
const searched = search => search.value.toLowerCase().split(/\s+/).filter(Boolean);
const thumbOf = b => b.thumb ? el("img", { src: api.apiURL(`/frameforge/blueprint_thumb?id=${b.id}`), loading: "lazy", draggable: false, alt: "" })
  : el("span", { className: "ff-nothumb", textContent: b.positive.map(s => s.text).join(", ") });
const baseOf = b => b.base ?? "anima";
const isCharacter = s => /캐릭터|character|キャラ|角色|personaje/i.test(s.name);

function takeOut(ff, b, change, itsBase = true) {  // change gets the present prompt, LoRA and picture settings and alters them; one press brings all of it back
  const nodes = [ff, ...[LORA, DRAW, XY].map(type => nodesOf(type)[0]?.ff)].filter(Boolean), old = nodes.map(f => copy(f.state));
  const [prompt, lora, draw] = [PROMPT, LORA, DRAW].map(type => type === PROMPT ? ff : nodesOf(type)[0]?.ff);
  const folds = Object.fromEntries(SIDES.map(side => [side, new Map(prompt.state[side].map(s => [s.name, s.fold]))]));
  if (itsBase) switchBase(baseOf(b));
  change(prompt.state, lora?.state, draw?.state);
  for (const side of SIDES) for (const s of prompt.state[side]) s.fold = folds[side].get(s.name);  // sections stay folded or open as they were here
  ff.before = { loaded: b.name, restore: () => { nodes.forEach((f, i) => { f.state = old[i]; f.save(); }); } };
  for (const f of nodes) f.save();
}
const putLoras = (state, b) => { if (state && b.loras) state.loras = b.loras.map(([name, strength]) => ({ name, strength, on: true })); };
const putSettings = (state, b) => {
  if (!state) return;
  for (const key of ["steps", "cfg", "width", "height"]) if (b[key] !== undefined) state[key] = b[key];
  if (baseOf(b) === "anima") return;  // there is one Anima, but many checkpoints
  for (const key of ["vae", "sampler", "scheduler", "times"]) if (b[key] !== undefined) state[key] = b[key];
  if (files?.checkpoints.some(([name]) => name === b.model)) state.model = b.model;
  if (parts(baseOf(b))) for (const key of ["model", "text_encoder"]) if (files?.[key]?.includes(b[key])) state[key] = b[key];
};
const putSeed = (state, b) => { if (state && b.seed !== undefined) Object.assign(state, { seed: b.seed, fixed: true }); };

async function openBlueprints(ff, showing) {
  document.querySelector(".ff-shelf")?.remove();
  const search = el("input", { type: "search", placeholder: t("이름이나 태그로 찾기"), spellcheck: false }), list = el("div", { className: "ff-cards" }), detail = el("div", { className: "ff-detail" });
  const shelf = el("div", { className: "ff-shelf ff-menu", tabIndex: -1 }, el("div", { className: "ff-shelf-head" }, el("strong", { textContent: t("청사진") }), search,
    el("span", { className: "ff-grow" }), button(t("닫기"), "", () => shelf.close())), el("div", { className: "ff-shelf-body" }, list, detail));
  const outside = e => e.composedPath().includes(shelf) || e.target.closest?.(".ff-zoom") || shelf.close();
  shelf.close = () => { shelf.remove(); removeEventListener("pointerdown", outside, true); };
  shelf.onkeydown = e => { e.stopPropagation(); if (e.key === "Escape") shelf.close(); };
  addEventListener("pointerdown", outside, true);
  document.body.append(shelf);
  let all = await loadBlueprints(), open = all.find(b => b.id === showing);
  const show = () => {
    list.replaceChildren(...blueprintRows(all, searched(search), b => {
      const made = el("button", { type: "button", className: "ff-card" + (b === open ? " ff-open" : ""), title: b.name, onclick: () => { open = b; show(); describe(); } }, thumbOf(b), baseOf(b) === "anima" ? null : el("i", { className: "ff-base", textContent: BASES[baseOf(b)].label }), el("b", { textContent: b.name }));
      return made;
    }, cards => [el("div", { className: "ff-grid" }, ...cards)]));
    if (!all.some(b => !b.group)) list.prepend(el("p", { textContent: t("마음에 든 그림을 띄우고 그림 아래의 ‘청사진 저장’을 누르면 여기에 모입니다.") }));
  };
  const describe = async () => {
    const b = open;
    if (!b) return detail.replaceChildren(el("p", { textContent: t("청사진을 누르면 무엇으로 뽑았는지 나옵니다.") }));
    const picks = [], line = (text, label, take, on = true) => {
      const box = el("input", { type: "checkbox", checked: on });
      picks.push([box, take, label]);
      return el("label", { className: "ff-part" }, box, el("span", {}, el("b", { textContent: label }), text));
    };
    const partOf = (side, s) => line(s.text || t("(빈 칸)"), shown(s.name) + (s.on ? "" : t(" (꺼짐)")), prompt => {
      const at = prompt[side].findIndex(now => now.name === s.name);
      if (at < 0) prompt[side].push(copy(s)); else prompt[side][at] = copy(s);
    });
    const finish = (change, itsBase) => { takeOut(ff, b, change, itsBase); shelf.close(); };
    const whole = (prompt, lora, draw) => { Object.assign(prompt, copy({ positive: b.positive, negative: b.negative })); putLoras(lora, b); putSettings(draw, b); };
    const dress = (prompt, lora, draw) => {
      const mine = prompt.positive.filter(isCharacter), at = Math.max(0, b.positive.findIndex(isCharacter));
      whole(prompt, lora, draw);
      prompt.positive = prompt.positive.filter(s => !isCharacter(s));
      prompt.positive.splice(at, 0, ...(mine.length ? mine : [section("캐릭터")]));
    };
    const parts = el("div", { className: "ff-parts" }, el("h4", { textContent: t("긍정") }), ...b.positive.map(s => partOf("positive", s)), el("h4", { textContent: t("부정") }), ...b.negative.map(s => partOf("negative", s)),
      el("h4", { textContent: t("LoRA와 설정") }),
      b.loras ? line(b.loras.map(([name, strength]) => `${short(name)} ${strength.toFixed(2)}`).join(", ") || t("없음"), "LoRA", (_, lora) => putLoras(lora, b)) : null,
      line(t("{0}  ·  CFG {1}  ·  {2}스텝  ·  {3} × {4}{5}", [BASES[baseOf(b)].label, baseOf(b) !== "anima" && b.model && fileName(b.model)].filter(Boolean).join("  ·  "), b.cfg, b.steps, b.width, b.height, baseOf(b) !== "anima" && b.times ? t("  ·  하이레스 {0}", factor(b.times)) : ""), t("설정"), (_p, _l, draw) => putSettings(draw, b)),
      line(String(b.seed), t("시드 (고정으로)"), (_p, _l, draw) => putSeed(draw, b), false));
    const name = el("input", { type: "text", value: b.name, maxLength: 60, spellcheck: false, readOnly: !!b.group, title: b.group ? "" : t("이름 고치기"), onkeydown: e => { if (enter(e)) name.blur(); },
      onchange: async () => { if (name.value.trim()) { b.name = name.value.trim(); await changeBlueprints({ id: b.id, name: b.name }); show(); } } });
    const drop = b.group ? null : button(t("지우기"), t("청사진만 지웁니다. 그림은 그대로 있습니다"), async () => {
      if (drop.textContent === t("지우기")) { drop.textContent = t("정말 지우기"); return; }
      await changeBlueprints({ id: b.id, delete: true });
      open = null; all = await loadBlueprints(); show(); describe();
    }, "ff-hot");
    const same = el("div", { className: "ff-same" });
    detail.replaceChildren(el("div", { className: "ff-shelf-head" }, name, drop),
      el("div", { className: "ff-shelf-head" }, button(t("전부 가져오기"), t("태그, LoRA, 설정을 모두 가져옵니다. 시드는 그대로 둡니다"), () => finish(whole), "ff-main"),
        button(t("캐릭터만 빼고 가져오기"), t("지금 캐릭터 칸은 그대로 두고 나머지 칸과 LoRA, 설정을 가져옵니다"), () => finish(dress), "ff-main"),
        button(t("고른 것만"), t("아래에서 켜 둔 것만 가져옵니다"), () => finish((...now) => { for (const [box, take] of picks) if (box.checked) take(...now); },
          picks.some(([box, , label]) => box.checked && ["LoRA", t("설정")].includes(label))))),
      parts, el("h4", { textContent: t("같은 조합으로 뽑은 그림") }), same);
    const names = await (await api.fetchApi(`/frameforge/alike?id=${b.id}`)).json();
    if (open !== b) return;
    same.replaceChildren(...names.map(filename => el("img", { src: api.apiURL(`/frameforge/thumb?filename=${encodeURIComponent(filename)}`), loading: "lazy", draggable: false, title: t("크게 보기"),
      onclick: () => zoom(address({ filename, subfolder: "FrameForge" })) })));
    if (!names.length) same.append(el("p", { textContent: b.picture ? t("그림이 지워졌습니다. 태그와 설정은 그대로 남아 있습니다.") : t("아직 없습니다.") }));
  };
  search.oninput = show;
  show();
  describe();
  search.focus();
}

async function keepBlueprint(ff, press) {
  const filename = ff.open, answer = await changeBlueprints({ keep: filename, name: t("{0}월 {1}일 {2}", new Date().getMonth() + 1, new Date().getDate(), new Date().toTimeString().slice(0, 5)) });
  if (!answer.id) return;
  press.textContent = t("저장됨. 이름 붙이기");
  press.onclick = () => openBlueprints(nodesOf(PROMPT)[0]?.ff ?? ff, answer.id);
}

async function pickBlueprints(anchor, ff) {  // several at once, for a table
  const search = el("input", { type: "search", placeholder: t("이름이나 태그로 찾기"), spellcheck: false }), list = el("div", { className: "ff-menu-list" });
  openMenu(anchor, 380, search, list);
  const all = await loadBlueprints(), same = (a, b) => a.id === b.id, chosen = p => ff.state.prompts.some(q => same(p, q));
  const put = (some, on) => {
    ff.state.prompts = ff.state.prompts.filter(q => !some.some(p => same(p, q)));
    if (on) ff.state.prompts.push(...some.map(({ id, name, base, positive, negative, width, height }) => copy({ id, name, base, positive, negative, width, height })));
    ff.save();
    show();
  };
  const row = p => el("label", {}, el("input", { type: "checkbox", checked: chosen(p), onchange: e => put([p], e.target.checked) }), p.name, baseOf(p) === baseNow() ? null : el("small", { textContent: t("{0}에서 저장", BASES[baseOf(p)].label) }));
  const show = () => {
    list.replaceChildren(...blueprintRows(all, searched(search), row));
    for (const head of list.querySelectorAll("h4")) {
      const some = all.filter(p => (p.group || OWN) === head.textContent), full = some.every(chosen);
      head.append(button(full ? t("모두 빼기") : t("모두 고르기"), "", () => put(some, !full)));
    }
  };
  search.oninput = show;
  show();
  search.focus();
}

function sectionBox(ff, side, item) {
  let text = null;
  if (!item.fold) {
    text = el("textarea", {
      value: item.text, spellcheck: false, placeholder: side === "positive" ? t("태그를 적으세요") : t("빼고 싶은 태그를 적으세요"),
      oninput: () => { item.text = text.value; ff.save(false); fitSections(ff); },
    });
    text.dataset.captureWheel = "true";
    complete(text);  // our own tag suggestions, when the extension below is not installed
    // With EasyUse Anima installed it owns the tag suggestions; it takes text boxes through this hook, or from this list if it loads later.
    const ask = { input: text, options: {
      node: null, widget: { name: `${side}_prompt`, value: item.text }, onCommit: () => text.oninput() } };
    requestAnimationFrame(() => {
      if (window.easyuseAnimaHookAutocompleteInput) window.easyuseAnimaHookAutocompleteInput(ask.input, ask.options);
      else (window.__easyuseAnimaPendingAutocompleteInputs ||= []).push(ask);
    });
  }
  const name = el("input", { className: "ff-name", value: shown(item.name), spellcheck: false, title: t("칸 이름 (프롬프트에는 안 들어갑니다)"),
    oninput: () => { item.name = name.value; ff.save(false); }, onkeydown: e => { if (enter(e)) (text ?? name).focus(); } });
  const open = () => { item.fold = !item.fold; ff.save(); };
  const arrow = button(item.fold ? "▸" : "▾", item.fold ? t("접혀 있음. 누르면 폅니다 (프롬프트에는 그대로 들어갑니다)") : t("칸을 접습니다. 프롬프트에는 그대로 들어갑니다"), open, "ff-quiet ff-fold");
  arrow.setAttribute("aria-expanded", !item.fold);
  const tags = item.text.trim().replace(/\s*\n\s*/g, ", ");
  const box = el("div", { className: "ff-section" + (item.on ? "" : " ff-off") + (item.fold ? " ff-folded" : "") },
    el("header", {}, grip(), toggle(item.on, item.on ? t("켜짐. 누르면 프롬프트에서 뺍니다") : t("꺼짐. 누르면 프롬프트에 넣습니다"), on => { item.on = on; ff.save(); }),
      arrow, name, item.fold ? el("span", { className: "ff-peek", textContent: tags || t("(빈 칸)"), title: tags, onclick: open }) : null, item.on ? null : el("em", { textContent: t("꺼짐") }),
      button("✕", t("이 칸을 뺍니다. 아래에서 되돌릴 수 있습니다"), () => {
        const at = ff.state[side].indexOf(item);
        ff.state[side].splice(at, 1);
        if (item.text.trim()) ff.state.removed = [...ff.state.removed, { side, at, section: item }].slice(-20);
        ff.save();
      }, "ff-hot")), ...(text ? [text] : []));
  sortable(box, ff.state[side], item, () => ff.save());
  return box;
}

function fitSections(ff) {  // a text box is as high as its text; the room left over goes to the last one of each side
  for (const text of ff.root.querySelectorAll("textarea")) {
    text.style.height = "0";
    text.style.height = `${Math.max(text.scrollHeight + 2, 38)}px`;
  }
}

/* ---------- drag to sort ---------- */

let dragged = null;
const grip = () => el("span", { className: "ff-grip", textContent: "⠿", title: t("끌어서 순서 바꾸기") });
function sortable(box, list, item, done) {
  const handle = box.querySelector(".ff-grip");
  handle.onpointerdown = () => { box.draggable = true; };
  handle.onpointerup = () => { box.draggable = false; };
  box.ondragstart = e => { dragged = { list, item }; e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", ""); e.stopPropagation(); };
  box.ondragend = () => { dragged = null; box.draggable = false; };
  box.ondragover = e => {
    if (dragged?.list !== list) return;
    e.preventDefault();
    e.stopPropagation();
    box.classList.add("ff-drop");
  };
  box.ondragleave = () => box.classList.remove("ff-drop");
  box.ondrop = e => {
    if (dragged?.list !== list) return;
    e.preventDefault();
    e.stopPropagation();
    const to = list.indexOf(item);
    list.splice(list.indexOf(dragged.item), 1);
    list.splice(to, 0, dragged.item);
    done();
  };
}

/* ---------- LoRA ---------- */

function drawLora(node, ff) {
  const rows = ff.state.loras.map(item => {
    const kind = files?.loras.find(([name]) => name === item.name)?.[1], missing = files && item.name && !kind, wrong = kind && !madeFor(kind, baseNow());
    const strength = number(item.strength, 0.05, -5, 5, 2, value => { item.strength = value; ff.save(false); }, t("강도"));
    const step = by => {
      const names = fitting(item.name), at = names.indexOf(item.name);
      if (names.length) item.name = names[(at + by + names.length) % names.length];
      ff.save();
    };
    const row = el("div", { className: "ff-lora-row" + (item.on ? "" : " ff-off") + (missing || wrong ? " ff-missing" : "") }, grip(),
      toggle(item.on, item.on ? t("켜짐") : t("꺼짐"), on => { item.on = on; ff.save(); }),
      button("‹", t("앞의 LoRA로 바꾸기"), () => step(-1)),
      button(item.name ? short(item.name) : t("LoRA 고르기"), missing ? t("파일을 찾을 수 없습니다") : wrong ? t("{0}용 LoRA입니다. 지금 모델에서는 제대로 듣지 않습니다", kindName(kind)) : item.name || "", e => pick(e.currentTarget, item.name, name => {
        item.name = name;
        ff.save();
      }), "ff-pick"),
      button("›", t("뒤의 LoRA로 바꾸기"), () => step(1)), strength,
      button("✕", t("이 LoRA를 뺍니다"), () => { ff.state.loras.splice(ff.state.loras.indexOf(item), 1); ff.save(); }, "ff-hot"));
    sortable(row, ff.state.loras, item, () => ff.save());
    return row;
  });
  ff.root.replaceChildren(el("div", { className: "ff-list" }, ...rows,
    button(t("+ LoRA 추가"), t("LoRA를 하나 더 쌓습니다"), e => pick(e.currentTarget, "", name => {
      ff.state.loras.push({ name, strength: 1, on: true });
      ff.save();
    }), "ff-add")));
}

function openMenu(anchor, least, ...inside) {  // a list that opens under or over the button that was pressed
  document.querySelector(".ff-menu")?.close();
  const menu = el("div", { className: "ff-menu" }, ...inside), at = anchor.getBoundingClientRect(), width = clamp(at.width, least, 620);
  Object.assign(menu.style, { width: `${width}px`, left: `${clamp(at.left, 8, innerWidth - width - 8)}px` });
  if (at.top > innerHeight - at.bottom) menu.style.bottom = `${innerHeight - at.top + 4}px`; else menu.style.top = `${at.bottom + 4}px`;
  menu.style.maxHeight = `${Math.max(at.top, innerHeight - at.bottom) - 16}px`;
  const outside = e => e.composedPath().includes(menu) || menu.close();
  menu.close = () => { menu.remove(); removeEventListener("pointerdown", outside, true); };
  menu.onkeydown = e => { e.stopPropagation(); if (e.key === "Escape") menu.close(); };
  addEventListener("pointerdown", outside, true);
  document.body.append(menu);
  return menu;
}

const fitting = also => files ? files.loras.filter(([name, kind]) => madeFor(kind, baseNow()) || name === also).map(([name]) => name) : [];

async function pick(anchor, current, chosen, source = "loras") {
  const what = source === "loras" ? "LoRA" : t("체크포인트"), base = baseNow();
  const search = el("input", { type: "search", placeholder: t("{0} 찾기", what), spellcheck: false }), list = el("div", { className: "ff-menu-list" });
  const others = el("input", { type: "checkbox" });
  const menu = openMenu(anchor, 340, search, list, el("label", {}, others, t("다른 모델용 {0}도 보기", what)));
  let active = 0, listed = [];
  const choose = name => { menu.close(); chosen(name); };
  const mark = () => [...list.querySelectorAll("button")].forEach((row, i) => {
    row.classList.toggle("ff-active", i === active);
    if (i === active) row.scrollIntoView({ block: "nearest" });
  });
  const rank = ([, , group]) => ["승인본", "후보", ""].indexOf(group) + 1 || 4;
  const show = () => {
    const grouped = files[source].some(([, , group]) => group), words = search.value.toLowerCase().split(/\s+/).filter(Boolean);
    listed = files[source].filter(([name, kind]) => (madeFor(kind, base) || others.checked || name === current) && words.every(w => name.toLowerCase().includes(w)))
      .sort((a, b) => rank(a) - rank(b) || a[2].localeCompare(b[2]) || a[0].localeCompare(b[0], undefined, { numeric: true }));
    list.replaceChildren(...listed.flatMap(([name, kind, group], i) => {
      const row = button(short(name).split(/[\\/]/).at(-1), name, () => choose(name), name === current ? "ff-current" : "");
      if (kind !== base) row.append(el("small", { textContent: madeFor(kind, base) ? t("IL, 포니, SDXL 중 어느 것인지 안 적혀 있음") : t("{0}용", kindName(kind)) }));
      return grouped && listed[i - 1]?.[2] !== group ? [el("h4", { textContent: shown(group) || t("기본 폴더") }), row] : [row];
    }));
    if (!listed.length) list.append(el("p", { textContent: source === "loras" ? t("{0}용 LoRA가 없습니다.", BASES[base].label) : t("{0}용 체크포인트가 없습니다.", BASES[base].label) }));
    active = Math.max(0, listed.findIndex(([name]) => name === current));
    mark();
  };
  search.oninput = others.onchange = show;
  menu.onkeydown = e => {
    e.stopPropagation();
    if (e.key === "Escape") menu.close();
    else if (e.key === "Enter" && listed[active]) choose(listed[active][0]);
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      active = clamp(active + (e.key === "ArrowDown" ? 1 : -1), 0, listed.length - 1);
      mark();
    }
  };
  search.focus();
  if (files) show();
  await loadFiles();  // a LoRA copied in just now shows up without pressing R
  if (menu.isConnected) show();
}

function number(value, step, low, high, digits, change, label) {
  const input = el("input", { type: "text", inputMode: "decimal", value: value.toFixed(digits), title: label });
  const set = next => {
    if (!Number.isFinite(next)) next = value;
    value = clamp(+next.toFixed(digits), low, high);
    input.value = value.toFixed(digits);
    change(value);
  };
  input.onchange = () => set(parseFloat(input.value.replace(",", ".")));
  input.onfocus = () => input.select();
  input.onkeydown = e => {
    if (e.key === "Enter") input.blur();
    if (e.key === "ArrowUp" || e.key === "ArrowDown") { e.preventDefault(); set(value + (e.key === "ArrowUp" ? step : -step)); }
  };
  return el("span", { className: "ff-number" }, button("−", t("{0} 줄이기", label), () => set(value - step)), input, button("+", t("{0} 늘리기", label), () => set(value + step)));
}

/* ---------- picture ---------- */

function xyNode() {
  return nodesOf(XY).find(n => n.ff?.state.on && awake(n));
}
const AXES = { cfg: "CFG", steps: t("스텝"), lora: t("LoRA 비교"), mix: t("LoRA 배합"), prompt: t("청사진"), seed: t("랜덤 시드") };  // seed: down only
const SEED_ROWS = [1, 4, 9];
const typed = text => [...new Set(text.split(/[,\s]+/).filter(Boolean).map(Number))];
function xyCount(state) {
  const side = kind => {
    if (kind === "lora") return { count: state.loras.length, bad: state.loras.length ? "" : t("비교할 LoRA를 골라 주세요") };
    if (kind === "seed") return { count: state.rows, bad: "" };
    if (kind === "prompt") return { count: state.prompts.length, bad: state.prompts.length ? "" : t("비교할 청사진을 골라 주세요") };
    const values = typed(state[kind === "mix" ? "shares" : kind]), wrong = !values.length || values.some(v => !Number.isFinite(v) || kind === "mix" && (v < 0 || v > 1));
    const pair = kind === "mix" && (!state.mix[0] || !state.mix[1] || state.mix[0] === state.mix[1]);
    return { count: values.length, bad: pair ? t("섞을 LoRA 두 개를 골라 주세요") : wrong ? t("숫자를 확인해 주세요") : "" };
  };
  const x = side(state.x), y = side(state.y), count = x.count * y.count;
  return { count, bad: x.bad || y.bad || (count > 64 ? t("{0}장은 너무 많습니다 (64장까지)", count) : "") };
}
const used = (state, kind) => state.x === kind || state.y === kind;
const COUNTS = [1, 4, 9];
const manyOf = s => parts(s.base) ? 1 : s.many;  // Anima and MOSS take too long to draw several to choose from
const spell = seconds => seconds < 90 ? t("약 {0}초", Math.round(seconds)) : t("약 {0}분", Math.round(seconds / 60));

function drawPicture(node, ff) {
  const s = ff.state, xy = xyNode(), save = () => ff.save();
  const field = (label, byXY, control) => el("label", { className: "ff-field" + (byXY ? " ff-by-xy" : ""), title: byXY ? t("지금은 XY 실험장의 값을 씁니다") : "" }, el("span", { textContent: label }), control);
  const seed = el("input", { type: "text", inputMode: "numeric", className: "ff-seed", value: String(s.seed), title: t("시드. 숫자를 고치면 그 시드로 고정됩니다"),
    onfocus: () => seed.select(), onkeydown: e => { if (enter(e)) seed.blur(); },
    // Taken as it is typed or pasted, and without a redraw: a redraw when the box is left would swallow the press on a button that left it.
    oninput: () => {
      const digits = seed.value.replace(/[\s,]/g, ""), typed = Math.floor(Number(digits));
      if (!digits || !Number.isFinite(typed) || typed < 0) return;
      s.seed = Math.min(typed, Number.MAX_SAFE_INTEGER);
      s.fixed = true;
      ff.save(false);
      locked();
    },
    onchange: () => { seed.value = String(s.seed); } });
  const lock = button("", "", () => {
    s.fixed = !s.fixed;
    if (s.fixed && Number.isFinite(ff.shown?.seed)) s.seed = ff.shown.seed;
    save();
  }, "ff-lock");
  const locked = () => {
    lock.textContent = s.fixed ? t("🔒 고정됨") : t("🎲 매번 새로");
    lock.title = s.fixed ? t("누르면 다시 매번 새 난수를 씁니다") : t("누르면 지금 보이는 그림의 시드로 고정합니다");
    lock.classList.toggle("ff-on", s.fixed);
  };
  locked();
  const { shapes } = BASES[s.base], [shape, tier] = bucket(s.width, s.height);
  const count = xy && xyCount(xy.ff.state);
  const many = manyOf(s);
  const go = ff.busy ? button(ff.live ? t("■ 멈추기 {0}/{1}", ff.live.items.length, ff.live.count) : t("■ 멈추기"), t("그리던 것을 멈춥니다"), () => api.interrupt(), "ff-go ff-stop")
    : button(xy ? t("XY {0}장 그리기", count.count) : t("▶ 그리기"), t("Ctrl+Enter로도 됩니다"), () => app.queuePrompt(0), "ff-go");
  const picture = ff.picture ??= el("div", { className: "ff-picture" });
  const kind = files?.checkpoints.find(([name]) => name === s.model)?.[1], wrong = files && !parts(s.base) && (!kind || !madeFor(kind, s.base));
  ff.root.replaceChildren(
    el("div", { className: "ff-bar ff-bases" },
      el("span", { className: "ff-group" }, ...Object.entries(BASES).filter(([base, { own }]) => !own || base === s.base || s.kept?.[base]).map(([base, { label }]) =>
        button(label, t("{0} 모델로 바꿉니다. LoRA, 크기, 스텝, CFG, 퀄리티 태그도 함께 바뀌고, 돌아오면 쓰던 대로 나옵니다", label), () => switchBase(base), base === s.base ? "ff-on" : ""))),
      parts(s.base) ? null : button(s.model ? `${fileName(s.model)} ▾` : t("체크포인트 고르기 ▾"),
        !s.model ? t("{0} 체크포인트를 고르세요", BASES[s.base].label) : !wrong ? s.model : kind ? t("{0}용 체크포인트입니다", kindName(kind)) : t("파일을 찾을 수 없습니다"),
        e => pick(e.currentTarget, s.model, name => { s.model = name; save(); }, "checkpoints"), "ff-pick" + (wrong ? " ff-bad" : ""))),
    el("div", { className: "ff-bar" },
      field(t("스텝"), xy && used(xy.ff.state, "steps"), number(s.steps, 1, 1, 200, 0, v => { s.steps = v; ff.save(false); }, t("스텝"))),
      field("CFG", xy && used(xy.ff.state, "cfg"), number(s.cfg, 0.5, 0, 30, 1, v => { s.cfg = v; ff.save(false); }, "CFG")),
      field(t("시드"), false, el("span", { className: "ff-seedbox" }, seed, lock)),
      el("span", { className: "ff-grow" }),
      parts(s.base) || xy ? null : el("span", { className: "ff-group ff-many" }, ...COUNTS.map(n =>
        button(t("{0}장", n), n > 1 ? t("시드가 다른 그림 {0}장을 한 번에 그립니다. {1} 걸립니다", n, spell(n * s.steps * s.width * s.height * SDXL_SECONDS)) : t("한 장만 그립니다"), () => { s.many = n; save(); }, n === many ? "ff-on" : ""))),
      go),
    el("div", { className: "ff-bar ff-size" },
      el("span", { className: "ff-group ff-shapes" }, ...shapes.map(([name, use, sizes], i) => {
        const [w, h] = sizes[Math.min(tier < 0 ? (parts(s.base) ? 1 : 0) : tier, sizes.length - 1)];
        const made = button("", `${use} ${name}, ${w} × ${h}`, () => { [s.width, s.height] = [w, h]; save(); }, shape === i ? "ff-on" : "");
        made.append(frame(w, h), el("span", {}, el("b", { textContent: name }), use));
        return made;
      })),
      button(`${s.width} × ${s.height} ▾`, t("크기 고르기"), e => pickSize(e.currentTarget, ff), "ff-pixels" + (shape < 0 ? " ff-on" : "")),
      el("span", { className: "ff-grow" }),
      button("⚙", t("숨긴 설정: 모델, 샘플러"), () => { ff.more = !ff.more; ff.draw(); }, "ff-quiet" + (ff.more ? " ff-on" : ""))),
    ff.more ? hidden(ff) : "",
    xy ? el("div", { className: "ff-xy-mark" }, el("strong", { textContent: t("XY 켜짐, {0}장", count.count) }), t("그리기를 누르면 오른쪽 실험장에 표가 나옵니다"), el("span", { className: "ff-grow" }),
      button(t("실험장 보기"), t("XY 실험장으로 갑니다"), () => look([xy])), button(t("끄기"), t("XY를 끕니다"), () => { xy.ff.state.on = false; xy.ff.save(); })) : "",
    picture, strip(ff, "FF"));
}

const bucket = (width, height) => {
  for (const [i, [, , sizes]] of BASES[baseNow()].shapes.entries()) for (const [j, [w, h]] of sizes.entries()) if (w === width && h === height) return [i, sizes.length > 1 ? j : -1];  // a shape of one size says nothing about the tier
  return [-1, -1];
};
const frame = (w, h) => el("i", { className: "ff-frame", style: { width: `${18 * Math.sqrt(w / h)}px`, height: `${18 * Math.sqrt(h / w)}px` } });

function pickSize(anchor, ff) {
  const s = ff.state, { shapes, recent, seconds } = BASES[s.base], [now] = bucket(s.width, s.height), done = (w, h) => { menu.close(); [s.width, s.height] = [w, h]; ff.save(); };
  const row = (name, w, h) => {
    const made = button("", "", () => done(w, h), w === s.width && h === s.height ? "ff-current" : "");
    made.append(frame(w, h), el("b", { textContent: name }), `${w} × ${h}`, el("small", { textContent: spell(s.steps * w * h * seconds) }));
    return made;
  };
  const label = (w, h) => {
    const [i] = bucket(w, h), far = ([, , [[a, b]]]) => Math.abs(Math.log(w / h / (a / b)));
    if (i >= 0) return shapes[i][0];
    const near = [...shapes].sort((a, b) => far(a) - far(b))[0];
    return far(near) < 0.06 ? t("약 {0}", near[0]) : `${(w / h).toFixed(2)} : 1`;
  };
  const used = [...new Set([...(ff.results ?? []).map(({ about }) => about && !about.grown && parts(about.base ?? "anima") === parts(s.base) && `${about.width} ${about.height}`), ...recent.map(size => size.join(" "))])]
    .filter(Boolean).slice(0, 8).map(size => size.split(" ").map(Number));
  const side = (value, title) => el("input", { type: "text", inputMode: "numeric", value, title, onfocus: e => e.target.select(), onkeydown: e => { if (enter(e)) apply(); } });
  const width = side(s.width, t("가로")), height = side(s.height, t("세로")), typed = (input, old) => clamp(Math.round((parseInt(input.value) || old) / 16) * 16, 256, 2560);
  const apply = () => done(typed(width, s.width), typed(height, s.height));
  const menu = openMenu(anchor, 330, el("div", { className: "ff-menu-list ff-sizes" },
    ...(now < 0 ? [] : [el("h4", { textContent: `${shapes[now][0]} ${shapes[now][1]}` }), ...shapes[now][2].map(([w, h], j) => row(TIERS[j], w, h))]),
    ...(used.length ? [el("h4", { textContent: t("최근에 쓴 크기") }), ...used.map(([w, h]) => row(label(w, h), w, h))] : []),
    el("h4", { textContent: t("직접 적기 (16의 배수로 맞춥니다)") }),
    el("div", { className: "ff-typed" }, width, "×", height, button("⇄", t("가로와 세로 바꾸기"), () => done(s.height, s.width)), button(t("적용"), t("이 크기로 그립니다"), apply))));
}

function hidden(ff) {
  const names = { ...(parts(ff.state.base) ? { model: t("모델"), text_encoder: t("텍스트 인코더") } : {}), vae: "VAE", sampler: t("샘플러"), scheduler: t("스케줄러") };
  return el("div", { className: "ff-hidden" }, ...Object.entries(names).map(([key, label]) => {
    const now = ff.state[key], choices = [...(key === "vae" && !parts(ff.state.base) ? [""] : []), ...(files?.[key] ?? [])];
    const select = el("select", { onchange: () => { ff.state[key] = select.value; ff.save(); } },
      ...(choices.includes(now) ? choices : [now, ...choices]).map(name => el("option", { value: name, textContent: short(name) || t("체크포인트에 든 것"), selected: name === now })));
    return el("label", {}, label, select);
  }));
}

const DRAWING = t("그리는 중");

/* ---------- another style over a finished picture, tucked into a corner of it ---------- */

const COVER_KEY = "frameforge.cover";  // the last values, kept by the browser and not in anyone's workflow
const COVER_START = { lora: "", strength: 1, denoise: 0.7, hold: 0.7, many: 1 };
const COVER_STYLE = /(?!)/;
const COVER_FILE = { name: "controlnet-union-sdxl-promax.safetensors", size: t("약 2.5GB"), link: "https://huggingface.co/xinsir/controlnet-union-sdxl-1.0",
  source: "diffusion_pytorch_model_promax.safetensors" };
const coverValues = () => {
  let kept = {};
  try { kept = JSON.parse(localStorage.getItem(COVER_KEY)) ?? {}; } catch { /* starts afresh */ }
  const values = { ...COVER_START, ...kept };
  if (!files?.loras.some(([name]) => name === values.lora)) values.lora = files?.loras.find(([name]) => COVER_STYLE.test(name))?.[0] ?? "";
  return values;
};
const coverKeep = values => localStorage.setItem(COVER_KEY, JSON.stringify(values));
function coverCorner(ff) {
  ff.picture.querySelector(".ff-cover")?.remove();
  const how = ff.shown;
  if (!how?.base || how.base === "moss") return;
  const anima = how.base === "anima", can = how.can_cover;
  const why = anima ? t("아니마 그림에는 안 됩니다 (IL, 포니, SDXL만)") : can ? "" : t("이 그림에는 안 됩니다 (4K나 표 그림)");
  const box = el("div", { className: "ff-cover" });
  const open = button(t("덮기"), why || t("다른 그림체 LoRA로 다시 칠하기"), () => { if (!why) { ff.covering = !ff.covering; coverCorner(ff); } }, "ff-cover-open" + (why ? " ff-cover-no" : ""));
  open.setAttribute("aria-disabled", !!why);
  box.append(open);
  if (why) box.append(el("small", { textContent: why }));
  else if (ff.covering) box.append(coverPanel(ff));
  ff.picture.append(box);
}
function coverPanel(ff) {
  const values = coverValues(), set = (key, value) => { values[key] = value; coverKeep(values); };
  const line = (label, title, control) => el("label", { title }, el("span", { textContent: label }), control);
  const style = button(values.lora ? fileName(values.lora) : t("LoRA 고르기"), values.lora, e => {
    const anchor = e.currentTarget;
    pick(anchor, values.lora, name => { set("lora", name); coverCorner(ff); });
  }, "ff-pick");
  const hold = el("input", { type: "range", min: 0.2, max: 1, step: 0.05, value: values.hold });
  const held = el("b", { textContent: values.hold.toFixed(2) });
  hold.oninput = () => { set("hold", +hold.value); held.textContent = values.hold.toFixed(2); };
  const missing = el("p", { className: "ff-cover-missing" }, t("ControlNet 파일이 필요합니다."), el("br"),
    `${COVER_FILE.name} (${COVER_FILE.size})`, el("br"), el("a", { href: COVER_FILE.link, target: "_blank", rel: "noopener", textContent: COVER_FILE.link }), el("br"),
    t("{0} 를 받아 위 이름으로 ComfyUI의 models/controlnet 폴더에 넣은 뒤 다시 눌러 주세요.", COVER_FILE.source));
  missing.hidden = true;
  const go = button(t("덮어 그리기"), t("원래 그림은 그대로 두고 새 그림을 만듭니다. 이미 덮은 그림에서 눌러도 덮기 전 그림에서 다시 시작합니다"), async () => {
    if (ff.busy) return;
    await loadFiles().catch(() => {});  // the file may have been put there just now
    if (!files?.cover_net) { missing.hidden = false; return; }
    if (!values.lora) return;
    ff.covering = false;
    ff.grow = ff.open;
    ff.cover = { ...values, seed: Math.floor(Math.random() * SEEDS) };
    app.queuePrompt(0);
  }, "ff-grow4k");
  return el("div", { className: "ff-cover-panel" },
    line(t("그림체"), t("덮을 LoRA"), style),
    line(t("LoRA 강도"), "", number(values.strength, 0.05, 0.05, 2, 2, v => set("strength", v), t("LoRA 강도"))),
    line(t("덮는 세기"), t("높을수록 새 그림체가 많이 들어가고 원래 그림에서 멀어집니다"), number(values.denoise, 0.05, 0.1, 1, 2, v => set("denoise", v), t("덮는 세기"))),
    line(t("선 잡기"), t("높을수록 의상과 구도를 단단히 붙잡고, 그만큼 그림체는 덜 바뀝니다"), el("span", { className: "ff-cover-hold" }, hold, held)),
    line(t("장수"), t("시드가 다른 그림을 몇 장 만들지"), number(values.many, 1, 1, 9, 0, v => set("many", v), t("장수"))),
    go, missing);
}
function hiresRow(ff) {  // the button, how much larger, what size that makes, and how strongly it is drawn over
  const s = ff.state, { width, height } = ff.shown, out = el("span", { className: "ff-out" });
  const go = button("", "", () => {
    if (ff.busy) return;
    [ff.grow, ff.hires] = [ff.open, s.redraw];
    app.queuePrompt(0);
  }, "ff-grow4k");
  const tell = () => {
    const { real, size } = hiresSize(width, height, s.times);
    go.textContent = t("하이레스 {0}", factor(real));
    go.title = t("이 그림을 {0}로 키워 한 번 더 그립니다. 뽑을 때의 프롬프트, LoRA, 시드를 그대로 씁니다. {1} 걸립니다", size.join(" × "), spell(20 * size[0] * size[1] * SDXL_SECONDS + 3));
    out.textContent = `→ ${size.join(" × ")}` + (real < s.times ? t(" (이 크기는 {0}까지)", factor(real)) : "");
  };
  tell();
  return el("span", { className: "ff-hires" }, go,
    el("label", { title: t("몇 배로 키울지. 1.25에서 2까지이고, 큰 그림은 결과가 430만 화소를 넘지 않게 줄입니다(1.5배는 그대로)") }, t("배율"), number(s.times, 0.25, 1.25, 2, 2, v => { s.times = v; ff.save(false); tell(); }, t("하이레스 배율"))),
    out,
    el("label", { title: t("다시 그리는 세기. 낮으면 원래 그림에 가깝고, 높으면 세부를 새로 그리다 모양이 바뀔 수 있습니다. 보통 0.35에서 0.5를 씁니다") }, t("세기"), number(s.redraw, 0.05, 0.1, 0.8, 2, v => { s.redraw = v; ff.save(false); }, t("다시 그리는 세기"))));
}
function showPicture(ff, url, caption) {
  const picture = ff.picture;
  const image = el("img", { src: url, draggable: false, title: t("누르면 크게 봅니다"), onclick: () => zoom(url) });
  const grow = ff.shown?.can_grow && caption !== DRAWING && button(t("4K로 키우기"), t("이 그림을 3840 × 2160으로 키워 한 번 더 다듬습니다. 뽑을 때의 프롬프트, LoRA, 시드를 그대로 씁니다"), () => {
    if (ff.busy) return;
    ff.grow = ff.open;
    app.queuePrompt(0);
  }, "ff-grow4k");
  const keep = ff.shown?.can_keep && caption !== DRAWING && button(t("📐 청사진 저장"), t("이 그림을 뽑을 때의 태그, LoRA, 설정, 시드를 저장해 둡니다"), e => keepBlueprint(ff, e.currentTarget), "ff-grow4k");
  const s = ff.state, larger = ff.shown?.can_hires && caption !== DRAWING && hiresRow(ff);
  const seed = Number.isFinite(ff.shown?.seed) && !ff.shown.xy && caption !== DRAWING && el("div", { className: "ff-seedline" },
    inSet(ff) && button(t("← {0}장 보기", ff.set.items.length), t("함께 뽑은 그림들로 돌아갑니다"), () => showSet(ff), "ff-back"),
    t("시드"), el("b", { textContent: ff.shown.seed }), button(t("시드 복사"), t("이 그림의 시드를 복사합니다"), e => copySeed(e.currentTarget, ff.shown.seed), "ff-copy"));
  picture.replaceChildren(image, seed || "", caption ? el("p", {}, caption, keep, larger, grow) : "");
  if (caption !== DRAWING) coverCorner(ff);
}
async function copySeed(from, seed) {
  let copied = true;
  try {
    await navigator.clipboard.writeText(String(seed));
  } catch {  // a page opened from another computer may not write to the clipboard this way
    const box = el("textarea", { value: String(seed), style: { position: "fixed", opacity: 0 } });
    document.body.append(box);
    box.select();
    copied = document.execCommand("copy");
    box.remove();
  }
  from.textContent = copied ? t("복사했습니다") : t("복사하지 못했습니다");
  setTimeout(() => { from.textContent = t("시드 복사"); }, 1500);
}

/* ---------- several pictures at once ---------- */

// ff.set is the set on the screen, ff.live the one being drawn: {id, count, width, height, items: [{filename, about}]}, items in the order drawn
const inSet = ff => ff.set?.items.some(({ filename }) => filename === ff.open || filename === ff.shown?.grown);
const shape = ({ count, width, height }) => { const across = Math.ceil(Math.sqrt(count)); return { "--across": across, "--ratio": across * width / (Math.ceil(count / across) * height) }; };
function showSet(ff, time = "") {
  const { items, count } = ff.set, drawing = ff.set === ff.live, grid = el("div", { className: "ff-set" });
  ff.open = ff.shown = null;
  for (const [name, value] of Object.entries(shape(ff.set))) grid.style.setProperty(name, value);
  grid.append(...items.map(item => {
    const made = button("", t("시드 {0}. 누르면 크게 봅니다", item.about.seed), () => showResult(ff, item));
    made.append(el("img", { src: resultURL(item.filename), draggable: false, alt: "" }));
    return made;
  }), ...Array.from({ length: drawing ? count - items.length : 0 }, (_, i) => el("span", { className: i ? "" : "ff-now" })));
  const { seed, ...same } = items[0]?.about ?? {};
  ff.picture.replaceChildren(el("div", { className: "ff-setbox" }, grid),
    el("p", {}, drawing ? t("{0}번째 그리는 중. 나온 그림은 눌러서 크게 볼 수 있습니다", items.length + 1) : [...about(same), time, t("누르면 크게 봅니다")].filter(Boolean).join("  ·  ")));
  mark(ff);
}
api.addEventListener("frameforge.set", ({ detail }) => {
  const ff = nodesOf(DRAW)[0]?.ff;
  if (!ff) return;
  ff.set = ff.live = { ...detail, items: [] };
  showSet(ff);
  ff.draw();
});
const about = a => [...(a.cover ? [t("덮기 {0} 세기 {1} 선 {2}", fileName(a.cover.lora), a.cover.denoise, a.cover.hold)] : []), ...(a.hires ? [t("하이레스 {0}{1}", a.times ? t("{0} 세기 ", factor(a.times)) : "", a.hires)] : a.grown ? ["4K"] : []), ...(a.base ? [a.base === "anima" ? BASES.anima.label : `${BASES[a.base]?.label ?? a.base} ${fileName(a.model)}`] : []), ...(a.seeds ? [t("시드 {0}", a.seeds.join(", "))] : a.seed === undefined ? [] : [t("시드 {0}", a.seed)]), ...(a.xy ? [t("{0}장", a.xy[0] * a.xy[1])] : [`CFG ${a.cfg}`, t("{0}스텝", a.steps)]), `${a.width}×${a.height}`];

/* ---------- the row of earlier pictures ---------- */

// Where the row of a workflow starts: graph.extra.frameforge_row = {FF: time, XY: time, at: when set}, per row, in ms.
// Without it everything shows. "new" is what a workflow file that ships blank says: the row starts when it is opened.
// The browser keeps a copy by workflow id, since what is not saved into the file is lost on reload.
const ROW = "frameforge_row", ROWS = "frameforge.rows";
const keptRows = () => {
  try { return JSON.parse(localStorage.getItem(ROWS)) ?? {}; } catch { return {}; }
};
const idOf = graph => /[1-9a-f]/i.test(graph.id ?? "") ? graph.id : null;
function rowOf(graph) {
  let row = graph.extra?.[ROW];
  if (row === "new") {
    const now = Date.now();
    row = { FF: now, XY: now, at: 0 };
  }
  const kept = idOf(graph) && keptRows()[graph.id];
  if (kept && !(row?.at >= kept.at)) row = { ...kept };
  if (row) (graph.extra ??= {})[ROW] = row;
  return row;
}
function keepRow(graph) {
  const row = rowOf(graph);
  if (!row || !idOf(graph)) return;
  const all = keptRows();
  delete all[graph.id];  // the latest last, so that the oldest go first
  all[graph.id] = row;
  try { localStorage.setItem(ROWS, JSON.stringify(Object.fromEntries(Object.entries(all).slice(-200)))); } catch { /* storage full or blocked: the row is still in the workflow */ }
}
function startRow(ff, since) {
  const graph = ff.node.graph;
  (graph.extra ??= {})[ROW] = { FF: 0, XY: 0, ...rowOf(graph), [ff.kind]: since, at: Date.now() };
  keepRow(graph);
  app.extensionManager?.workflow?.activeWorkflow?.changeTracker?.checkState?.();  // so that ComfyUI offers to save it
  results(ff);
}

function strip(ff, kind) {
  ff.kind = kind;
  if (!ff.strip) {
    ff.strip = el("div", { className: "ff-strip" });
    ff.strip.addEventListener("wheel", e => { if (!e.ctrlKey) { e.preventDefault(); e.stopPropagation(); ff.strip.scrollLeft += e.deltaY || e.deltaX; } });
    ff.row = el("div", { className: "ff-row" }, ff.strip, ff.rowButtons = el("div", { className: "ff-rowbuttons" }));
    results(ff);
  }
  return ff.row;
}
const SHOWN = 15;  // entries in the row, those drawn together counting as one; older files stay in the folder
function entries(found) {  // newest first, each a list of the pictures of one press
  const sets = new Map(), rows = [];
  for (const item of found) {
    const id = item.about?.set?.id, row = id && sets.get(id);
    if (row) row.push(item);
    else {
      rows.push([item]);
      if (id) sets.set(id, rows.at(-1));
    }
  }
  return rows.slice(0, SHOWN);
}
const thumb = item => el("img", { src: api.apiURL(`/frameforge/thumb?filename=${encodeURIComponent(item.filename)}&v=${item.time}`), loading: "lazy", draggable: false, alt: "" });
const setOf = items => ({ ...items[0].about.set, width: items[0].about.width, height: items[0].about.height, items: [...items].reverse() });  // in the order drawn
function openSet(ff, items) {
  ff.set = ff.live?.id === items[0].about.set.id ? ff.live : setOf(items);
  showSet(ff);
}
function entry(ff, items) {
  const [item] = items, set = item.about?.set;
  const made = el("button", { type: "button", title: set ? t("{0}장 묶음. 누르면 함께 봅니다", set.count) : item.about ? about(item.about).join("  ·  ") : item.filename,
    onclick: () => set ? openSet(ff, items) : showResult(ff, item) });
  if (set) {
    const tile = el("div", { className: "ff-tile" }, ...[...items].reverse().map(thumb));
    for (const [name, value] of Object.entries(shape({ ...set, width: item.about.width, height: item.about.height }))) tile.style.setProperty(name, value);
    made.append(tile);
    made.dataset.set = set.id;
  } else made.append(thumb(item));
  made.files = items.map(i => i.filename);
  return made;
}
async function results(ff) {
  const answer = await api.fetchApi(`/frameforge/results?kind=${ff.kind}`).catch(() => null);
  if (!answer?.ok) return;
  const found = await answer.json();
  if (!ff.node.graph) return;  // the workflow was closed meanwhile
  const since = rowOf(ff.node.graph)?.[ff.kind] ?? 0;
  ff.results = found.filter(({ time }) => time >= since);
  ff.rowButtons.replaceChildren(...[
    ff.results.length && button(t("목록 비우기"), t("이 줄에서만 치웁니다. 파일은 폴더에 그대로 있습니다"), () => startRow(ff, Math.max(Date.now(), found[0].time + 1))),
    found.length > ff.results.length && button(t("이전 그림 보기"), t("치워 둔 그림을 다시 보여 줍니다. 파일은 폴더에 그대로 있습니다"), () => startRow(ff, 0)),
  ].filter(Boolean));
  ff.strip.replaceChildren(...entries(ff.results).map(items => entry(ff, items)));
  if (!ff.results.length) ff.strip.append(el("span", { textContent: t("그린 그림이 여기에 차례로 쌓입니다") }));
  mark(ff);
}
const resultURL = filename => address({ filename, subfolder: "FrameForge" });
const caption = a => about(a.xy ? a : { ...a, seed: undefined });  // the seed has a line of its own under the picture
function showResult(ff, item) {
  ff.shown = item.about;
  ff.open = item.filename;
  const set = item.about?.set;
  if (set && set.id !== ff.set?.id) ff.set = setOf(ff.results.filter(({ about }) => about?.set?.id === set.id));
  showPicture(ff, resultURL(item.filename), item.about ? caption(item.about).join("  ·  ") : item.filename);
  mark(ff);
}
const mark = ff => {  // the entry that is on the screen, one picture of it or all
  for (const made of ff.strip?.children ?? []) made.classList?.toggle("ff-open", ff.open ? !!made.files?.includes(ff.open) : !!made.dataset.set && made.dataset.set === ff.set?.id && !!ff.picture?.querySelector(".ff-set"));
};

function empty(ff, text) {
  if (!ff.picture.querySelector("img")) ff.picture.replaceChildren(el("span", { textContent: text }));
}
const address = image => api.apiURL(`/view?${new URLSearchParams({ filename: image.filename, subfolder: image.subfolder ?? "", type: image.type ?? "output" })}`);

function zoom(url) {
  const image = el("img", { src: url }), box = el("div", { className: "ff-zoom", tabIndex: 0, title: t("그림을 누르면 원래 크기, 바깥을 누르거나 Esc로 닫습니다") }, image);
  image.onclick = e => {
    e.stopPropagation();
    const spot = image.getBoundingClientRect(), x = (e.clientX - spot.left) / spot.width, y = (e.clientY - spot.top) / spot.height;
    if (box.classList.toggle("ff-full")) box.scrollTo(image.offsetWidth * x - innerWidth / 2, image.offsetHeight * y - innerHeight / 2);
  };
  box.onclick = () => box.remove();
  box.onkeydown = e => { e.stopPropagation(); if (e.key === "Escape") box.remove(); };
  box.onwheel = e => e.stopPropagation();
  document.body.append(box);
  box.focus();
}

/* ---------- XY ---------- */

function drawXY(node, ff) {
  const s = ff.state, count = xyCount(s), size = nodesOf(DRAW)[0]?.ff?.state ?? DEFAULTS[DRAW]();
  const pixels = used(s, "prompt") && s.prompts.length ? s.prompts.reduce((sum, p) => sum + (parts(baseOf(p)) === parts(size.base) && p.width ? p.width * p.height : size.width * size.height), 0) / s.prompts.length : size.width * size.height;
  const counted = el("span");
  const tally = () => {  // how many pictures and how long, kept up to date while the values are typed
    const now = xyCount(s), each = used(s, "steps") ? typed(s.steps).reduce((sum, n) => sum + n, 0) / typed(s.steps).length : size.steps;
    counted.className = "ff-count" + (now.bad ? " ff-bad" : "");
    counted.textContent = now.bad || t("{0}장, {1}", now.count, spell(each * now.count * BASES[size.base].seconds * pixels));
  };
  tally();
  const input = key => {
    const made = el("input", { type: "text", value: s[key], spellcheck: false, placeholder: t("쉼표로 나눠 적으세요"), onkeydown: e => { if (enter(e)) made.blur(); },
      oninput: () => { s[key] = made.value; ff.save(false); tally(); } });  // no redraw: it would swallow the press on what comes next
    return made;
  };
  const lora = (name, choose, empty) => button(name ? short(name).split(/[\\/]/).at(-1) : empty, name || empty, e => pick(e.currentTarget, name, choose), "ff-pick");
  const editors = {
    cfg: () => [input("cfg")],
    steps: () => [input("steps")],
    lora: () => [...s.loras.map((name, i) => el("span", { className: "ff-chip" }, lora(name, to => { s.loras[i] = to; s.loras = [...new Set(s.loras)]; ff.save(); }),
      button("✕", t("비교에서 뺍니다"), () => { s.loras.splice(i, 1); ff.save(); }, "ff-hot"))),
      button("+ LoRA", t("비교할 LoRA를 더합니다"), e => pick(e.currentTarget, "", name => { s.loras = [...new Set([...s.loras, name])]; ff.save(); }), "ff-add")],
    prompt: () => [button(s.prompts.length ? `${s.prompts[0].name}${s.prompts.length > 1 ? t(" 외 {0}개", s.prompts.length - 1) : ""} ▾` : t("청사진 고르기 ▾"), s.prompts.map(p => p.name).join("\n"), e => pickBlueprints(e.currentTarget, ff), "ff-pick")],
    mix: () => [...[0, 1].map(i => lora(s.mix[i], name => { s.mix[i] = name; ff.save(); }, i ? t("둘째 LoRA") : t("첫째 LoRA"))),
      Object.assign(input("shares"), { title: t("첫째 LoRA의 몫입니다. 0.7이면 0.7 + 0.3으로 섞습니다") })],
    seed: () => [el("span", { className: "ff-group ff-many" }, ...SEED_ROWS.map(n =>
      button(t("{0}줄", n), t("시드 {0}개로 {1}줄을 그립니다. 한 줄 안에서는 시드가 같습니다", n, n), () => { s.rows = n; ff.save(); }, n === s.rows ? "ff-on" : ""))),
      el("span", { className: "ff-count", textContent: t("작업 화면의 시드부터 1씩 올립니다") })],
  };
  const axis = (side, label) => {
    const other = side === "x" ? "y" : "x", select = el("select", { onchange: () => {
      const old = s[side];
      s[side] = select.value;
      if (s[other] === s[side]) s[other] = old === "seed" ? (s[side] === "cfg" ? "steps" : "cfg") : old;  // the two sides change places, but seeds only go down
      if (used(s, "lora") && used(s, "mix")) s[other] = "cfg";
      ff.save();
    } }, ...Object.entries(AXES).filter(([kind]) => side === "y" || kind !== "seed").map(([kind, name]) => el("option", { value: kind, textContent: name, selected: s[side] === kind })));
    return el("div", { className: "ff-axis" }, el("span", { textContent: label }), select, ...editors[s[side]]());
  };
  const first = nodesOf(LORA)[0]?.ff?.state.loras.find(row => row.on && row.name && row.strength);
  ff.picture ??= el("div", { className: "ff-picture" });
  ff.root.replaceChildren(el("div", { className: "ff-bar" },
    el("span", { className: "ff-xy-switch" + (s.on ? " ff-on" : "") }, toggle(s.on, s.on ? t("끄면 다시 한 장씩 그립니다") : t("켜면 표를 그립니다"), on => { s.on = on; ff.save(); }), s.on ? t("XY 켜짐") : t("XY 꺼짐")),
    counted,
    used(s, "lora") || used(s, "mix") ? el("span", { className: "ff-count", textContent: first
      ? t("스택에서 켜진 첫 LoRA({0}) 자리에 강도 {1}로 넣습니다", short(first.name), first.strength.toFixed(2)) : t("강도 1.00으로 넣습니다") }) : null,
    el("span", { className: "ff-grow" }),
    ff.busy ? button(t("■ 멈추기 ({0}/{1})", done.size, count.count), t("그리던 것을 멈춥니다"), () => api.interrupt(), "ff-go ff-stop")
      : button(t("▶ 표 그리기"), t("지금 프롬프트와 LoRA로 표를 그립니다"), () => { if (!s.on) { s.on = true; ff.save(); } app.queuePrompt(0); }, "ff-go"),
    button(t("← 작업 화면"), t("프롬프트와 그림이 있는 곳으로 돌아갑니다"), () => look(desk()))),
    el("div", { className: "ff-axes" }, axis("x", t("가로")), axis("y", t("세로"))), ff.picture, strip(ff, "XY"));
  empty(ff, s.on ? t("그리기를 누르면 여기에 표가 나옵니다") : t("스위치를 켜면 두 가지를 바꿔 가며 표로 그립니다"));
}

/* ---------- moving around ---------- */

const desk = () => [PROMPT, LORA, DRAW].flatMap(nodesOf);
function look(nodes) {  // fills the window with these nodes
  if (!nodes.length) return;
  const canvas = app.canvas, title = 34, gap = 14;
  const left = Math.min(...nodes.map(n => n.pos[0])), top = Math.min(...nodes.map(n => n.pos[1])) - title;
  const right = Math.max(...nodes.map(n => n.pos[0] + n.size[0])), bottom = Math.max(...nodes.map(n => n.pos[1] + n.size[1]));
  const view = canvas.canvas.getBoundingClientRect(), bar = document.querySelector(".side-tool-bar-container, .side-bar-panel")?.getBoundingClientRect();
  const from = bar && bar.width < 200 && bar.left < 5 && view.left < bar.right ? bar.right - view.left : 0;
  const head = Math.max(0, ...[...document.querySelectorAll(".actionbar-container, .workflow-tabs-container, .subgraph-breadcrumb")]
    .map(e => e.getBoundingClientRect()).filter(r => r.height && r.top < 120).map(r => r.bottom - view.top));
  const width = view.width - from - 2 * gap, height = view.height - head - 2 * gap - 44;  // the last: ComfyUI's zoom bar, which would cover the corner that resizes
  const scale = Math.min(width / (right - left), height / (bottom - top), 2);
  canvas.ds.scale = scale;
  canvas.ds.offset[0] = (from + gap + (width - (right - left) * scale) / 2) / scale - left;
  canvas.ds.offset[1] = (head + gap + (height - (bottom - top) * scale) / 2) / scale - top;
  canvas.setDirty(true, true);
}

let usual = null;
function background(calm) {  // a softer ground than black while this workflow is open; no setting is changed
  const canvas = app.canvas;
  if (calm && !usual) {
    usual = [canvas.clear_background_color, canvas.background_image];
    [canvas.clear_background_color, canvas.background_image] = ["#131c1d", null];
  } else if (!calm && usual) {
    [canvas.clear_background_color, canvas.background_image] = usual;
    usual = null;
  }
  canvas.setDirty(true, true);
}

/* ---------- while drawing ---------- */

const ours = id => app.graph?.getNodeById?.(Number(String(id).split(/[.:]/)[0]));
function busy(on) {
  for (const node of [...nodesOf(DRAW), ...nodesOf(XY)]) {
    if (node.ff.busy === on) continue;
    node.ff.busy = on;
    const live = node.ff.live;
    if (live) {  // done, or stopped on the way
      node.ff.live = null;
      if (!live.items.length) { node.ff.set = null; node.ff.picture.replaceChildren(); empty(node.ff, t("그리기를 누르면 여기에 그림이 나옵니다")); }
      else if (node.ff.set === live && !node.ff.open) showSet(node.ff, took());
    }
    node.ff.root.classList.toggle("ff-busy", on);
    if (!on) node.ff.root.style.removeProperty("--done");
    node.ff.draw();
  }
}
api.addEventListener("execution_start", () => { if (nodesOf(DRAW).length) { began = performance.now(); done.clear(); busy(true); } });
let began = 0, previews = null;
const took = () => t("{0}초", Math.round((performance.now() - began) / 1000));
const done = new Set();  // the samplers of this run that have finished
for (const type of ["execution_success", "execution_error", "execution_interrupted"]) api.addEventListener(type, () => busy(false));
api.addEventListener("executing", e => { if (e.detail === null) busy(false); });
api.addEventListener("progress", ({ detail }) => {
  const node = ours(detail.display_node ?? detail.node);
  if (!node?.ff?.picture) return;
  const { live } = node.ff, part = detail.value / detail.max;
  if (live && detail.max < 2) return;  // decoding, not drawing
  node.ff.root.style.setProperty("--done", `${100 * (live ? Math.min(1, (live.items.length + part) / live.count) : part)}%`);
  if (node.type === XY && detail.max > 1 && detail.value >= detail.max && !done.has(detail.node)) { done.add(detail.node); node.ff.draw(); }
});
api.addEventListener("b_preview_with_metadata", ({ detail }) => {
  const node = ours(detail.displayNodeId ?? detail.nodeId);
  if (node?.type !== DRAW || !node.ff.busy) return;
  const old = previews;
  previews = URL.createObjectURL(detail.blob);
  if (node.ff.live) node.ff.picture.querySelector(".ff-now")?.replaceChildren(el("img", { src: previews, draggable: false, alt: "" }));
  else showPicture(node.ff, previews, DRAWING);
  if (old) setTimeout(() => URL.revokeObjectURL(old), 500);
});

function finished(node, output) {
  const image = output?.images?.[0], how = output?.frameforge?.[0];
  if (!image || !how) return;
  const ff = node.ff, parts = caption(how);
  if (node.graph?.extra?.[ROW]) {  // drawn in: from now on the browser remembers where the row starts
    node.graph.extra[ROW] = { ...rowOf(node.graph), at: Date.now() };
    keepRow(node.graph);
  }
  if (ff.live && how.set?.id === ff.live.id) {
    ff.live.items.push({ filename: image.filename, about: how });
    if (ff.set === ff.live && !ff.open) showSet(ff);
    ff.draw();
    if (ff.strip) results(ff);
    return;
  }
  if (began) parts.push(took());
  ff.shown = how;
  ff.open = image.filename;
  showPicture(ff, address(image), parts.join("  ·  "));
  if (ff.strip) { ff.strip.scrollLeft = 0; results(ff); }
}

/* ---------- joining ComfyUI ---------- */

const DRAWERS = { [PROMPT]: drawPrompt, [LORA]: drawLora, [DRAW]: drawPicture, [XY]: drawXY };
app.registerExtension({
  name: "FrameForge.Nodes",
  async setup() {
    document.head.append(el("link", { rel: "stylesheet", href: new URL("./frameforge.css", import.meta.url).href }));
    addEventListener("frameforge-change", ({ detail }) => {  // the picture node shows the XY switch, and XY the time for the size and the LoRA it replaces
      const other = { [XY]: DRAW, [DRAW]: XY, [LORA]: XY }[detail.type];
      for (const node of other ? nodesOf(other) : []) node.ff?.draw();
    });
    await loadFiles().catch(() => {});
    for (const type of [LORA, DRAW]) for (const node of nodesOf(type)) node.ff?.draw();
  },
  beforeRegisterNodeDef(nodeType, nodeData) {
    const type = nodeData.name;
    if (!DRAWERS[type]) return;
    const created = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      created?.apply(this, arguments);
      // The first picture node put into a workflow by hand: its row starts empty. Workflows being opened keep theirs.
      if ((type === DRAW || type === XY) && !app.configuringGraph && app.graph && !nodesOf(DRAW).length && !nodesOf(XY).length) {
        const now = Date.now();
        (app.graph.extra ??= {})[ROW] ??= { FF: now, XY: now, at: now };
      }
      setUp(this, DRAWERS[type]);
      this.setSize(START[type]);
      const resized = this.onResize;
      this.onResize = function (size) {
        size[0] = Math.max(size[0], SMALLEST[type][0]);
        size[1] = Math.max(size[1], SMALLEST[type][1]);
        resized?.apply(this, arguments);
      };
      this.hideOutputImages = true;  // the panel shows the picture itself
      if (type === DRAW) {
        empty(this.ff, t("그리기를 누르면 여기에 그림이 나옵니다"));
        this.ff.store.beforeQueued = () => {
          const s = this.ff.state;
          s.grow = this.ff.grow ?? "";
          s.hires = s.grow && this.ff.hires || 0;
          if (s.grow && this.ff.cover) s.cover = this.ff.cover;
          else delete s.cover;
          this.ff.grow = this.ff.hires = this.ff.cover = null;
          if (!s.fixed && !s.grow) s.seed = Math.floor(Math.random() * SEEDS);
          s.xy = !s.grow && !!xyNode();
          this.ff.save();
        };
      }
      if (type === PROMPT) new ResizeObserver(() => fitSections(this.ff)).observe(this.ff.root);
    };
    const executed = nodeType.prototype.onExecuted;
    nodeType.prototype.onExecuted = function (output) {
      executed?.apply(this, arguments);
      if (this.ff?.picture) finished(this, output);
    };
  },
  afterConfigureGraph() {
    background(nodesOf(DRAW).length > 0);
    if (nodesOf(DRAW).length) {
      for (const node of [...desk(), ...nodesOf(XY)]) node.ff?.draw();
      requestAnimationFrame(() => requestAnimationFrame(() => look(desk())));
    }
  },
});
