// The language of the Frame Brush panels. As in FrameForge and Frame Search: the code holds the Korean text,
// words/<language>.json maps it to another language. The server says which language (words.py).
import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const setting = () => {
  try {
    return app.extensionManager?.setting?.get("Comfy.Locale") ?? app.ui.settings.getSettingValue("Comfy.Locale") ?? navigator.language;
  } catch {
    return navigator.language;
  }
};
let language = "ko", words = {};  // Korean, what is in the code, also where the server is still the one from before the words
try {
  language = (await (await api.fetchApi(`/frameforge/language?ui=${encodeURIComponent(setting())}`)).json()).language;
  if (language !== "ko") words = await (await fetch(new URL(`./words/${language}.json`, import.meta.url))).json();
} catch (error) {
  console.warn("Frame Brush: the words could not be loaded", error);
}
export const lang = language;
export function t(text, ...values) {
  return values.reduce((made, value, i) => made.replaceAll(`{${i}}`, () => value), words[text] || text);
}
// Names that are saved in workflows and pictures in Korean stay so there, and are translated where they are shown.
const ORIGINAL = ["전체", "새 칸", "퀄리티", "캐릭터", "의상", "포즈와 배경", "기본", "자연어 (한글 번역)", "승인본", "후보"];
export const shown = name => ORIGINAL.includes(name) ? t(name) : name;

// Node titles. The server names the nodes once when it starts, so the page names them again in its language.
const TITLES = {
  FrameForgePrompt: t("Brush 프롬프트"), FrameForgeLora: t("Brush LoRA"), FrameForgeDraw: t("Brush 그림"), FrameForgeXY: t("Brush XY 실험장"),
  FrameForgeKorean: t("Brush 한글"), FrameForgeMascot: t("Brush 브러시쨩"),
};
const PLUGS = { FrameForgePrompt: [t("긍정"), t("부정")], FrameForgeDraw: [t("XY로")] };  // seen in the node search; on the canvas they are dots
app.registerExtension({
  name: "FrameForge.Words",
  beforeRegisterNodeDef(nodeType, nodeData) {
    if (!TITLES[nodeData.name]) return;
    nodeData.display_name = nodeType.title = TITLES[nodeData.name];
    if (!PLUGS[nodeData.name]) return;
    const saved = [...nodeData.output_name], created = nodeType.prototype.onNodeCreated;  // the names saved in workflows stay
    nodeData.output_name = PLUGS[nodeData.name];
    nodeType.prototype.onNodeCreated = function () {
      this.outputs?.forEach((plug, i) => { plug.name = saved[i]; });
      created?.apply(this, arguments);
    };
  },
});
