// The frame around the screens: steps, the line of jobs and the button that leads on.
import {onTrouble, $, act, ask, button, get, make, number, readable, say, saved, t, unsaved} from "/screens/lib.js";
import * as home from "/screens/home.js";
import {keywords} from "/screens/booru.js";
import * as collect from "/screens/collect.js";
import * as trim from "/screens/trim.js";
import * as first from "/screens/first.js";
import * as tagging from "/screens/tagging.js";
import * as final from "/screens/final.js";
import * as bake from "/screens/bake.js";
import * as compare from "/screens/compare.js";

const SCREENS = [home, collect, trim, first, tagging, final, bake, compare];
const TITLES = [t("작가 목록"), t("모으기"), t("다듬기"), t("1차 고르기"), t("태깅"), t("최종 선별"), t("굽기"), t("비교하고 승인")];
export const app = {name: null, step: 0, about: null, state: {jobs: [], past: [], ended: null}, go, refresh, titles: TITLES};
let now = {}, turn = 0;

export async function go(step, name = app.name) {
  const mine = ++turn;
  await saved();
  const about = step ? await get("about", {name}) : null;
  if (mine !== turn) return;
  now.close?.();
  Object.assign(app, {step, name: step ? name : app.name, about: about || app.about});
  if (step) localStorage.artist = name;
  history.replaceState(null, "", step ? `#${encodeURIComponent(name)}/${step}` : "#");
  const screen = $("screen");
  screen.className = ""; screen.replaceChildren(); screen.scrollTop = 0;
  $("who").textContent = step ? name : "";
  drawNav();
  foot(step === 7 ? t("마음에 드는 LoRA를 승인하면 컴피 목록에 뜹니다.") : "", step === 7 ? t("작가 목록으로") : t`다음: ${TITLES[step + 1] || ""}`, () => next());
  $("foot").hidden = !step;
  now = {};
  const opened = await SCREENS[step].open(screen, app) || {};
  if (mine !== turn) { opened.close?.(); return; }
  now = opened;
  if (now.hint) $("hint").textContent = now.hint;
  now.tick?.(app.state);
}
/* Goes on to the next step; a screen may first want to finish something with `leave`. */
async function next() {
  if (now.leave && await now.leave() === false) return;
  if (app.step === 7) return go(0);
  await ask("/api/reach", {name: app.name, step: app.step + 1});
  await go(app.step + 1);
}
export function foot(hint, text, work, off = false) {
  $("hint").textContent = hint;
  if (text) { $("next").textContent = text; $("next").onclick = act(work); }
  $("next").disabled = off;
}
/* Shows the same screen anew, for example after a job has brought new pictures. */
async function refresh() { await go(app.step); }

function drawNav() {
  $("nav").replaceChildren(...TITLES.flatMap((title, step) => {
    const b = make("button", {onclick: act(() => go(step)), disabled: step > 0 && !app.name, title}, step ? make("i", {textContent: step}) : null, make("span", {textContent: title}));
    if (step === app.step) b.setAttribute("aria-current", "step");
    if (step && app.about && step < app.about.step) b.className = "done";
    return step ? [b] : [b, make("hr")];
  }));
}

/* ---------- the line of jobs */
/* The step that shows a job at work, and the one that shows what came of it. */
const PLACES = {collect: [1, 2], fetch: [1, 2], booru: [1, 2], prepare: [2, 2], score: [3, 3], tag: [4, 4], bake: [6, 7], model: [6, 6]};
const baking = lora => app.state.bake?.name === lora;  // the job of a training is over once it has begun, the training itself is not
/* A download that has ended is called "booru done" (server.py); a kind that is not known leads to the list of artists. */
const placeOf = job => (PLACES[job.kind.split(" ")[0]] || [0, 0])[+(job.state === "finished" && !(job.kind === "bake" && baking(job.lora)))];
/* The name of a job. It covers the whole row (style.css), so a click anywhere but on the other buttons leads to its screen. */
const jump = (text, step, artist, lora) => button(text, async () => { if (step === 7 && lora) app.lora = lora; await go(step, artist); toggle(false); }, {className: "jump", title: t`${step}. ${TITLES[step]} 화면으로 가기`});
const guard = (...buttons) => make("span", {className: "guard"}, ...buttons);  // a click just beside a button does nothing
const words = job => job.held || job.note && job.state === "waiting" ? job.note : job.state === "waiting" ? t("순서를 기다리는 중입니다.") : job.total ? `${number(job.done)} / ${number(job.total)}` + (job.note ? `  ${job.note}` : "") : job.note || t("준비하는 중입니다.");
function drawLine(state) {
  const {bake, jobs, free} = state, gpu = jobs.find(j => j.line === "gpu" && j.state === "working"), other = jobs.find(j => j.state === "working" && j !== gpu);
  const said = [];
  if (bake?.asking) said.push(t`${bake.name}: 첫 시험 그림을 봐 주세요`); else if (bake) said.push(t`${bake.name} 굽는 중 ${bake.steps && bake.step ? Math.floor(100 * bake.step / bake.steps) + "%" : ""}`.trim());
  if (gpu && !(bake && gpu.note)) said.push(`${gpu.artist}: ${gpu.title}` + (gpu.held ? t(" (그래픽카드 메모리 기다림)") : gpu.total ? ` ${Math.floor(100 * gpu.done / gpu.total)}%` : ""));
  if (other) said.push(`${other.artist}: ${other.title}` + (other.total ? ` ${Math.floor(100 * other.done / other.total)}%` : ""));
  const waiting = jobs.filter(j => j.state === "waiting" || bake && j === gpu).length;
  $("line").textContent = (said.join("  ·  ") || t("하고 있는 일 없음")) + (waiting ? t`  ·  대기 ${waiting}` : "");
  $("line").className = gpu?.held || bake?.asking ? "held" : said.length ? "busy" : "";
  $("line").title = free != null ? t`그래픽카드 메모리 ${(free / 1024).toFixed(1)}GB 비어 있음` : "";
  if ($("jobs").hidden) return;
  $("jobs").replaceChildren(make("div", {className: "row"}, make("h2", {className: "grow", textContent: t("하고 있는 일")}), button(t("닫기"), () => toggle(false))),
    make("p", {className: "sub", textContent: (free != null ? t`그래픽카드 메모리 ${(free / 1024).toFixed(1)}GB 비어 있음. ` : "") + t("태깅, 채점, 굽기는 한 번에 하나씩 차례로 합니다.")}),
    ...bake ? [make("div", {className: "job"}, jump(t`${bake.name} 굽기`, 6, bake.artist), make("progress", bake.steps && bake.step ? {max: bake.steps, value: bake.step} : {}),
      make("span", {className: "sub", textContent: bake.asking ? t("첫 시험 그림을 보고 계속할지 정해 주세요. 6. 굽기에 있습니다.") : bake.steps ? t`${number(bake.step)} / ${number(bake.steps)}. 창을 닫아도 계속 굽습니다.` : t("준비하는 중입니다.")}))] : [],
    ...jobs.map(j => make("div", {className: "job"}, make("div", {className: "row"}, jump(`${j.artist}: ${j.title}`, placeOf(j), j.artist, j.lora),
      guard(j.held && button(t("그냥 시작"), () => ask("/api/job", {number: j.number, what: "force"})),
      button(j.state === "waiting" ? t("빼기") : t("멈추기"), () => ask("/api/job", {number: j.number, what: "stop"}), {disabled: j.asked}))),
      j.state === "working" && !j.held && make("progress", j.total ? {max: j.total, value: j.done} : {}),
      make("span", {className: "sub", textContent: j.asked ? t("멈추는 중입니다.") : words(j) + (j.failed ? t` 읽지 못한 그림 ${number(j.failed)}장.` : "")}))),
    ...!jobs.length && !bake ? [make("p", {className: "sub", textContent: t("지금은 쉬고 있습니다.")})] : [],
    ...state.past.length ? [make("h2", {textContent: t("끝난 일"), style: "margin-top:14px"}), ...state.past.slice(0, 8).map(j => make("div", {className: "job"},
      make("div", {className: "row"}, jump(`${j.artist}: ${j.title}`, placeOf(j), j.artist, j.lora), make("span", {className: j.state === "failed" ? "bad" : "sub", textContent: {finished: t("끝남"), failed: t("오류"), stopped: t("멈춤")}[j.state]}),
        j.state === "failed" && guard(button(t("자세히"), async event => { const pre = make("pre", {textContent: (await get("log", {number: j.number})).join("\n") || t("기록이 없습니다.")}); event.target.closest(".job").append(pre); event.target.remove(); open = true; }))),
      j.error && make("span", {className: "bad", textContent: j.error})))] : []);
}
let open = false, drawn = "", down = false;
/* The list is not drawn anew while the mouse is held down on it, else the row could change under the click. */
$("jobs").onpointerdown = () => { down = true; };
for (const what of ["pointerup", "pointercancel"]) addEventListener(what, () => { down = false; });
function toggle(on = $("jobs").hidden) { $("jobs").hidden = !on; $("line").setAttribute("aria-expanded", on); open = false; drawLine(app.state); }
$("line").onclick = () => toggle();
$("comfy").onclick = act(async () => say((await ask("/api/comfy", {})).said));
document.addEventListener("keydown", event => { if (!$("zoom").open && !$("left").open && !$("trouble").open && !$("leaving").open) now.key?.(event); });

/* ---------- errors: what happened and what to do in plain words, the rest folded away */
let seen = "";
export function trouble({what, todo, detail = ""}) {
  const box = $("trouble");
  seen = detail;
  box.replaceChildren(make("h1", {id: "whatwrong", textContent: what}), make("p", {textContent: todo}),
    detail && make("details", {style: "margin-bottom:14px"}, make("summary", {className: "sub", textContent: t("기술적인 내용")}), make("pre", {textContent: detail})),
    make("div", {className: "row"}, button(t("오류 정보 복사"), copy, {className: "key"}), button(t("닫기"), () => box.close())),
    make("p", {className: "sub", style: "margin:12px 0 0", textContent: t("복사한 글에서 사용자 이름, 폴더 경로, 로그인 정보, 작가 이름은 자동으로 가립니다.")}));
  if (!box.open) box.showModal();
}
onTrouble(trouble);
function failed(job) {
  const log = `${job.error}`, own = readable(log.split("\n")[0]);
  const memory = /out of memory|bad allocation|MemoryError|Failed to allocate/i.test(log), full = /Errno 28|No space left|WinError 112/i.test(log);
  trouble({what: t`${job.artist}: ${job.title}에서 멈췄습니다`,
    todo: memory ? t("메모리가 모자랍니다. 컴피나 게임처럼 메모리를 많이 쓰는 프로그램을 끄고 다시 눌러 주세요. 하던 데서 이어집니다.")
      : full ? t("디스크에 남은 자리가 없습니다. 자리를 비우고 다시 눌러 주세요. 하던 데서 이어집니다.")
      : own ? log.split("\n")[0] : t("그때까지 한 것은 저장돼 있습니다. 같은 단추를 다시 누르면 이어서 합니다. 또 멈추면 오류 정보를 복사해 문의해 주세요."), detail: log});
}
async function copy() {
  const {text} = await ask("/api/report", {step: app.step, name: app.name || "", seen});
  const area = make("textarea", {value: text}), place = document.querySelector("dialog[open]") || document.body;
  place.append(area); area.select();
  const done = document.execCommand("copy");  // asks nothing, unlike the newer way
  area.remove();
  if (!done) await navigator.clipboard.writeText(text);
  say(t("오류 정보를 복사했습니다. 문의하는 글에 붙여 넣으세요."));
}
$("report").textContent = t("오류 정보 복사"); $("report").onclick = act(copy);
$("comfy").textContent = t("컴피 열기"); $("comfy").title = t("XY 비교와 배합은 컴피에서 합니다");
$("nav").setAttribute("aria-label", t("단계")); $("jobs").setAttribute("aria-label", t("하고 있는 일")); $("zoom").setAttribute("aria-label", t("크게 보기"));
addEventListener("error", event => trouble({what: t("화면에 문제가 생겼습니다"), todo: t("프로그램을 껐다 켜 주세요. 저장된 것은 그대로 있습니다."), detail: event.error?.stack || event.message}));
addEventListener("unhandledrejection", event => { if (event.reason?.unexpected || event.reason?.name !== "Error") trouble({what: t("화면에 문제가 생겼습니다"), todo: t("프로그램을 껐다 켜 주세요. 저장된 것은 그대로 있습니다."), detail: event.reason?.stack || String(event.reason)}); });
/* forge.py calls this when the window is closed while something is running or still being saved. */
window.leaving = async () => {
  const before = unsaved();
  await saved();
  if (unsaved() > before) return ask("/api/leave", {yes: false});  // the message stays up; closing once more closes
  const {jobs} = await get("state");
  if (!jobs.length) return ask("/api/leave", {yes: true});
  const box = $("leaving"), answer = yes => async () => { box.close(); await ask("/api/leave", {yes}); };
  box.replaceChildren(make("h1", {id: "leavingtitle", textContent: t("아직 하는 일이 있습니다")}), make("ul", {}, ...jobs.map(j => make("li", {textContent: `${j.artist}: ${j.title}`}))),
    make("p", {textContent: t("창을 닫으면 멈추고, 다음에 켤 때 끊긴 데서부터 이어 할 수 있습니다. 이미 굽고 있는 LoRA는 계속 구워집니다.")}),
    make("div", {className: "row"}, button(t("닫지 않기"), answer(false), {className: "key"}), button(t("닫기"), answer(true))));
  box.oncancel = act(answer(false));
  if (!box.open) box.showModal();
};
let told = false;

/* What a crash or a closed window cut off. Asked once; the steps still offer it afterwards. */
function offer(state) {
  const box = $("left"), {left, broken} = state;
  if (box.open && !left.length && !broken) box.close();  // settled elsewhere, or it runs again
  if (state.crashed && !told && !left.length && !broken) { told = true; trouble({what: t("지난번에 프로그램이 오류로 꺼졌습니다"), todo: t("저장된 것은 그대로 있으니 계속 쓰시면 됩니다. 자꾸 꺼지면 오류 정보를 복사해 문의해 주세요.")}); }
  if (box.open || $("trouble").open || $("leaving").open || !left.length && !broken) return;
  const answer = go => async () => { box.close(); await ask("/api/goon", {go}); if (go) toggle(true); else await refresh(); };
  box.replaceChildren(make("h1", {id: "lefttitle", textContent: t("하다가 끊긴 일이 있습니다")}), make("p", {className: "sub", textContent: t("그때까지 한 것은 저장돼 있습니다. 끊긴 데서부터 이어서 할까요?")}),
    make("ul", {}, broken && make("li", {}, make("strong", {textContent: t`${broken.name} 굽기`}), make("div", {textContent: broken.step ? t`${number(broken.steps)}번 중 ${number(broken.step)}번까지 저장돼 있습니다.` : t("아직 저장된 데가 없어 처음부터 다시 굽습니다.")}),
      broken.memory && make("div", {className: "bad", textContent: t("그래픽카드 메모리가 모자라 멈췄습니다. 같은 설정으로는 또 멈출 수 있어, 메모리를 덜 쓰는 설정으로 낮춰서 이어 갑니다. 조금 느려지지만 결과는 같습니다.")}),
      broken.log && make("details", {}, make("summary", {className: "sub", textContent: t("기술적인 내용")}), make("pre", {textContent: broken.log}))),
      ...left.map(j => make("li", {}, make("strong", {textContent: `${j.artist}: ${j.title}`})))),
    make("div", {className: "row"}, button(t("끊긴 데서부터 이어서 하기"), answer(true), {className: "key"}), button(t("지금은 안 함"), answer(false)), (broken || state.crashed) && button(t("오류 정보 복사"), copy)));
  box.oncancel = event => event.preventDefault();
  box.showModal();
}
/* Frame Search has sent a tag: show the first page and put it into the keywords. The person still presses the button. */
async function receive() {
  if (app.step !== 0 || !keywords()) await go(0);
  const field = keywords();
  if (!field) return;
  const {tag, others} = await ask("/api/taken", {box: field.tags});
  if (!tag) return;
  field.drop(others);
  field.add([tag]);
  field.field.scrollIntoView({block: "center"});
  field.field.focus();
  say(t`'${tag}' 태그를 단부루 키워드 칸에 넣었습니다. 받기 시작을 누르면 받습니다.` + (others.length ? " " + t`칸에 있던 다른 캐릭터 태그는 뺐습니다: ${others.join(", ")}` : ""));
}
async function poll() {
  try {
    const state = await get("state"), before = app.state.ended;
    if (before !== null && state.ended > before) for (const job of state.past.slice(0, state.ended - before)) if (job.state === "failed" && job.kind !== "bake") failed(job);
    app.state = state;
    const key = JSON.stringify([state, $("jobs").hidden]);
    if (key !== drawn && !open && !down) { drawn = key; drawLine(state); }
    offer(state);
    if (state.wanted) await receive();
    $("old").hidden = !state.old.length;
    if (state.old.length) $("old").textContent = t`예전 화면(${state.old.join(", ")})이 아직 켜져 있습니다. 같은 기록을 함께 고치면 엉킬 수 있으니 그 검은 창을 닫아 주세요.`;
    await now.tick?.(state, before !== null && state.ended > before);
  } catch (problem) { if (problem.unexpected || problem.name !== "Error") { if (!$("trouble").open && told !== problem.message) { told = problem.message; trouble({what: t("화면에 문제가 생겼습니다"), todo: t("프로그램을 껐다 켜 주세요. 저장된 것은 그대로 있습니다."), detail: problem.stack}); } } else say(problem.message, true); }
  setTimeout(poll, 1200);
}
/* Texts are read once when the page starts, so another language starts it anew. */
const [name, step] = decodeURIComponent(location.hash.slice(1)).split("/");
app.name = name || localStorage.artist || null;
act(async () => {
  const known = (await get("artists")).map(a => a.name);
  if (!known.includes(app.name)) app.name = null;
  await go(name && app.name ? +step || 1 : 0);
  poll();
})();
