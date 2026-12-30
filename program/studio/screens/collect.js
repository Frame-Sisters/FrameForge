// Step 1: get more pictures of an artist who is already in the list.
import {act, ask, button, get, make, number, t} from "/screens/lib.js";
import {login} from "/screens/pixiv.js";
import {tagfield, told, wishes} from "/screens/booru.js";
import {reach} from "/screens/pixiv.js";

const STATES = {finished: t("다 받았습니다."), tried: t("시험으로 5장을 받았습니다. 괜찮으면 전부 받으세요."), stopped: t("받다가 멈췄습니다. 다시 누르면 이어서 받습니다."), new: t("아직 받지 않았습니다.")};
/* What was changed in the fields for more pictures, by artist: the screen is drawn anew whenever a job ends. */
const drafts = {};

export async function open(screen, app) {
  screen.className = "gather";
  const {about, name} = app, busy = make("div", {className: "box", hidden: true}), panel = login(), buttons = [];
  const more = (text, body, props) => { const b = button(text, async () => { await ask("/api/more", {name, ...body()}); }, props); buttons.push(b); return b; };
  const pick = button(t("그림 파일 더 고르기"), () => ask("/api/pick", {name}), {className: "key"});
  buttons.push(pick);
  let booru = null;
  const facts = make("div", {className: "sub", textContent: about.source});
  const box = make("div", {className: "box"}, make("h2", {textContent: t`지금까지 모은 그림 ${number(about.all)}장`}), facts), work = make("div", {className: "work"}), column = make("div", {className: "column"});
  /* One row each, as on the first page: what it is on the left, the choosing on the right. */
  const line = (label, ...parts) => [make("span", {className: "head", textContent: label}), make("div", {className: "put"}, ...parts)];
  if (about.kind === "youtube") {
    const older = make("input", {type: "number", min: 1, max: 500, value: 20, style: "width:84px"}), video = make("input", {placeholder: t("이 작가의 영상 주소 (롱폼도 됩니다)"), className: "grow", spellcheck: false});
    column.append(make("div", {className: "row", style: "margin-top:12px"}, more(t("새로 올라온 쇼츠 받기"), () => ({}), {className: "key"})),
      make("div", {className: "row", style: "margin-top:12px"}, t("더 예전 쇼츠 "), older, t("편 "), more(t("받기"), () => ({amount: +older.value || 20, older: true}))),
      make("div", {className: "row", style: "margin-top:12px"}, video, more(t("영상 하나만 받기"), () => { if (!video.value.trim()) throw new Error(t("영상 주소를 넣어 주세요.")); return {address: video.value}; })),
      make("p", {className: "sub", style: "margin:12px 0 0", textContent: t("같은 그림이 반복되는 장면에서 가장 좋은 한 장만 남깁니다. 이미 받은 영상은 다시 받지 않습니다.")}));
  } else if (about.booru) {
    const b = about.booru, draft = drafts[name] || b, wish = wishes(draft), keys = tagfield(t("찾을 키워드, 예: full body"), t("키워드"), draft.keys || b.seek || b.tags), without = tagfield(t("빼고 싶은 태그, 예: santa costume"), t("빼고 싶은 태그"), draft.without);
    keys.field.value = draft.keyed || "";
    without.field.value = draft.typed || "";
    facts.replaceChildren(make("div", {className: "chips", style: "margin-top:4px"}, ...b.words.length ? b.words.map(w => make("span", {className: "chip", textContent: w})) : [t`키워드 없이 ${b.day}에 받은 그림`]));
    const usual = b.have < b.amount && !b.all && b.have ? t("이어서 받기") : t("더 받기");
    const start = button(usual, async () => { await keys.settle(); await without.settle(); start.disabled = true; /* until the next look at the jobs */ await ask("/api/booru", {name, more: true, tags: keys.tags, without: without.tags, ...wish.read()}); }, {className: "key"});
    const line_ = make("div", {className: "row", hidden: true});
    let drawn = "";
    booru = {
      keep: () => { const {amount, ...rest} = wish.read(); drafts[name] = {...rest, count: amount, keys: [...keys.tags], keyed: keys.field.value, without: [...without.tags], typed: without.field.value}; },
      /* While pictures come in, the button puts the next wish in line. */
      show: jobs => {
        const job = jobs.find(j => j.kind === "booru"), next = job ? job.next : b.next || [], key = JSON.stringify([next, jobs.length]);
        start.textContent = job ? t("대기열에 추가") : usual; start.disabled = jobs.length > 0 && !job;
        if (key === drawn) return;
        drawn = key; line_.hidden = !next.length;
        line_.replaceChildren(make("span", {className: "sub", textContent: t("다음")}), ...next.map(w => make("button", {type: "button", className: "chip", title: t("눌러서 빼기") + (w.without.length ? "\n" + t`뺄 태그: ${w.without.join(", ").replaceAll("_", " ")}` : ""), textContent: told({...w, tags: w.tags || b.tags}) + "  ✕",
          onclick: act(async () => { await ask("/api/booruline", {name, drop: w.id}); b.next = next.filter(other => other !== w); if (!job) booru.show([]); })})),
          ...jobs.length ? [] : [button(t("대기열 받기"), () => ask("/api/booruline", {name}))]);
      }};
    box.append(make("div", {className: "sub", textContent: t`그린 작가 ${number(b.illustrators)}명.` + (b.young ? t` 어린 캐릭터의 그림 ${number(b.young)}장은 받지 않았습니다.` : "") + (b.all ? t(" 이 조건으로 찾은 그림은 모두 받았습니다.") : "")}));
    const [order, period, rating, amount] = wish.parts;
    column.append(make("div", {className: "wishes"},
        ...line(t("키워드"), keys.box, make("div", {className: "row"}, keys.chips)),
        ...line(t("뺄 태그"), without.box, make("div", {className: "row"}, without.chips)),
        ...line(t("정렬"), order, wish.note),
        ...line(t("기간"), period),
        ...line(t("등급"), rating),
        ...line(t("장수"), make("div", {className: "row"}, amount, start, button(t("폴더 열기"), () => ask("/api/open", {name, what: "source"}))))), line_,
      make("p", {className: "sub", textContent: t("이미 받은 그림은 건너뛰고, 적은 장수만큼 더 받습니다. 받는 동안 조건을 바꿔 대기열에 넣어 두면 이어서 받습니다.")}));
  } else if (about.pixiv) {
    const found = (await get("pixiv")).artists.find(a => a.id === about.pixiv), far = reach(found?.limit), all = more(t("새 그림 받기"), far.read, {className: "key"});
    column.append(make("div", {className: "row", style: "margin-top:12px"}, far.box), make("div", {className: "row", style: "margin-top:12px"}, all, more(t("5장만 받아 보기"), () => ({trial: true, ...far.read()})), button(t("폴더 열기"), () => ask("/api/open", {name, what: "source"}))),
      make("p", {className: "sub", style: "margin:12px 0 0", textContent: t("이미 받은 그림은 건너뜁니다.")}), panel.box);
    if (found) facts.replaceChildren(found.folder, make("br"), make("span", {className: found.state === "failed" || found.state === "partly" ? "bad" : "", textContent: STATES[found.state] || found.note}));
    if (found?.state !== "finished") all.textContent = found?.state === "new" || found?.state === "tried" ? t("전부 받기") : t("이어서 받기");
    panel.show(!(await get("pixiv")).logged_in);
  } else column.append(make("div", {className: "row", style: "margin-top:12px"}, about.single ? pick : more(t("폴더에 새로 넣은 그림 찾기"), () => ({}), {className: "key"}), button(t("폴더 열기"), () => ask("/api/open", {name, what: "source"}))),
    make("p", {className: "sub", style: "margin:12px 0 0", textContent: t("폴더 안의 그림은 읽기만 하고 바꾸지 않습니다.")}));
  work.append(column, make("img", {className: "mascot", src: "/screens/mascot.png", alt: "", draggable: false}));
  box.append(work);
  screen.append(make("div", {}, make("h1", {textContent: t("1. 모으기")}), make("p", {className: "sub", textContent: about.booru?.words.length === 0 ? t("다른 날의 그림은 첫 화면에서 새로 받으면 그 날짜의 묶음이 따로 생깁니다.") : about.booru ? t("키워드와 조건을 바꿔 가며 더 받을 수 있습니다. 모두 이 카드에 모입니다.") : t("처음 한 번 주소를 넣으면, 다음부터는 새로 올라온 것만 받습니다.")})), box, busy);
  return {close: () => booru?.keep(), hint: t("받는 동안 다른 단계나 다른 작가를 만져도 됩니다."), tick: async (state, ended) => {
    await panel.tick();
    const jobs = state.jobs.filter(j => j.artist === name && ["collect", "fetch", "booru", "prepare"].includes(j.kind));
    for (const b of buttons) b.disabled = jobs.length > 0;
    booru?.show(jobs);
    busy.hidden = !jobs.length;
    busy.replaceChildren(...jobs.map(j => make("div", {style: "display:grid;gap:7px"}, make("strong", {textContent: j.title}), make("progress", j.total ? {max: j.total, value: j.done} : {}),
      make("div", {className: "sub", textContent: (j.total ? `${number(j.done)} / ${number(j.total)}  ` : "") + (j.note || t("준비하는 중입니다."))}))));
    if (ended && !jobs.length) await app.refresh();
  }};
}
