// Step 3: the first choice. The quality score puts the pictures in order, the person decides.
import {act, ask, button, fill, get, make, number, pressed, save, saved, say, typing, url, zoom, t} from "/screens/lib.js";
import {foot} from "/screens/app.js";

const VIEWS = {fresh: [t("새 그림"), p => !p.seen], open: [t("아직 안 정한 것"), p => p.state === "open"], keep: [t("남긴 것"), p => p.state === "keep"], drop: [t("버린 것"), p => p.state === "drop"], all: [t("전체"), () => true]};
const ORDERS = {low: t("낮은 점수부터"), high: t("높은 점수부터"), made: t("받은 순서"), by: t("그린 작가별"), fresh: t("최신순"), old: t("오래된순")};
export async function open(screen, app) {
  const {name, about} = app;
  screen.className = "fixed first";
  const pictures = await get("first", {name}), undo = [];
  const scored = pictures.some(p => p.score != null);
  let view = pictures.some(VIEWS.fresh[1]) ? "fresh" : "keep", order = about.booru ? "by" : about.dated ? "fresh" : scored ? "low" : "made", shown = [], cells = new Map(), headings = new Map(), at = 0, filled = null;
  const tabs = make("div", {className: "tabs"}), orders = make("div", {className: "tabs"}), box = make("div", {className: "scroll"}), grid = make("div", {className: "grid"}), view_ = make("div", {className: "view"}), words = make("div");
  const back = button(t("되돌리기 (Z)"), () => takeBack(), {disabled: true});
  const older = make("div", {hidden: true});
  box.append(grid);
  screen.append(make("div", {className: "row"}, make("div", {className: "grow"}, make("h1", {textContent: t("3. 1차 고르기")}),
      make("p", {className: "sub", style: "margin:0", textContent: about.kind === "youtube" ? t("엔진이 확정한 그림은 따로 안 눌러도 남습니다. 버릴 것만 누르세요.") : t("안 누른 그림은 남습니다. 버릴 것만 누르세요.")}))),
    make("div", {className: "row"}, tabs, make("span", {className: "grow"}), orders),
    make("div", {className: "split"}, box, make("div", {className: "side"}, view_, words,
      make("div", {className: "row"}, button(t("남김 (F)"), () => mark("keep"), {className: "grow"}), button(t("버림 (D)"), () => mark("drop"), {className: "hot grow"}), back), older,
      make("div", {className: "sub"}, t("방향키로 옮기고 Space로 크게 봅니다.")),
      make("span", {className: "slot", title: t("내 따봉과 비추로 배우는 AI가 나중에 들어올 자리입니다. 고르실 때마다 교재가 쌓입니다."), textContent: t`빈자리: 취향 AI 점수 (교재 ${number(about.taught.up + about.taught.down)}장)`}))));

  /* The newest work first; the pictures of one work stay in their own order. The number of a work says when it was posted,
     the place in the listing does not where there are folders in folders. A file without a number has no place in time. */
  const posted = p => typeof p.work === "number" ? p.work : -1, dates = () => about.dated && ["fresh", "old"].includes(order);
  function layout(keep) {
    filled?.stop();
    shown = pictures.filter(VIEWS[view][1]);
    headings = new Map();
    if (order === "by") {
      const many = posts(() => true);
      shown.sort((a, b) => many.get(b.by).size - many.get(a.by).size || a.by.localeCompare(b.by) || (b.score ?? 0) - (a.score ?? 0));
    } else if (order === "fresh") shown.sort((a, b) => posted(b) - posted(a) || pictures.indexOf(a) - pictures.indexOf(b));
    else if (order === "old") shown.sort((a, b) => (posted(a) < 0) - (posted(b) < 0) || posted(a) - posted(b) || pictures.indexOf(a) - pictures.indexOf(b));
    else if (order !== "made") shown.sort((a, b) => (a.score ?? 99) * (order === "low" ? 1 : -1) - (b.score ?? 99) * (order === "low" ? 1 : -1));
    at = Math.max(0, shown.indexOf(keep));
    cells = new Map();
    const items = [];
    let title = null;
    for (const p of shown) {
      if (order === "made" && about.kind === "youtube" && p.title !== title) { title = p.title; items.push(title); }
      if (dates() && p.year !== title) { title = p.year; items.push({year: title}); }
      if (order === "by" && p.by !== title) { title = p.by; items.push({by: title}); }
      items.push(p);
    }
    filled = fill(grid, items, p => {
      if (typeof p === "string") return make("h2", {textContent: p});
      if ("year" in p && !p.key) return make("h2", {}, p.year ? t`${p.year}년` : t("올린 해를 모르는 그림"), "  ", make("span", {className: "sub", style: "font-weight:400", textContent: t`${number(shown.filter(q => q.year === p.year).length)}장`}));
      if (!p.key) { const said = make("span", {className: "sub", style: "font-weight:400"}); headings.set(p.by, said); count(); return make("h2", {}, p.by + "  ", said); }
      const cell = make("button", {className: "pic", title: p.title, onclick: () => { at = shown.indexOf(p); paint(); }, ondblclick: big}, make("img", {src: url("small", name, p.key), loading: "lazy", alt: p.title}));
      if (p.score != null) cell.append(make("span", {className: "tag", textContent: p.score.toFixed(2)}));
      cells.set(p, cell); look(p); return cell;
    });
    if (!shown.length) grid.append(make("p", {className: "empty", textContent: view === "fresh" ? t("새로 볼 그림이 없습니다. 다음 단계로 가시면 됩니다.") : t("여기에 해당하는 그림이 없습니다.")}));
    box.scrollTop = 0; paint();
  }
  /* {illustrator: pictures of the site}; the pieces of a tall one count once */
  function posts(test) { const found = new Map(); for (const p of pictures) if (test(p)) found.set(p.by, (found.get(p.by) || new Set()).add(p.post)); return found; }
  function count() {
    if (!headings.size) return;
    const many = posts(() => true), kept = posts(p => p.state !== "drop");
    for (const [by, said] of headings) said.textContent = t`받은 ${number(many.get(by).size)}장, 남긴 ${number(kept.get(by)?.size || 0)}장`;
  }
  function look(p) {
    const cell = cells.get(p);
    if (!cell) return;
    cell.classList.toggle("out", p.state === "drop"); cell.classList.toggle("keep", p.state === "keep" && p.by_hand);
    cell.querySelector(".l")?.remove();
    const text = p.state === "drop" ? t("버림") : p.state === "open" ? t("안 정함") : p.by_hand ? t("남김") : "";
    if (text) cell.append(make("span", {className: "tag l" + (p.state === "drop" ? " hot" : p.state === "open" ? " warn" : ""), textContent: text}));
  }
  let old = null;
  function paint() {
    count();
    tabs.replaceChildren(...Object.entries(VIEWS).map(([key, [text, test]]) => [key, text, pictures.filter(test).length]).filter(([key, , n]) => n || key === view || key === "fresh")
      .map(([key, text, n]) => pressed(make("button", {textContent: `${text} ${number(n)}`, onclick: () => { view = key; layout(shown[at]); }}), key === view)));
    orders.replaceChildren(...Object.entries(ORDERS).filter(([key]) => (key !== "by" || about.booru) && (key !== "fresh" && key !== "old" || about.dated) && (key !== "made" || !about.dated)).map(([key, text]) => pressed(make("button", {textContent: text, disabled: !scored && ["low", "high"].includes(key), title: !scored && ["low", "high"].includes(key) ? t("품질 점수를 매긴 뒤에 쓸 수 있습니다") : "", onclick: () => { order = key; layout(shown[at]); }}), key === order)),
      ...about.can_score && pictures.some(p => p.score == null && p.state !== "drop") ? [button(t("점수 매기기"), () => ask("/api/score", {name}))] : []);
    const p = shown[at];
    cells.get(old)?.classList.remove("now"); old = p;
    if (p) {
      filled.until(at + 30);
      const cell = cells.get(p); cell?.classList.add("now"); cell?.scrollIntoView({block: "nearest"});
      if (view_.firstChild?.dataset?.key !== p.key) view_.replaceChildren(make("img", {src: url("large", name, p.key), alt: p.title, dataset: {key: p.key}, onclick: big, style: "cursor:zoom-in"}));
      words.replaceChildren(make("strong", {textContent: p.title}), make("div", {className: "sub", textContent: p.score == null ? t("품질 점수 없음") : t`품질 점수 ${p.score.toFixed(2)} (순서만 보세요)`}));
    } else { view_.replaceChildren(); words.replaceChildren(); }
    back.disabled = !undo.length;
    older.hidden = !dates() || !p || posted(p) < 0; older.replaceChildren(button(t("여기부터 옛날 그림 전부 버리기"), sweep, {className: "hot", style: "width:100%"}));
    const left = pictures.filter(VIEWS.open[1]).length, fresh = pictures.filter(p => !p.seen).length;
    foot(left ? t`아직 안 정한 그림이 ${number(left)}장 있습니다.` : fresh ? t`새 그림 ${number(fresh)}장을 다 보셨으면 넘어가세요. 남은 그림은 따봉으로 적어 둡니다.` : "", t("다음: 태깅"), leave, left > 0);
  }
  function big() { zoom(shown.map(p => ({src: url("large", name, p.key), text: p.title})), at); }
  function mark(state) {
    const p = shown[at];
    if (!p) return;
    undo.push([[p, p.state, p.by_hand]]);
    p.state = state; p.by_hand = true;
    save("/api/decide", {name, items: {[p.key]: state}}).catch(() => { p.state = undo.at(-1)?.[0][1] || p.state; look(p); });
    look(p); if (at < shown.length - 1) at++; paint();
  }
  /* This picture and everything posted before it. The first press says what would go. */
  function sweep() {
    const p = shown[at];
    const gone = pictures.filter(q => q.state !== "drop" && posted(q) >= 0 && posted(q) <= posted(p)), left = pictures.filter(q => q.state !== "drop").length - gone.length;
    if (!gone.length) throw new Error(t("여기부터는 이미 모두 버렸습니다."));
    older.replaceChildren(make("div", {className: "note", style: "display:grid;gap:8px"}, make("div", {textContent: t`이 그림과 그보다 먼저 올린 그림 ${number(gone.length)}장을 버립니다. 남는 그림은 ${number(left)}장입니다.`}),
      make("div", {className: "row"}, button(t`${number(gone.length)}장 버리기`, () => {
        undo.push(gone.map(q => [q, q.state, q.by_hand]));
        for (const q of gone) { q.state = "drop"; q.by_hand = true; look(q); }
        save("/api/decide", {name, old: true, items: Object.fromEntries(gone.map(q => [q.key, "drop"]))}).catch(() => { for (const [q, state, by_hand] of undo.pop() || []) { Object.assign(q, {state, by_hand}); look(q); } paint(); });
        say(t`옛날 그림 ${number(gone.length)}장을 버렸습니다. 되돌리기(Z)를 누르면 돌아옵니다.`); paint();
      }, {className: "hot"}), button(t("그만두기"), paint))));
  }
  function takeBack() {
    const last = undo.pop();
    if (!last) return;
    for (const [p, state, by_hand] of last) { Object.assign(p, {state, by_hand}); look(p); }
    save("/api/decide", {name, old: last.length > 1, items: Object.fromEntries(last.map(([p, state, by_hand]) => [p.key, by_hand ? state : null]))});
    if (shown.includes(last[0][0])) at = shown.indexOf(last[0][0]);
    paint();
  }
  async function leave() {
    await saved(); await ask("/api/passed", {name}); await ask("/api/reach", {name, step: 4}); await app.go(4);
  }
  layout();
  return {close: () => filled?.stop(), tick: async (state, ended) => { if (ended && state.past[0]?.artist === name && ["prepare", "score"].includes(state.past[0].kind)) { await saved(); await app.refresh(); } },
    key: event => {
      if (typing(event) || event.ctrlKey && event.code !== "KeyZ" || event.altKey) return;
      const wide = Math.max(1, getComputedStyle(grid).gridTemplateColumns.split(" ").length), step = {ArrowRight: 1, ArrowLeft: -1, ArrowDown: wide, ArrowUp: -wide}[event.key];
      if (step) { event.preventDefault(); at = Math.min(shown.length - 1, Math.max(0, at + step)); paint(); }
      else if (event.code === "KeyF") mark("keep"); else if (event.code === "KeyD") mark("drop"); else if (event.code === "KeyZ") takeBack();
      else if (event.code === "Space") { event.preventDefault(); if (shown[at]) big(); }
    }};
}
