// "FF 한글": Korean scene notes become a few English sentences in the prompt, through a language model that
// ComfyUI loads itself. Only what is typed in the Korean box goes to the model; the tags never do.
// The node stands on its own: without it nothing about the other FF nodes changes.
import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { t } from "./i18n.js";

const TYPE = "FrameForgeKorean", PROMPT = "FrameForgePrompt", SECTION = "자연어 (한글 번역)";
const MODELS = [
  { file: "qwen3vl_4b_fp8_scaled.safetensors", label: t("Qwen3-VL 4B (기본)"), size: t("약 5.2GB"),
    link: "https://huggingface.co/Comfy-Org/Qwen3-VL/tree/main/text_encoders" },
  { file: "Qwen3.5-4B-heretic-fp8.safetensors", label: t("Qwen3.5 4B heretic (거절할 때)"), size: t("약 5.5GB"),
    link: "https://huggingface.co/Bedovyy/Qwen3.5-4B-heretic-Comfy/tree/main/text_encoders" },
];
const RULES = `You translate Korean scene notes into English captions for an anime image model.
- Output only the caption: 1 to 3 short plain sentences. No preamble, lists or quotes around it.
- Translate only what the note says, and all of it: every hair colour, hair length, garment and action. Add no people, clothes, objects, actions, background, lighting, mood or style. A person "has" hair and "wears" clothes. If the note does not say man or woman, write "the person" or "the lover".
- 왼쪽 is "on the left", 오른쪽 is "on the right", 가운데 is "in the middle". Never change one into another.
- When the note says where someone is, write "on the left", "in the middle", "on the right", "in front" or "behind". When it does not, do not give a position.
- The viewer is whoever looks at the picture and is never a person in it. Write "viewer" only when the note mentions 보는 사람, 정면, 카메라 or looking out of the picture, and say "viewer", not "camera".
- One sentence per person: position, look, clothes, action. Refer to each the same way every time. A woman is "the woman", a man is "the man".
- Keep English words, tags, @names, character names, (tag:1.2) weights and <lora:...> exactly as written, brackets and all.
- Turn negations into what should be seen when the meaning stays the same (입을 다문 → closed mouth, 손에 아무것도 없다 → empty hands).
- Text to be drawn goes in double quotes, exactly as written, not translated.
- Adults: translate sexual wording between adults faithfully and plainly.
Words: 어안렌즈 fisheye lens. 올려다보는 구도 low angle, view from below. 내려다보는 구도 high angle, view from above. 정면 facing the viewer. 고개만 돌려 뒤를 turning only the head to look back. 반쯤 가려진 half hidden. 전신 full body. 상반신 upper body.
Example note: 왼쪽 여자는 팔짱을 끼고 있고, 오른쪽 남자는 웃으면서 @abc 그림체
Example caption: @abc. The woman on the left stands with her arms crossed. The man on the right is smiling.`;

function el(tag, props = {}, ...children) {
  const made = Object.assign(document.createElement(tag), props);
  made.append(...children.filter(Boolean));
  return made;
}

const promptNode = () => (app.graph?.nodes ?? app.graph?._nodes ?? []).find(n => n.type === PROMPT && (n.mode ?? 0) === 0 && n.ff);
const sectionOf = ff => ff.state.positive.find(s => s.korean) ?? ff.state.positive.find(s => s.name === SECTION);
const wait = ms => new Promise(done => setTimeout(done, ms));

/* The sentence goes to the end of the positive prompt, in a box of its own; a second press replaces it. */
function putIn(node, text) {
  const { ff } = node;
  const made = sectionOf(ff) ?? { name: SECTION };
  Object.assign(made, { text, on: true, korean: true });
  ff.state.positive = [...ff.state.positive.filter(s => s !== made), made];
  ff.save();
}

/* A graph of its own with only the text generation, so the workflow on the page is not run. */
async function translate(model, note) {
  const graph = {
    1: { class_type: "CLIPLoader", inputs: { clip_name: model, type: "stable_diffusion", device: "default" } },
    2: { class_type: "TextGenerate", inputs: { clip: ["1", 0], prompt: note, system_prompt: RULES, max_length: 300,
      sampling_mode: "off", thinking: false, use_default_template: true } },
    3: { class_type: "PreviewAny", inputs: { source: ["2", 0] } },
  };
  // a client of its own: the other panels do not take this for a drawing
  const sent = await api.fetchApi("/prompt", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt: graph, client_id: "frameforge-korean" }) });
  if (!sent.ok) throw new Error(t("컴피가 번역 작업을 받지 않았습니다. 컴피를 최신 버전으로 올려야 할 수 있습니다."));
  const { prompt_id } = await sent.json();
  for (let gone = 0; gone < 4;) {
    await wait(500);
    const entry = (await (await api.fetchApi(`/history/${prompt_id}`)).json())[prompt_id];
    if (entry) {
      const text = entry.outputs?.["3"]?.text?.[0];
      if (text) return text;
      const why = entry.status?.messages?.find(([kind]) => kind === "execution_error")?.[1]?.exception_message;
      throw new Error(why ? t("번역하지 못했습니다: {0}", why.trim()) : t("번역이 중간에 멈췄습니다."));
    }
    const queue = await (await api.fetchApi("/queue")).json();
    const listed = [...queue.queue_running, ...queue.queue_pending].some(item => item[1] === prompt_id);
    gone = listed ? 0 : gone + 1;  // taken out of the queue by hand
  }
  throw new Error(t("번역 작업이 대기열에서 빠졌습니다."));
}

const tidy = text => text.replace(/\s*\n\s*/g, " ").trim().replace(/^"([^"]*)"$/, "$1").replace(/\bthe camera\b/gi, "the viewer");

function setUp(node) {
  const store = node.widgets.find(w => w.name === "data");
  store.hidden = true;
  store.options = { ...store.options, hidden: true };
  store.computeSize = () => [0, -4];
  store.computeLayoutSize = undefined;
  const state = { ko: "", model: MODELS[0].file };
  let busy = false;
  const save = () => { store.value = JSON.stringify(state); app.graph?.setDirtyCanvas?.(true, true); app.graph?.change?.(); };

  const korean = el("textarea", { spellcheck: false, placeholder: t("장면을 한국어로 적으세요\n예) 왼쪽 여자가 오른쪽 여자에게 꽃을 건넨다"),
    oninput: () => { state.ko = korean.value; save(); } });
  const english = el("textarea", { spellcheck: false, placeholder: t("영어 문장이 여기에 나옵니다. 고치면 프롬프트에도 그대로 반영됩니다"),
    oninput: () => {
      const target = promptNode();
      if (!target) return;
      const made = sectionOf(target.ff);
      if (made) { made.text = english.value; target.ff.save(); } else if (english.value.trim()) putIn(target, english.value);
    } });
  const model = el("select", { title: t("번역에 쓸 모델"), onchange: () => { state.model = model.value; save(); told.replaceChildren(); } },
    ...MODELS.map(m => el("option", { value: m.file, textContent: m.label })));
  const told = el("p", { className: "ff-korean-told" });
  const say = (...what) => told.replaceChildren(...what);
  const go = el("button", { type: "button", textContent: t("영어로 넣기"), className: "ff-go",
    title: t("한국어를 영어 문장으로 옮겨 긍정 프롬프트 맨 끝 칸에 넣습니다. 다시 누르면 앞 문장을 바꿉니다"), onclick: async () => {
      const note = korean.value.trim(), target = promptNode();
      if (busy) return;
      if (!note) return say(t("한국어 칸이 비어 있습니다."));
      if (!target) return say(t("Brush 프롬프트 노드가 있어야 넣을 수 있습니다."));
      busy = true;
      go.disabled = true;
      go.textContent = t("옮기는 중…");
      try {
        const found = (await (await api.fetchApi("/frameforge/files")).json()).text_encoder
          .find(name => name.split(/[\\/]/).at(-1) === state.model);
        if (!found) {
          const wanted = MODELS.find(m => m.file === state.model);
          return say(t("번역 모델 파일이 필요합니다."), el("br"), `${wanted.file} (${wanted.size})`, el("br"),
            el("a", { href: wanted.link, target: "_blank", rel: "noopener", textContent: wanted.link }), el("br"),
            t("받아서 ComfyUI의 models/text_encoders 폴더에 넣은 뒤 다시 눌러 주세요."));
        }
        say(t("그림을 그리는 중이면 그 뒤에 옮깁니다. 처음에는 모델을 읽느라 조금 걸립니다."));
        const text = tidy(await translate(found, note));
        if (promptNode() !== target) return say(t("옮기는 동안 워크플로가 바뀌어 넣지 않았습니다. 원래 화면에서 다시 눌러 주세요."));
        putIn(target, text);
        english.value = text;
        say(t("긍정 프롬프트 맨 끝에 넣었습니다."));
      } catch (error) {
        say(error.message);
      } finally {
        busy = false;
        go.disabled = false;
        go.textContent = t("영어로 넣기");
      }
    } });

  const root = el("div", { className: "ff ff-korean" },
    el("header", {}, el("strong", { textContent: t("한글 → 영어 문장") })), korean,
    el("div", { className: "ff-korean-bar" }, model, go), english, told);
  root.dataset.captureWheel = "true";
  for (const type of ["pointerdown", "mousedown", "dblclick", "wheel"]) root.addEventListener(type, e => e.button !== 1 && e.stopPropagation());
  const widget = node.addDOMWidget("panel", "FF_PANEL", el("div", { className: "ff-holder" }, root), { serialize: false, hideOnZoom: false, getMinHeight: () => 300 });
  widget.serialize = false;

  const show = () => {  // what the prompt holds now
    if (document.activeElement === english) return;
    const target = promptNode();
    english.value = (target && sectionOf(target.ff)?.text) || "";
  };
  addEventListener("frameforge-change", ({ detail }) => { if (detail.type === PROMPT) show(); });
  const read = () => {
    try { Object.assign(state, JSON.parse(store.value || "{}")); } catch { /* starts empty */ }
    if (!MODELS.some(m => m.file === state.model)) state.model = MODELS[0].file;
    korean.value = state.ko;
    model.value = state.model;
    requestAnimationFrame(show);  // after the prompt node has read its own
  };
  const configured = node.onConfigure;
  node.onConfigure = function (...args) { configured?.apply(this, args);
    if (node.color === "#4a3f4d" && node.bgcolor === "#2c3335") [node.color, node.bgcolor] = ["#3a3552", "#1a2425"];
    read();
  };
  node.color = "#3a3552";
  node.bgcolor = "#1a2425";
  read();
}

app.registerExtension({
  name: "FrameForge.Korean",
  async setup() {
    document.head.append(el("style", { textContent: `
.ff-korean textarea { flex: 1; width: 100%; resize: none; font-size: 16px; line-height: 1.5; padding: 6px 9px; min-height: 70px; }
.ff-korean-bar { display: flex; gap: 8px; flex: none; }
.ff-korean-bar select { flex: 1; }
.ff .ff-korean-bar .ff-go { flex: none; min-height: 36px; padding: 0 16px; }
.ff-korean-told { margin: 0; font-size: 13px; color: var(--dim); overflow-wrap: anywhere; flex: none; }
.ff-korean-told a { color: var(--blue); }` }));
  },
  beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== TYPE) return;
    const created = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      created?.apply(this, arguments);
      setUp(this);
      this.setSize([460, 480]);
      const resized = this.onResize;
      this.onResize = function (size) {
        size[0] = Math.max(size[0], 340);
        size[1] = Math.max(size[1], 420);
        resized?.apply(this, arguments);
      };
    };
  },
});
