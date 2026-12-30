/* The texts in the language of the person; words.py explains it. t("...") or t`... ${value} ...`. */
const language = await (await fetch("/api/words")).json();
function t(text, ...values) {
  const key = typeof text === "string" ? text : text.reduce((all, part, at) => `${all}{${at - 1}}${part}`);
  return (language.words[key] || key).replace(/\{(\d+)\}/g, (_, at) => values[at] ?? "");
}
const $ = id => document.getElementById(id);
function make(tag, props = {}, ...children) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...children.flat().filter(c => c != null && c !== false));
  return e;
}
const number = n => n == null ? "?" : Math.round(n).toLocaleString(language.now);
/* Player stand-ins: drawn a lot, but rarely what one wants a character LoRA of. */
const SELF = new Set(["sensei_(blue_archive)", "doodle_sensei_(blue_archive)", "admiral_(kancolle)", "producer_(idolmaster)", "producer_(project_sekai)", "trainer_(umamusume)", "doctor_(arknights)", "commander_(nikke)", "commander_(azur_lane)", "commander_(girls'_frontline)", "master_(fate)", "wise_(zenless_zone_zero)"]);
const NAMES = {d1: t("1일"), d3: t("3일"), w1: t("일주일"), m1: t("한 달"), all: t("전체")};
const SPAN = {d1: t("최근 하루"), d3: t("최근 3일"), w1: t("최근 7일"), m1: t("최근 한 달")};
const PIXIV = {d1: t("일간"), w1: t("주간"), m1: t("월간")};      // Pixiv has no other spans
let period = "w1";
try { if (NAMES[localStorage.period]) period = localStorage.period; } catch {}
let rating = "all";
try { if (localStorage.rating === "safe") rating = "safe"; } catch {}
let busy = null;          // the running read, for the screen with nothing to show yet
let data = null, tab = "danbooru", done = -1, seen = "";
const tried = new Set();    // lists already asked for by themselves, so that a failure does not repeat

async function ask(path, body) {
  let reply;
  try { reply = await fetch(path, body ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {}); }
  catch { throw new Error(t("프로그램이 꺼져 있습니다. Frame Search를 다시 켜 주세요.")); }
  const got = await reply.json();
  if (!reply.ok) throw Object.assign(new Error(got.error), {unexpected: got.unexpected, detail: got.detail});
  return got;
}
let gone = 0;
function say(text, bad = false) {
  const toast = $("toast");
  toast.textContent = text; toast.className = bad ? "bad" : "";
  if (toast.matches(":popover-open")) toast.hidePopover();
  toast.showPopover();
  clearTimeout(gone); gone = setTimeout(() => toast.hidePopover(), bad ? 9000 : 5000);
}
async function copy(text) {
  try { await navigator.clipboard.writeText(text); return true; }
  catch {
    const area = make("textarea", {value: text}), place = document.querySelector("dialog[open]") || document.body;
    place.append(area); area.select();
    const made = document.execCommand("copy");
    area.remove();
    return made;
  }
}
async function copyReport() {
  const {text} = await ask("/api/report", {seen});
  say(await copy(text) ? t("오류 정보를 복사했습니다.") : t("복사하지 못했습니다. '기술적인 내용'을 직접 골라 복사해 주세요."));
}
function trouble(what, todo, detail = "") {
  const box = $("trouble");
  seen = detail;
  box.replaceChildren(make("img", {className: "sorry", src: "/screens/searcher.png", alt: ""}), make("h1", {id: "whatwrong", textContent: what}), make("p", {textContent: todo}),
    detail ? make("details", {}, make("summary", {className: "sub", textContent: t("기술적인 내용")}), make("pre", {textContent: detail})) : "",
    make("div", {className: "row"}, make("button", {className: "key", textContent: t("오류 정보 복사"), onclick: act(copyReport)}), make("button", {textContent: t("닫기"), onclick: () => box.close()})),
    make("p", {className: "sub", textContent: t("복사한 글에서 사용자 이름과 폴더 경로는 자동으로 가립니다.")}));
  if (!box.open) box.showModal();
}
const complain = problem => {
  if (problem.unexpected || problem.name !== "Error") trouble(t("방금 누른 일을 하다가 문제가 생겼습니다."), t("한 번 더 눌러 보세요. 또 그러면 프로그램을 껐다 켜 주세요. 저장된 것은 그대로 있습니다."), problem.detail || problem.stack);
  else say(problem.message, true);
};
function act(work) { return async event => { try { await work(event); } catch (problem) { complain(problem); } }; }

const title = tag => tag.replaceAll("_", " ");
const image = (row, src, href, what) => make("a", {href, target: "_blank", rel: "noreferrer", title: what},
  make("img", {src: `/thumb?u=${encodeURIComponent(src)}`, alt: title(row.tag), loading: "lazy"}));
const fromDanbooru = row => row.thumb?.startsWith("https://cdn.donmai.us/")
  ? image(row, row.thumb, `https://danbooru.donmai.us/posts/${Number(row.post)}`, t("단부루에서 이 그림 보기"))
  : make("div", {className: "nothumb sub", textContent: t("전체이용가 그림 없음")});
/* The Pixiv list shows the ranked work itself; the Danbooru picture stands in when it does not load. */
function picture(row) {
  if (tab !== "pixiv" || !row.art_thumb?.startsWith("https://i.pximg.net/")) return fromDanbooru(row);
  const shown = image(row, row.art_thumb, `https://www.pixiv.net/artworks/${encodeURIComponent(row.art)}`, t("픽시브에서 이 작품 보기"));
  shown.firstChild.onerror = () => shown.replaceWith(fromDanbooru(row));
  return shown;
}

/* 서치쨩 stands where there is no list: while one is being looked for, and when there is none. */
const searcher = (text, ...more) => make("div", {className: "lost"},
  make("img", {src: "/screens/searcher.png", alt: ""}), make("p", {textContent: text}), ...more);

/* Rising or falling against the earlier snapshot, by the number of pictures in the week's top set. */
function change(row) {
  if (!data.before) return null;
  if (!row.before) return make("span", {className: "move up", textContent: t("새로 등장")});
  const by = row.count - row.before;
  if (!by) return null;
  return make("span", {className: `move ${by > 0 ? "up" : "down"}`, textContent: by > 0 ? t`▲ 뜨는 중 +${by}장` : t`▼ 식는 중 ${by}장`});
}

/* The tag is copied in any case, so that it can be pasted when FrameForge cannot be reached. */
async function toFF(tag, key) {
  const copied = await copy(tag);
  const spare = copied ? t`'${tag}' 태그는 복사해 두었으니 FrameForge 첫 화면의 단부루 키워드 칸에 붙여 넣으세요.` : t`태그: ${tag}`;
  key.disabled = true;
  say(t("FrameForge에 넘기는 중입니다. 꺼져 있으면 켜느라 잠시 걸립니다."));
  try {
    const got = await ask("/api/ff", {tag});
    if (got.sent) return say(t`'${tag}' 태그를 FrameForge로 보냈습니다.`);
    if (got.why === "busy") return say(t("앞에 누른 것을 넘기는 중입니다. 잠시 뒤에 다시 눌러 주세요."));
    const why = got.why === "old" ? t("켜져 있는 FrameForge가 예전 판입니다. FrameForge를 껐다 켜 주세요.") : got.why === "refused" ? t`FrameForge가 받지 않았습니다. ${got.said}` : t("FrameForge를 켜지 못했거나 답이 없습니다.");
    say(`${why}\n${spare}`, true);
  } finally { key.disabled = false; }
}

function card(row, rank, facts, badge, known) {
  const span = data.shot.period || "w1", of = tab === "pixiv" ? "all" : rating;
  const extra = make("div", {className: "over", hidden: true});
  const body = make("div");
  const shut = () => { extra.hidden = true; opener.ariaExpanded = "false"; };
  const opener = make("button", {className: "plain", textContent: t("더보기"), ariaExpanded: "false", onclick: act(async () => {
    if (!extra.hidden) return shut();
    extra.hidden = false; opener.ariaExpanded = "true";
    if (extra.dataset.read) return;
    body.textContent = t("읽는 중입니다.");
    try {
      const m = await ask(`/api/more?tag=${encodeURIComponent(row.tag)}&period=${span}&rating=${of}`);
      extra.dataset.read = "1";
      body.replaceChildren(...[...known,
        SPAN[span] ? t`${SPAN[span]} 단부루에 올라온 그림 ${number(m.up)}장` : null,
        SPAN[span] ? t`그중 출처가 x.com인 것 ${number(m.x)}장 (정확하지 않은 참고값)` : null,
        row.seen ? t`맞춘 픽시브 태그: ${row.seen.join(", ")}` : null].filter(Boolean).map(text => make("p", {textContent: text})),
        make("a", {href: `https://danbooru.donmai.us/posts?tags=${encodeURIComponent(row.tag)}`, target: "_blank", rel: "noreferrer", textContent: t("단부루에서 보기")}));
    } catch (problem) { shut(); throw problem; }
  })});
  extra.append(body, make("button", {textContent: t("닫기"), onclick: shut}));
  return make("article", {className: "char"},
    make("div", {className: "pic"}, picture(row), make("i", {className: "rank", textContent: rank}), badge, extra),
    make("div", {className: "about"},
      make("strong", {textContent: title(row.tag), title: title(row.tag)}),
      make("div", {className: "sub works", textContent: row.works ? row.works.map(title).join(", ") : ""}),
      make("div", {className: "facts"}, ...facts),
      make("div", {className: "keys"}, make("button", {className: "gather", textContent: t("단부루에서 모으기"), title: t("FrameForge(FF)의 단부루 키워드 칸에 넣습니다. 받기는 FrameForge에서 직접 누릅니다."), onclick: act(event => toFF(row.tag, event.target))}), opener)));
}

function draw() {
  const shot = data?.shot, list = $("list");
  $("tab-danbooru").ariaPressed = String(tab === "danbooru"); $("tab-pixiv").ariaPressed = String(tab === "pixiv");
  for (const key of $("periods").children) {
    const name = key.dataset.period, none = tab === "pixiv" && !PIXIV[name];
    key.ariaPressed = String(name === period); key.disabled = none;
    key.title = none ? t`픽시브에는 ${NAMES[name]} 랭킹이 없습니다.` : "";
  }
  for (const key of $("ratings").children) key.ariaPressed = String(key.dataset.rating === rating);
  $("ratings").hidden = tab !== "danbooru";
  $("how").hidden = tab !== "danbooru" || !shot;
  $("basis").textContent = data?.basis?.long || "";
  if ($("how").hidden) { $("basis").hidden = true; $("how").ariaExpanded = "false"; }
  if (!shot) {
    $("when").textContent = ""; $("note").textContent = "";
    list.className = "";
    if (busy) list.replaceChildren(searcher(t("찾는 중이에요"), make("p", {className: "sub", textContent: `${NAMES[busy.period]} · ${busy.said}`}), make("progress")));
    else if (data) list.replaceChildren(searcher(data.failed || t`'${NAMES[period]}'은 아직 읽은 기록이 없습니다. 읽는 데 몇 분 걸립니다. 저절로 시작하지 않으면 '지금 다시 읽기'를 눌러 주세요.`));
    else list.replaceChildren();
    return;
  }
  const date = at => new Date(at * 1000).toLocaleString(language.now, {month: "long", day: "numeric", hour: "numeric", minute: "2-digit"});
  $("when").textContent = t`${date(shot.at)}에 읽음`;
  const hide = $("self").checked ? r => !SELF.has(r.tag) : () => true;
  list.className = "chars";
  if (tab === "danbooru") {
    const only = rating === "safe" ? `${t("전체이용가")} · ` : "";
    $("note").textContent = only + (period === "all"
      ? t`${data.basis.short} 순위입니다. 뜨는 중·식는 중은 표시하지 않습니다.`
      : t`${SPAN[period]}의 그림 ${number(shot.posts)}장에서 캐릭터를 셌습니다. 그림을 고른 순서: ${data.basis.short}.` + " " +
        (data.before ? t`뜨는 중·식는 중은 ${date(data.before)} 기록과 비교한 것입니다.` : t("비교할 지난 기록이 아직 없어 뜨는 중·식는 중은 없습니다.")));
    list.replaceChildren(...shot.rows.filter(hide).map((row, i) => card(row, i + 1, period === "all"
      ? [make("b", {textContent: t`총 ${number(row.count)}장`})]
      : [make("b", {textContent: t`상위권 ${number(row.count)}장`}), make("span", {className: "sub", textContent: t`총 ${number(row.total)}장`})],
      period === "all" ? null : change(row), [row.pixiv ? t`픽시브 랭킹 ${row.pixiv}작품` : null])));
    return;
  }
  const p = shot.pixiv;
  if (p.error || !p.works) {
    $("note").textContent = "";
    list.className = "";
    list.replaceChildren(searcher(p.error ? t("이번에는 픽시브를 읽지 못했습니다. 단부루 순위는 그대로 볼 수 있습니다.") : t("이 기록에는 픽시브가 없습니다. '지금 다시 읽기'를 눌러 주세요."),
      p.error ? make("button", {textContent: t("자세히"), onclick: () => trouble(t("픽시브를 읽지 못했습니다."), t("비공식 주소라 막히거나 바뀔 수 있습니다. 하루쯤 뒤에 다시 읽어 보세요."), p.error)}) : null));
    return;
  }
  $("note").textContent = t`전체이용가 작품만 셉니다. 픽시브 ${PIXIV[period]} 랭킹 ${number(p.works)}작품 중 ${number(p.matched)}작품에서 캐릭터를 알아봤고, 그린 작가가 많은 순입니다(같으면 최고 순위). 이름은 태그로 자동으로 맞춘 것이라 빠지거나 틀릴 수 있습니다. 픽시브에는 3일과 전체 랭킹이 없습니다.`;
  list.className = "";
  list.replaceChildren(make("div", {className: "chars"}, ...p.rows.filter(hide).slice(0, 100).map((row, i) => card({...row, works: null}, i + 1, [
    make("b", {textContent: t`작가 ${number(row.artists ?? null)}명`}), make("span", {className: "sub", textContent: t`${number(row.works)}작품`})],
    null, [t`랭킹 최고 ${row.best}위`, t`단부루 총 ${number(row.total)}장`]))),
    make("details", {className: "box", style: "margin-top:16px"}, make("summary", {textContent: t("단부루 이름을 못 찾은 태그 (작품 이름, 일반 낱말도 섞여 있습니다)")}),
      make("div", {className: "chips"}, ...p.unmatched.map(([tag, n]) => make("span", {className: "chip", textContent: `${tag} ${n}`})))));
}

const wanted = () => `period=${period}&rating=${tab === "pixiv" ? "all" : rating}`;
async function load() {
  const asked = wanted(), got = await ask(`/api/view?${asked}`);
  if (asked === wanted()) { data = got; draw(); }
}
async function read() {     // show at once, not only at the next look
  running(await ask("/api/read", {period, rating: tab === "pixiv" ? "all" : rating}));
  if (!data?.shot) draw();
}
/* A list that was never read, or long ago, is read by itself when it is opened, once. */
async function refresh(state) {
  if (!state.busy && data?.stale && !tried.has(wanted())) {
    tried.add(wanted());
    await read();
  }
}
async function show() {
  data = null; draw();
  try { localStorage.period = period; localStorage.rating = rating; } catch {}
  await load();
  const state = await ask("/api/state");
  running(state);
  await refresh(state);
}
/* What the screen shows while a read is running: the strip over the cards, or 서치쨩 alone when there are none. */
function running(state) {
  busy = state.busy ? state : null;
  $("doing").hidden = !state.busy || !data?.shot;
  if (state.busy) $("said").textContent = `${NAMES[state.period]}${state.rating === "safe" ? ` ${t("전체이용가")}` : ""} · ${state.said}`;
  $("read").disabled = state.busy;
}
async function poll() {
  let again = 1200;
  try {
    const state = await ask("/api/state");
    running(state);
    if (done !== state.done) {
      const first = done < 0;
      done = state.done;
      await load();
      if (!first && state.failed) trouble(state.failed, t("인터넷 연결을 확인해 주세요. 계속 그러면 오류 정보를 복사해 문의해 주세요."), state.problem);
      await refresh(state);
    }
    if (!data?.shot) { if (data) data.failed = state.failed; draw(); }
    if (!state.busy) again = 4000;
  } catch (problem) { complain(problem); again = 8000; }
  setTimeout(poll, again);
}
$("read").onclick = act(async () => { await read(); });
$("report").onclick = act(copyReport);
$("self").onchange = draw;
for (const name of ["danbooru", "pixiv"]) $(`tab-${name}`).onclick = act(async () => {
  tab = name;
  if (name === "pixiv" && !PIXIV[period]) period = "w1";
  await show();
});
for (const key of $("periods").children) key.onclick = act(async () => { period = key.dataset.period; await show(); });
for (const key of $("ratings").children) key.onclick = act(async () => { rating = key.dataset.rating; await show(); });
$("how").onclick = () => { $("basis").hidden = !$("basis").hidden; $("how").ariaExpanded = String(!$("basis").hidden); };
addEventListener("error", event => trouble(t("화면에 문제가 생겼습니다"), t("프로그램을 껐다 켜 주세요. 저장된 것은 그대로 있습니다."), event.error?.stack || event.message));
/* The page's own words, then the choice of language. Texts are read once, so another language starts the page anew. */
document.documentElement.lang = language.now;
for (const element of document.querySelectorAll("[data-t]")) element.textContent = t(element.textContent);
for (const name of ["alt", "placeholder", "aria-label"]) for (const element of document.querySelectorAll(`[data-t-${name}]`)) element.setAttribute(name, t(element.getAttribute(`data-t-${name}`)));
$("language").append(...Object.entries(language.languages).map(([code, said]) => make("option", {value: code, textContent: said, selected: code === language.now, lang: code})));
$("language").onchange = act(async () => { await ask("/api/language", {code: $("language").value}); location.reload(); });
poll();
