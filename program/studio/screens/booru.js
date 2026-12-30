// Danbooru: the field with keywords on the first page, how many pictures and in which order, and how the tagger fills up the site's tags.
import {act, ask, button, get, make, number, say, t} from "/screens/lib.js";

const KINDS = {artist: t("그린 작가"), copyright: t("작품"), character: t("캐릭터"), general: t("일반 태그")};
const ORDERS = {rank: t("인기순"), score: t("점수순"), new: t("최신순")};
const PERIODS = {"1d": t("오늘"), "3d": t("3일"), "7d": t("1주일"), all: t("전체 기간")};
const SAID = {rank: t("인기순: 요 며칠 사이 인기 있는 그림을 먼저 받고, 모자라면 최근 1년, 그다음 역대 점수가 높은 그림으로 채웁니다."), score: t("점수순: 올라온 때와 상관없이 역대 점수가 높은 그림부터 받습니다."), new: t("최신순: 방금 올라온 그림부터 받습니다.")};
const RECENT = {rank: t("인기순: 이 기간에 올라온 그림 중 지금 인기 있는 것을 먼저 받고, 모자라면 점수가 높은 그림으로 채웁니다."), score: t("점수순: 이 기간에 올라온 그림 중 점수가 높은 것부터 받습니다."), new: SAID.new};
let made = 0;

/* Radio buttons that look like the other choices of the program. */
function choice(options, value, label, changed) {
  const name = `booru${++made}`, box = make("div", {className: "choice", role: "radiogroup"}, ...Object.entries(options).map(([key, text]) =>
    make("label", {}, make("input", {type: "radio", name, value: key, checked: key === value, onchange: () => changed()}), text)));
  box.setAttribute("aria-label", label);
  return {box, read: () => box.querySelector(":checked").value};
}

/* Order, time, rating and number. `now` is the last search. */
export function wishes(now = {order: "rank", days: 0, nsfw: false}, changed = () => {}) {
  const note = make("p", {className: "sub", style: "margin:8px 0 0"});
  const days = () => parseInt(period.read()) || 0;
  const say = () => { note.textContent = (days() ? RECENT : SAID)[order.read()] + (days() ? " " + t`지금부터 ${days() * 24}시간 안에 올라온 그림만 받습니다. 키워드는 비워도 됩니다.` : "") + (rating.read() === "all" ? " " + t("NSFW를 넣어도 어린 캐릭터의 그림은 언제나 뺍니다.") : ""); }, heard = () => { say(); changed(); };
  const order = choice(ORDERS, now.order, t("받는 순서"), heard), period = choice(PERIODS, now.days ? now.days + "d" : "all", t("올라온 기간"), heard), rating = choice({safe: t("전체이용가"), all: t("NSFW 포함")}, now.nsfw ? "all" : "safe", t("그림의 등급"), heard);
  const amount = make("input", {type: "number", min: 1, max: 5000, value: now.count || 200, style: "width:92px"});
  amount.setAttribute("aria-label", t("모을 장수"));
  const read = () => ({order: order.read(), days: days(), nsfw: rating.read() === "all", amount: +amount.value || 200});
  say();
  return {parts: [order.box, period.box, rating.box, make("label", {className: "sub"}, amount, t(" 장"))], note, read};
}

/* A wish that waits behind the fetch, in a few words. */
export const told = w => [w.tags?.join(", ").replaceAll("_", " "), ORDERS[w.order], w.days && PERIODS[w.days + "d"], w.nsfw ? t("NSFW 포함") : t("전체이용가"), t`${number(w.count)}장`, w.without.length && t`뺄 태그 ${number(w.without.length)}개`].filter(Boolean).join(", ");

/* A field that suggests tags of the site; the chosen ones stand beside it and go away with a click. Text with commas or
   lines, pasted or typed, becomes one tag each. settle() does that with whatever is still in the field, and what the site
   does not know stays there with a line that says so. */
export function tagfield(hint, label, tags = [], changed = () => {}) {
  tags = [...tags];
  const chips = make("div", {className: "chips"}), field = make("input", {placeholder: hint, autocomplete: "off", spellcheck: false, style: "width:100%"}), list = make("div", {className: "drop", hidden: true, role: "listbox"}), note = make("div", {className: "sub bad", role: "status", hidden: true, style: "margin-top:6px"});
  field.setAttribute("aria-label", label); field.setAttribute("role", "combobox"); field.setAttribute("aria-expanded", "false");
  let found = [], at = 0, timer = 0, asked = 0, settling = null;
  const tell = text => { note.textContent = text; note.hidden = !text; };
  const close = () => { list.hidden = true; field.setAttribute("aria-expanded", "false"); };
  function take(entry) {
    if (!tags.includes(entry.tag)) tags.push(entry.tag);
    field.value = ""; found = []; asked++; tell(""); close(); draw(); field.focus();
  }
  const settle = () => settling ??= sort().finally(() => { settling = null; field.readOnly = false; });
  async function sort() {
    clearTimeout(timer); asked++; found = []; close(); tell("");
    if (!field.value.trim()) { field.value = ""; return; }
    field.readOnly = true;
    let answer;
    try { answer = await get("named", {text: field.value}); } catch (error) { tell(error.message); throw error; }
    for (const tag of answer.tags) if (!tags.includes(tag)) tags.push(tag);
    field.value = answer.unknown.join(", "); draw();
    if (!answer.unknown.length) return;
    tell(t`단부루에 없는 태그입니다: ${answer.unknown.join(", ")}. 철자를 고치거나 지워 주세요.`);
    throw new Error(note.textContent);
  }
  const quietly = () => settle().catch(() => {});   // the line under the field has said it
  function draw() {
    changed(tags);
    chips.replaceChildren(...tags.map(tag => make("button", {type: "button", className: "chip", title: t("눌러서 빼기"), textContent: tag.replaceAll("_", " ") + "  ✕", onclick: () => { tags.splice(tags.indexOf(tag), 1); draw(); }})));
    chips.hidden = !tags.length;
  }
  function mark() { [...list.children].forEach((e, n) => e.setAttribute("aria-selected", n === at)); list.children[at]?.scrollIntoView({block: "nearest"}); }
  async function look() {
    const typed = field.value.trim(), mine = ++asked;
    if (!typed) return close();
    let answer, problem = "";
    try { answer = await get("suggest", {text: typed}); } catch (error) { answer = []; problem = error.message; }
    if (mine !== asked) return;
    found = answer; at = Math.max(0, found.findIndex(entry => entry.tag === typed.toLowerCase().replace(/\s+/g, "_")));
    list.replaceChildren(...found.length ? found.map(entry => make("button", {type: "button", role: "option", onmousedown: event => event.preventDefault(), onclick: () => take(entry)},
      make("span", {className: "grow", textContent: entry.tag.replaceAll("_", " ")}), make("span", {className: "sub", textContent: `${KINDS[entry.kind]}, ${number(entry.count)}`}))) : [make("div", {className: "sub", style: "padding:7px 12px", textContent: problem || t("찾지 못했습니다. 영어 이름으로 쳐 보세요.")})]);
    list.hidden = false; field.setAttribute("aria-expanded", "true"); mark();
  }
  field.onpaste = event => {   // the field itself would run the lines together
    const text = event.clipboardData.getData("text");
    if (!/[,\n;、，]/.test(text.trim())) return;
    event.preventDefault();
    field.setRangeText(text.replace(/\s*[\r\n]+\s*/g, ", "), field.selectionStart, field.selectionEnd, "end"); quietly();
  };
  field.oninput = event => { clearTimeout(timer); found = []; tell(""); if (!event.isComposing && /[,;、，]\s*$/.test(field.value)) return void quietly(); timer = setTimeout(look, 300); };
  field.onblur = close; field.onfocus = () => { if (found.length) { list.hidden = false; mark(); } };
  field.onkeydown = event => {
    const step = {ArrowDown: 1, ArrowUp: -1}[event.key];
    if (step && found.length) { event.preventDefault(); at = (at + step + found.length) % found.length; mark(); }
    else if (event.key === "Escape") close();
    else if (event.key === "Backspace" && !field.value && tags.length) { tags.pop(); draw(); }
    else if (event.key === "Enter" && !event.isComposing) { event.preventDefault(); if (/[,;、，]/.test(field.value)) quietly(); else if (found.length) take(found[at]); else if (field.value.trim()) { clearTimeout(timer); look(); } }
  };
  draw();
  const add = more => { const fresh = more.filter(tag => !tags.includes(tag)); tags.push(...fresh); draw(); return fresh; };
  const drop = less => { for (let n = tags.length; n--;) if (less.includes(tags[n])) tags.splice(n, 1); draw(); };
  return {tags, chips, settle, field, add, drop, box: make("div", {className: "grow", style: "min-width:260px"}, make("div", {style: "position:relative"}, field, list), note)};
}

/* Tags that are often left out together, unfolded by one button each. `costumes` also looks up the character's own. */
const GROUPS = [
  {label: t("다른 옷 빼기"), tags: ["alternate_costume", "official_alternate_costume"], costumes: true},
  {label: t("노출 빼기"), tags: ["nude", "nipples", "pussy"]},
  {label: t("헤테로 빼기"), tags: ["1boy", "hetero", "sex", "vaginal", "penis"]},
];

/* The buttons of the groups for the field `without`; `wanted()` is the field with the keywords. A second press takes away
   what the first one added, not what was there before. */
function groups(without, wanted, told) {
  const added = new Map();
  const press = async (group, key) => {
    if (added.has(group)) { const mine = added.get(group); added.delete(group); without.drop(mine); show(); told(""); return; }
    key.disabled = true;
    let tags = group.tags, problem = "";
    try {
      if (group.costumes) {
        await wanted().settle().catch(() => {});
        const own = wanted().tags.length ? await get("costumes", {tags: wanted().tags.join(" ")}).catch(() => null) : [];
        if (own?.length) tags = [...tags, ...own];
        else problem = own ? t("캐릭터의 다른 옷 태그를 찾지 못해 기본 두 개만 넣었습니다.") : t("의상 태그를 찾아보지 못해 기본 두 개만 넣었습니다.");
      }
      tags = tags.filter(tag => !wanted().tags.includes(tag));
      added.set(group, tags.filter(tag => !without.tags.includes(tag)));
      without.add(tags); show(); told(problem);
    } finally { key.disabled = false; }
  };
  const keys = GROUPS.map(group => { const key = button(group.label, () => press(group, key), {type: "button", title: group.tags.join(", ").replaceAll("_", " ")}); key.setAttribute("aria-pressed", "false"); return key; });
  const show = () => keys.forEach((key, n) => key.setAttribute("aria-pressed", added.has(GROUPS[n])));
  /* A group of which every chip was taken out by hand is no longer pressed. */
  const look = tags => { for (const [group, mine] of added) if (mine.length && !mine.some(tag => tags.includes(tag))) added.delete(group); show(); };
  return {keys, look};
}

/* Keeps the chips that follow the buttons to two lines; the rest wait behind one more button. All of them still count. */
function folding(row, chips) {
  let open = false, width = 0;
  const more = button("", () => { open = !open; fit(); }, {type: "button", className: "chip", hidden: true});
  chips.after(more);
  function fit() {
    const all = [...chips.children];
    for (const chip of all) chip.hidden = false;
    more.hidden = true; more.removeAttribute("aria-expanded");
    if (!row.offsetWidth) return;
    /* The line an element stands on, by its middle: the buttons are taller than the chips. */
    const middle = e => e.offsetTop + e.offsetHeight / 2, lines = [];
    for (const e of [...row.querySelectorAll("button")].filter(e => e !== more)) if (!lines.some(y => Math.abs(y - middle(e)) < 10)) lines.push(middle(e));
    lines.sort((a, b) => a - b);
    if (lines.length <= 2) { open = false; return; }
    const below = e => middle(e) > lines[1] + 10;
    let shown = all.filter(chip => !below(chip)).length;
    for (const chip of all.slice(shown)) chip.hidden = !open;
    more.hidden = false; more.setAttribute("aria-expanded", open);
    const say = () => { more.textContent = open ? t("접기") : t`외 ${number(all.length - shown)}개 더 보기`; };
    say();
    if (!open) while (shown && below(more)) { all[--shown].hidden = true; say(); }
  }
  new MutationObserver(fit).observe(chips, {childList: true});
  /* A frame later: changing the height inside the observer itself is reported as an error. */
  new ResizeObserver(() => { if (row.offsetWidth !== width) { width = row.offsetWidth; requestAnimationFrame(fit); } }).observe(row);
}

let box = null;
/* A tag from Frame Search goes into the keywords of the first page. Returns what stands there, and how to set it. */
export function keywords() {
  return box && box.field.isConnected ? box : null;
}

export function search(done) {
  const said = make("span", {className: "sub", role: "status"});
  const name = make("input", {placeholder: t("이름 (비우면 알아서)"), maxLength: 60, spellcheck: false}), wish = wishes(undefined, () => count());
  name.setAttribute("aria-label", t("목록에 보일 이름"));
  let counted = 0;
  const start = button(t("받기 시작"), async () => {
    start.disabled = true;
    try { await wanted.settle(); await without.settle(); const answer = await ask("/api/booru", {tags: wanted.tags, without: without.tags, name: name.value, ...wish.read()}); await done(answer.name); } finally { start.disabled = false; }
  }, {type: "button", className: "key"});
  let wanted = {tags: []}, group = null;
  const missed = make("span", {className: "sub", role: "status"});
  const without = tagfield(t("빼고 싶은 태그, 예: santa costume"), t("빼고 싶은 태그"), [], tags => group?.look(tags));
  group = groups(without, () => wanted, text => { missed.textContent = text; });
  /* How many there are, before anything is fetched. */
  async function count() {
    const mine = ++counted, tags = wanted.tags, {days, nsfw} = wish.read();
    if (!tags.length && !days) { said.textContent = ""; return; }
    said.textContent = t("몇 장 있는지 묻는 중입니다.");
    let text;
    try { const there = await get("found", {tags: tags.join(" "), days, nsfw}); text = there.most ? t`많아야 ${number(there.count)}장 있습니다.` : t`모두 ${number(there.count)}장쯤 있습니다.`; } catch (error) { text = error.message; }
    if (mine === counted) said.textContent = text;
  }
  /* The keywords change in place, so the count below always sees them. */
  wanted = tagfield(t("키워드, 예: 프리렌, himeko (기간을 고르면 비워도 됩니다)"), t("키워드"), [], () => count());
  box = wanted;
  const left = make("div", {className: "row"}, make("div", {className: "tabs"}, ...group.keys), without.chips, missed);
  folding(left, without.chips);
  /* One row each: what it is on the left, the choosing on the right. */
  const line = (label, ...parts) => [make("span", {className: "head", textContent: label}), make("div", {className: "put"}, ...parts)];
  const [order, period, rating, amount] = wish.parts;
  return make("div", {className: "whole"}, make("h3", {textContent: t("단부루에서 받기")}), make("div", {className: "wishes"},
    ...line(t("넣을 태그"), wanted.box, make("div", {className: "row under"}, wanted.chips, said)),
    ...line(t("뺄 태그"), without.box, left),
    ...line(t("정렬"), order, wish.note),
    ...line(t("기간"), period),
    ...line(t("등급"), rating),
    ...line(t("이름"), make("div", {className: "row"}, name, make("span", {className: "sub", textContent: t("장수")}), amount, start))));
}

/* Step 4: how much the tagger adds to the tags of the site. */
export async function filling(name, changed) {
  let now = await get("filling", {name}), timer = 0;
  if (!now.pictures) return null;
  const said = make("div", {className: "sub", role: "status"}), fields = {};
  const field = (key, label, step = 1) => { const [low, high] = now.limits[key], e = fields[key] = make("input", {type: "number", min: low, max: high, step, value: now.rules[key], style: "width:78px;padding:4px 8px"}); e.setAttribute("aria-label", label); e.onchange = () => { clearTimeout(timer); timer = setTimeout(act(keep), 200); }; return e; };
  const words = (text, ...inputs) => text.split(/\{(\d+)\}/).map((part, n) => n % 2 ? inputs[part] : make("span", {textContent: part}));
  const show = () => { said.textContent = t`지금은 한 장에 평균 ${now.all.toFixed(1)}개: 사이트 태그 ${now.site.toFixed(1)}개에 태거가 ${(now.all - now.site).toFixed(1)}개를 더했습니다.` + (now.few ? t` ${number(now.few)}장은 확실한 태그가 모자라 최소치보다 적습니다.` : ""); };
  async function keep() {
    await ask("/api/filling", {name, rules: Object.fromEntries(Object.entries(fields).map(([key, e]) => [key, e.value === "" ? now.rules[key] : +e.value]))});
    now = await get("filling", {name});
    for (const [key, e] of Object.entries(fields)) e.value = now.rules[key];
    show(); changed(); say(t("캡션을 새로 맞췄습니다."));
  }
  show();
  return make("div", {className: "box fillup"}, make("strong", {textContent: t("사이트 태그에 태거가 더하는 양")}),
    make("div", {className: "row"}, ...words(t("태그가 적은 그림은 {0}개까지 채웁니다. 사이트 태그가 {1}개 이상이면 그 수의 {2}%까지만 더합니다. 태거의 확신이 {3}점 아래인 태그는 쓰지 않습니다.", "{0}", "{1}", "{2}", "{3}"),
      field("least", t("최소 태그 수")), field("full", t("상한을 두기 시작하는 태그 수")), field("percent", t("더하는 상한 (%)")), field("sure", t("확신 점수"), 0.05))), said);
}
