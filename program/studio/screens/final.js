// Step 5: the last choice before the training. What is unclear comes first, characters without a name are grouped by looks.
import {$, act, ask, button, fill, get, make, number, pressed, save, saved, say, typing, url, zoom, t} from "/screens/lib.js";
import {foot} from "/screens/app.js";

const AGES = {young: t("어림"), middle: t("중간"), mature: t("성숙"), male: t("남자")};
const DOUBTS = {age: t("연령대가 애매함"), guess: t("이름이 헷갈림"), names: t("이름이 덜 붙음"), comic: t("만화 컷"), grey: t("흑백이나 스케치"), chibi: t("데포르메"), empty: t("사람 없음"), weak: t("품질 점수가 낮음")};
const doubt = (p, why) => why === "guess" ? t`혹시 ${p.guess[0]}?` : DOUBTS[why];
export async function open(screen, app) {
  const {name} = app;
  screen.className = "fixed final";
  if (!app.about.tagged) { screen.append(make("p", {className: "empty", textContent: t("태그를 단 그림이 아직 없습니다. 4단계에서 태그를 달아 주세요.")})); foot("", t("4. 태깅으로"), () => app.go(4)); return {}; }
  let data = await get("final", {name}), by = new Map(data.pictures.map(p => [p.key, p]));
  const undo = [], picked = new Set();
  let view = null, more = false, ratio = false, shown = [], cells = new Map(), headings = new Map(), last = null, at = null, filled = null;
  const doubtful = p => p.on && p.doubts.length && !p.fine;
  const VIEWS = {doubt: t("먼저 볼 그림"), nameless: t("이름 없는 묶음"), all: app.about.booru ? t("그린 작가별") : t("캐릭터별"), costume: t("코스튬별"), fresh: t("새로 들어온 것"), out: t("뺀 그림")};
  const drawn = app.about.booru, kept = () => { const found = new Map(); for (const p of data.pictures) if (p.on) found.set(p.by, (found.get(p.by) || new Set()).add(p.post)); return by => found.get(by)?.size || 0; };
  const inside = {doubt: doubtful, nameless: p => !p.names.length && !p.settled && (p.on || more), all: p => p.on || more, costume: p => p.costumes, fresh: p => p.new, out: p => !p.on};
  const tabs = make("div", {className: "tabs"}), box = make("div", {className: "scroll"}), side = make("div", {className: "side"}), balance = make("div", {className: "box", hidden: true}), head = make("p", {className: "sub", style: "margin:0"});
  const known = make("datalist", {id: "known"}, ...data.known.map(n => make("option", {value: n})));
  const also = make("label", {className: "row sub"}, make("input", {type: "checkbox", onchange: event => { more = event.target.checked; layout(); }}), t("뺀 그림도 같이 보기"));
  const scale = button(t("비율 보기"), () => { ratio = !ratio; balance.hidden = !ratio; pressed(scale, ratio); count(); });
  screen.append(known, make("div", {className: "row"}, make("div", {className: "grow"}, make("h1", {textContent: t("5. 최종 선별")}), head), also, scale), balance, tabs, make("div", {className: "split"}, box, side));

  /* ---------- the pictures in groups */
  function groups() {
    const list = data.pictures.filter(inside[view]);
    if (view === "doubt") {
      const found = new Map();
      for (const p of list) found.set(p.doubts[0], [...found.get(p.doubts[0]) || [], p]);
      return [...found].map(([why, pictures]) => ({label: DOUBTS[why], pictures}));
    }
    if (view === "nameless") {
      const wanted = new Set(list);
      return data.nameless.map(g => ({label: g.label ? t`이름 없음: ${g.label}` : t("이름 없음: 특징 태그가 없음"), naming: true, pictures: g.keys.map(k => by.get(k)).filter(p => wanted.has(p))})).filter(g => g.pictures.length);
    }
    const found = new Map();
    if (drawn && view === "all") {
      const now = kept();
      for (const p of list) found.set(p.by, [...found.get(p.by) || [], p]);
      return [...found].sort((a, b) => data.received[b[0]] - data.received[a[0]]).map(([by, pictures]) => ({label: by, said: () => t`받은 ${number(data.received[by])}장, 남긴 ${number(kept()(by))}장`, pictures})).sort((a, b) => now(b.label) - now(a.label));
    }
    if (view === "costume") {
      const plain = t("기본 복장"), unclear = t("헷갈림"), rank = label => label === unclear ? 0 : label === plain ? 1 : 2;
      for (const p of list) { const worn = p.costumes.length > 1 || p.dress ? unclear : p.costumes[0] || plain; found.set(worn, [...found.get(worn) || [], p]); }
      return [...found].sort((a, b) => rank(a[0]) - rank(b[0]) || b[1].length - a[1].length).map(([label, pictures]) => ({label, whole: true, said: () => t`모두 ${number(pictures.length)}장, 넣은 ${number(pictures.filter(p => p.on).length)}장`, pictures}));
    }
    for (const p of list) { const who = p.names.join(", ") || (p.settled ? t("이름 없이 둔 그림") : t("이름 없음")); found.set(who, [...found.get(who) || [], p]); }
    return [...found].sort((a, b) => b[1].length - a[1].length).map(([label, pictures]) => ({label, pictures}));
  }
  function layout(first = false) {
    filled?.stop(); cells = new Map(); headings = new Map(); picked.clear(); last = null;
    if (first) view = drawn ? "all" : ["doubt", "nameless", "all"].find(key => key === "all" || data.pictures.some(inside[key]));
    const list = groups();
    shown = list.flatMap(g => g.pictures);
    if (!shown.includes(at)) last = at = shown[0] || null;
    filled = fill(box, list, g => {
      const grid = make("div", {className: "grid"}, ...g.pictures.map(cell)), title = make("div", {className: "row"}, make("h2", {textContent: g.label, style: "margin:0"}), heading(g),
        button(t("모두 고르기"), () => { for (const p of g.pictures) picked.add(p); at = g.pictures[0]; paint(); }, {className: "plain sub"}),
        g.whole && button(t("묶음 빼기"), () => choose(g.pictures.filter(p => p.on), false, "ratio"), {className: "hot", title: t("취향 교재에는 안 들어갑니다")}), g.whole && button(t("묶음 넣기"), () => choose(g.pictures, true, "back"), {title: t("이 묶음에서 전에 뺀 그림도 함께 들어갑니다")}),
        view === "doubt" && button(t("이 묶음은 괜찮음"), () => fine(g.pictures), {className: "plain sub"}));
      return make("section", {className: "group"}, title, g.naming ? naming(g) : null, grid);
    }, 12);
    if (!list.length) box.append(make("p", {className: "empty", textContent: {doubt: t("헷갈리는 그림을 다 보셨습니다."), nameless: t("이름 없는 캐릭터가 없습니다."), fresh: t("새로 들어온 그림이 없습니다."), out: t("뺀 그림이 없습니다."), all: t("학습에 넣을 그림이 없습니다."), costume: ""}[view]}));
    box.scrollTop = 0; paint();
  }
  function heading(g) {
    const e = make("span", {className: "sub", textContent: g.said ? g.said() : t`${number(g.pictures.length)}장`});
    if (g.said) headings.set(e, g.said);
    return e;
  }
  function cell(p) {
    const c = make("button", {className: "pic", title: p.title, onclick: event => pick(p, event), ondblclick: () => big(p)}, make("img", {src: url("small", name, p.key), loading: "lazy", alt: p.title}));
    cells.set(p, c); look(p); return c;
  }
  function look(p) {
    const c = cells.get(p);
    if (!c) return;
    c.classList.toggle("out", !p.on); pressed(c, picked.has(p) || p === at);
    c.querySelectorAll(".tag").forEach(t => t.remove());
    const unclear = p.doubts.length && !p.fine && p.on, text = !p.on ? {again: t("별로"), ratio: t("비율")}[p.why] || t("뺌") : unclear ? doubt(p, p.doubts[0]) : "";
    if (text) c.append(make("span", {className: "tag l " + (p.on ? "warn" : "hot"), textContent: text}));
    if (p.age) c.append(make("span", {className: "tag", textContent: AGES[p.age]}));
  }
  function pick(p, event) {
    if (event.shiftKey && last) { const [a, b] = [shown.indexOf(last), shown.indexOf(p)].sort((x, y) => x - y); for (const q of shown.slice(a, b + 1)) picked.add(q); }
    else if (event.ctrlKey || event.metaKey) { if (at && !picked.size) picked.add(at); if (!picked.delete(p)) picked.add(p); }
    else picked.clear();
    last = at = p; paint();
  }
  const targets = () => picked.size ? [...picked] : at ? [at] : [];
  const big = p => { const list = shown; zoom(list.map(q => ({src: url("large", name, q.key), text: q.title})), Math.max(0, list.indexOf(p))); };

  /* ---------- one name for a whole group */
  function naming(g) {
    const field = make("input", {placeholder: t("이름을 한 번 치면 묶음 전체에 붙습니다"), autocomplete: "off", spellcheck: false, className: "grow", style: "max-width:360px"});
    field.setAttribute("list", "known"); field.setAttribute("aria-label", t("캐릭터 이름"));
    const box = make("div", {}, make("form", {className: "row", onsubmit: act(async () => { await call(g.pictures, field.value, box); })}, field, make("button", {textContent: t("이름 붙이기"), className: "key"}),
      button(t("이름 없이 두기"), () => rename(g.pictures, []), {type: "button", title: t("창작 캐릭터처럼 붙일 이름이 없을 때")}), button(t("고른 그림만 묶음에서 빼기"), () => {
        const out = targets().filter(p => g.pictures.includes(p));
        if (!out.length) throw new Error(t("이 묶음에서 잘못 섞인 그림을 먼저 골라 주세요."));
        const group = data.nameless.find(x => x.keys.includes(g.pictures[0].key)), gone = new Set(out.map(p => p.key));
        group.keys = group.keys.filter(k => !gone.has(k));
        data.nameless.push({label: t`${group.label || t("특징 태그가 없음")} (따로 뺀 그림)`, keys: [...gone]});
        const place = document.querySelector(".scroll").scrollTop; layout(); document.querySelector(".scroll").scrollTop = place;
      }, {type: "button"})));
    return box;
  }
  /* A Korean name needs the tag that the model knows; it is asked for once. */
  async function call(pictures, text, box) {
    const names = text.split(",").map(n => n.trim()).filter(Boolean);
    if (!names.length) throw new Error(t("이름을 적어 주세요."));
    const strange = names.find(n => !data.known.includes(n) && !/^[\x20-\x7e]+$/.test(n));
    if (!strange) return rename(pictures, names);
    const search = make("input", {placeholder: t("영어로 찾기, 예: fern"), autocomplete: "off", spellcheck: false}), found = make("div", {className: "chips"});
    const take = async tag => { await ask("/api/english", {korean: strange, tag}); data.known.push(strange); known.append(make("option", {value: strange})); box.querySelector(".ask")?.remove(); await call(pictures, text, box); };
    search.oninput = act(async () => {
      const typed = search.value.trim(), list = typed.length > 1 ? await get("characters", {text: typed}) : [];
      if (typed !== search.value.trim()) return;
      found.replaceChildren(...list.slice(0, 12).map(t => button(t, () => take(t), {className: "chip", type: "button"})), typed ? button(t`"${typed}" 그대로 쓰기`, () => take(typed), {className: "chip warn", type: "button"}) : "");
    });
    box.querySelector(".ask")?.remove();
    box.append(make("div", {className: "note ask", style: "margin-top:8px;display:grid;gap:8px"}, make("div", {textContent: t`"${strange}"은 처음 보는 이름입니다. 캡션에 넣을 영어 태그를 한 번만 정해 주세요.`}), search, found));
    search.focus();
  }
  async function rename(pictures, names) {
    const before = pictures.map(p => [p, p.names, p.settled, p.typed]);
    await save("/api/names", {name, items: Object.fromEntries(pictures.map(p => [p.key, names]))});
    for (const p of pictures) { p.names = names; p.typed = names; p.settled = true; p.doubts = p.doubts.filter(d => d !== "guess" && d !== "names"); }
    undo.push(async () => { await save("/api/names", {name, items: Object.fromEntries(before.map(([p, , , typed]) => [p.key, typed ?? null]))}); for (const [p, n, s, typed] of before) { p.names = n; p.settled = s; p.typed = typed; } layout(); });
    say(names.length ? t`${number(pictures.length)}장에 "${names.join(", ")}" 이름을 붙였습니다.` : t`${number(pictures.length)}장을 이름 없이 두었습니다.`);
    const place = box.scrollTop; layout(); box.scrollTop = place;
  }

  /* ---------- in or out, and the age */
  function choose(list, on, why, keep = true) {
    const changed = list.filter(p => p.on !== on || !on && p.why !== why);
    if (!changed.length) return;
    const before = changed.map(p => [p, p.on, p.why]);
    for (const p of changed) { p.on = on; p.why = on ? null : why; }
    save("/api/choose", {name, why, items: Object.fromEntries(changed.map(p => [p.key, on]))}).catch(() => { for (const [p, o, w] of before) Object.assign(p, {on: o, why: w}); paint(); });
    if (keep) undo.push(() => { for (const reason of new Set(before.map(b => b[1] ? "back" : b[2] || "again"))) choose(before.filter(b => (b[1] ? "back" : b[2] || "again") === reason).map(b => b[0]), reason === "back", reason, false); });
    onward(list); paint();
  }
  function fine(list) {
    const now = list.filter(p => !p.fine);
    for (const p of now) p.fine = true;
    save("/api/confirm", {name, keys: now.map(p => p.key), fine: true});
    undo.push(() => { for (const p of now) p.fine = false; save("/api/confirm", {name, keys: now.map(p => p.key), fine: false}); paint(); });
    onward(list); paint();
  }
  function age(list, value) {
    const before = list.map(p => [p, p.age, p.unsure, p.doubts]);
    const set = items => save("/api/ages", {name, items: Object.fromEntries(items)});
    for (const p of list) { p.age = value; p.unsure = false; p.doubts = p.doubts.filter(d => d !== "age"); }
    set(list.map(p => [p.key, value]));
    undo.push(() => { for (const [p, a, u, d] of before) Object.assign(p, {age: a, unsure: u, doubts: d}); set(before.map(([p, a, u]) => [p.key, u ? {age: a, unsure: true} : a])); paint(); });
    paint();
  }
  function onward(list) { if (list.length === 1 && !picked.size) { const next = shown[shown.indexOf(list[0]) + 1]; if (next) last = at = next; } else picked.clear(); }
  async function takeBack() { const step = undo.pop(); if (step) { await step(); paint(); } }

  function illustrators(all) {
    const now = kept(), list = Object.entries(data.received).map(([by, n]) => [by, now(by), n]).sort((a, b) => b[1] - a[1] || b[2] - a[2]), most = Math.max(1, ...list.map(l => l[2]));
    return make("div", {className: "bars", style: "max-height:190px;overflow:auto;padding-inline-end:10px"}, ...list.flatMap(([by, n, got]) => [make("span", {textContent: by, style: "max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap", title: by}),
      make("b", {style: `width:${100 * got / most}%`}, make("i", {style: `width:${100 * Math.min(1, n / got)}%`})), make("span", {className: "sub", textContent: t`${number(n)} / ${number(got)}장, ${Math.round(100 * n / Math.max(1, all))}%`})]));
  }
  function count() {
    const on = data.pictures.filter(p => p.on);
    head.textContent = t`학습에 넣을 그림 ${number(on.length)}장, 뺀 그림 ${number(data.pictures.length - on.length)}장. 태그가 달린 그림 전부입니다.` + (data.barred ? t` 어린 캐릭터의 성인 그림 ${number(data.barred)}장은 언제나 뺍니다.` : "");
    if (ratio) {
      const ages = Object.entries(AGES).map(([key, text]) => [text, on.filter(p => p.age === key).length]), unset = on.filter(p => !p.age).length, who = new Map();
      if (unset) ages.push([t("안 정함"), unset]);
      for (const p of on) for (const n of p.names.length ? p.names : [t("이름 없음")]) who.set(n, (who.get(n) || 0) + 1);
      const bars = list => { const most = Math.max(1, ...list.map(l => l[1])); return make("div", {className: "bars"}, ...list.flatMap(([text, n]) => [make("span", {textContent: text}), make("i", {style: `width:${100 * n / most}%`}), make("span", {className: "sub", textContent: t`${number(n)}장, ${Math.round(100 * n / Math.max(1, on.length))}%`})])); };
      balance.replaceChildren(make("div", {style: "display:grid;grid-template-columns:1fr 1fr;gap:28px"}, make("div", {}, make("h2", {textContent: t("연령대")}), bars(ages)), drawn ? make("div", {}, make("h2", {textContent: t("그린 작가 (남긴 장수 / 받은 장수)")}), illustrators(on.length)) : make("div", {}, make("h2", {textContent: t("많은 캐릭터")}), bars([...who].sort((a, b) => b[1] - a[1]).slice(0, 6)))));
    }
    tabs.replaceChildren(...Object.entries(VIEWS).map(([key, text]) => [key, text, data.pictures.filter(inside[key]).length]).filter(([key, , n]) => n || key === "all" || key === view)
      .map(([key, text, n]) => pressed(make("button", {textContent: `${text} ${number(n)}`, onclick: () => { view = key; layout(); }}), key === view)));
    const left = data.pictures.filter(doubtful).length;
    foot(left ? t`먼저 볼 그림이 ${number(left)}장 남았습니다. 그대로 넘어가도 됩니다.` : "", t("다음: 굽기"), async () => { await saved(); await ask("/api/reach", {name, step: 6}); await app.go(6); }, !on.length);
  }
  function paint() {
    for (const p of cells.keys()) look(p);
    for (const [e, said] of headings) e.textContent = said();
    count();
    const list = targets(), p = at && list.includes(at) ? at : list[0];
    if (!p) { side.replaceChildren(make("p", {className: "sub", textContent: t("그림을 누르면 여기에 크게 보입니다. Ctrl이나 Shift를 누른 채 누르면 여러 장을 고릅니다.")})); return; }
    const src = url("large", name, p.key), old = side.querySelector(".view img");
    const view_ = old?.getAttribute("src") === src ? old.parentElement : make("div", {className: "view"}, make("img", {src, alt: p.title, style: "cursor:zoom-in", onclick: () => big(p)}));
    const who = make("input", {value: p.names.join(", "), autocomplete: "off", spellcheck: false, placeholder: p.guess.length ? t`혹시 ${p.guess[0]}?` : t("이름 없음"), className: "grow"});
    who.setAttribute("list", "known"); who.setAttribute("aria-label", t("이름"));
    const naming = make("div", {}, make("form", {className: "row", onsubmit: act(() => who.value.trim() ? call(list, who.value, naming) : rename(list, []))}, who, make("button", {textContent: t("이름 바꾸기")})));
    const some = list.some(q => q.on);
    side.replaceChildren(make("strong", {textContent: list.length > 1 ? t`고른 그림 ${number(list.length)}장` : p.title}), ...p.doubts.length && list.length === 1 ? [make("div", {className: "chips"}, ...p.doubts.map(d => make("span", {className: "chip warn", textContent: doubt(p, d)})))] : [],
      ...p.costumes?.length && list.length === 1 ? [make("div", {className: "sub", textContent: t`코스튬: ${p.costumes.join(", ")}`})] : [],
      ...p.dress && list.length === 1 ? [make("div", {className: "sub", textContent: t`코스튬 태그는 없는데 ${p.dress} 태그가 있습니다. 다른 코스튬일 수 있습니다.`})] : [], view_,
      make("div", {className: "acts"},
        make("div", {className: "pair"}, button(t("다시 보니 별로 (D)"), () => choose(targets(), false, "again"), {className: "hot", title: t("취향 교재에 비추로 적습니다")}), button(t("비율 맞추려고 (R)"), () => choose(targets(), false, "ratio"), {className: "hot", title: t("교재에는 안 들어갑니다")})),
        make("div", {className: "pair"}, button(t("도로 넣기 (F)"), () => choose(targets(), true, "back"), {disabled: list.every(q => q.on)}), button(t("괜찮음 (G)"), () => fine(targets()), {disabled: !some || !list.some(q => q.doubts.length && !q.fine)})),
        button(t("되돌리기 (Z)"), takeBack, {disabled: !undo.length, className: "plain back"})),
      make("div", {className: "tabs ages"}, ...Object.entries(AGES).map(([key, text], n) => pressed(make("button", {textContent: `${text} (${n + 1})`, onclick: () => age(targets(), key)}), list.every(q => q.age === key)))), naming);
  }
  layout(true);
  return {close: () => filled?.stop(), key: event => {
    if (typing(event) || event.altKey || event.ctrlKey && event.code !== "KeyZ") return;
    const list = targets(), step = {ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}[event.key];
    if (step && shown.length) {
      event.preventDefault(); picked.clear();
      let next = shown.indexOf(at) + step;
      if (event.key.endsWith("Down") || event.key.endsWith("Up")) next = beside(step);
      last = at = shown[Math.min(shown.length - 1, Math.max(0, next))]; paint(); cells.get(at)?.scrollIntoView({block: "nearest"});
    } else if (event.code === "KeyD") choose(list, false, "again"); else if (event.code === "KeyR") choose(list, false, "ratio"); else if (event.code === "KeyF") choose(list, true, "back");
    else if (event.code === "KeyG") fine(list.filter(p => p.doubts.length)); else if (event.code === "KeyZ") act(takeBack)();
    else if (/^Digit[1-4]$/.test(event.code) && list.length) age(list, Object.keys(AGES)[event.code[5] - 1]);
    else if (event.code === "Space" && at) { event.preventDefault(); big(at); }
  }};
  /* The picture in the row above or below, by where it is on the screen. */
  function beside(step) {
    const from = cells.get(at)?.getBoundingClientRect(), here = shown.indexOf(at);
    if (!from) return 0;
    let best = here, near = Infinity, row = null;
    for (let i = here + step; i >= 0 && i < shown.length; i += step) {
      const c = cells.get(shown[i])?.getBoundingClientRect();
      if (!c) break;
      if (Math.abs(c.top - from.top) < 4) continue;
      row ??= c.top;
      if (Math.abs(c.top - row) > 4) break;
      if (Math.abs(c.left - from.left) < near) { near = Math.abs(c.left - from.left); best = i; }
    }
    return best;
  }
}
