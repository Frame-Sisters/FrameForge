// Step 2: blank margins, tall pictures with several panels, and pictures that look the same.
import {$, act, ask, button, fill, get, make, number, pressed, say, typing, url, zoom, t} from "/screens/lib.js";
import {foot} from "/screens/app.js";

const REASONS = {tall: t("세로로 길어 여백이나 다른 컷이 섞였을 수 있습니다."), small: t("잘린 크기가 작습니다."), "no drawing found": t("그림을 못 찾아 그대로 두었습니다."), margin: t("한 가지 색 여백이 있습니다.")};
const FLAWS = {tall: t("김"), text: t("글자"), small: t("작음")};
export async function open(screen, app) {
  const {name, about} = app, youtube = about.kind === "youtube";
  screen.className = "fixed trim";
  let data = await get("trims", {name}), twins = await get("twins", {name}), tab, view = "check", chosen = null, filled = null;
  const long = () => [...data.strips, ...youtube ? data.pictures.filter(p => p.parts || p.check.includes("tall")) : []];
  tab = data.pictures.some(p => p.check.length) || !long().length ? "margin" : "long";
  const tabs = make("div", {className: "tabs"}), body = make("div", {style: "flex:1;min-height:0;display:flex;flex-direction:column;gap:var(--s3)"});
  screen.append(make("div", {className: "row"}, make("div", {className: "grow"}, make("h1", {textContent: t("2. 다듬기")}),
    make("p", {className: "sub", style: "margin:0", textContent: t("여백을 자르고, 웹툰식 긴 그림을 컷별로 나누고, 같은 그림을 묶습니다. 원본 파일은 바꾸지 않습니다.")})), tabs), body);

  async function reload(keep = chosen?.key) {
    data = await get("trims", {name}); twins = await get("twins", {name});
    chosen = [...data.pictures, ...data.strips].find(p => p.key === keep) || null;
    draw();
  }
  function draw() {
    filled?.stop();
    const counts = {margin: data.pictures.filter(p => p.check.length).length, long: long().length, same: twins.length};
    tabs.replaceChildren(...[["margin", t("여백")], ["long", t("긴 그림")], ["same", t("같은 그림")]].map(([key, text]) => pressed(make("button", {textContent: counts[key] ? `${text} ${number(counts[key])}` : text, onclick: () => { tab = key; chosen = null; draw(); }}), key === tab)));
    ({margin, long: tall, same})[tab]();
    foot(data.waiting ? t`아직 살펴보지 않은 그림이 ${number(data.waiting)}장 있습니다. 모으기가 끝나면 알아서 살펴봅니다.` : data.unread?.length ? t`열리지 않는 그림 ${number(data.unread.length)}장은 빼고 갑니다: ${data.unread.slice(0, 3).join(", ")}` : t("그대로 두고 넘어가셔도 됩니다."));
  }

  /* ---------- margins */
  function margin() {
    const views = {check: [t("확인해 볼 것"), p => p.check.length], hand: [t("직접 고친 것"), p => p.by_hand || p.parts], all: [t("전체"), () => true]};
    if (!data.pictures.some(views[view][1])) view = "all";
    const shown = data.pictures.filter(views[view][1]), box = make("div", {className: "scroll"}), grid = make("div", {className: "grid", style: "--cell:150px"}), side = make("div", {className: "side"});
    box.append(grid);
    const ideas = data.pictures.filter(p => p.check.includes("margin"));
    body.replaceChildren(make("div", {className: "row"}, make("div", {className: "tabs"}, ...Object.entries(views).map(([key, [text, test]]) => pressed(make("button", {textContent: `${text} ${number(data.pictures.filter(test).length)}`, onclick: () => { view = key; draw(); }}), key === view))),
      make("span", {className: "sub grow", textContent: youtube ? t("밝은 부분만 남습니다. 틀린 것은 눌러서 고치세요.") : t("점선이 자르자는 자리입니다. 누르기 전에는 자르지 않습니다.")}),
      !youtube && ideas.length ? [button(t`제안대로 모두 자르기 (${number(ideas.length)}장)`, async () => { say(t("자르는 중입니다.")); await ask("/api/found", {name, keys: ideas.map(p => p.key), on: true}); await reload(); say(t`${number(ideas.length)}장의 여백을 잘랐습니다.`); }, {className: "key"}),
        button(t("모두 그대로 두기"), async () => { await ask("/api/found", {name, keys: ideas.map(p => p.key), on: false}); await reload(); })] : null), make("div", {className: "split"}, box, side));
    filled = fill(grid, shown, p => {
      const [w, h] = p.size, place = b => `left:${b[0] / w * 100}%;top:${b[1] / h * 100}%;width:${(b[2] - b[0]) / w * 100}%;height:${(b[3] - b[1]) / h * 100}%`;
      const frame = make("div", {className: "cut", style: `aspect-ratio:${w}/${h};max-width:100%`}, make("img", {src: url("small", name, p.key, "&raw=1"), loading: "lazy", alt: p.title}));
      for (const b of p.parts || (p.box ? [p.box] : [])) frame.append(make("i", {style: place(b), className: p.parts ? "idea" : ""}));
      if (!p.box && p.found && p.check.length) frame.append(make("i", {style: place(p.found), className: "idea"}));
      const cell = make("button", {className: "pic" + (p === chosen ? " now" : ""), title: p.title, onclick: () => { grid.querySelector(".now")?.classList.remove("now"); cell.classList.add("now"); chosen = p; edit(side); }}, frame);
      const word = p.parts ? t`${p.parts.length}조각` : p.by_hand ? t("직접") : "";
      if (word) cell.append(make("span", {className: "tag", textContent: word}));
      return cell;
    });
    if (!shown.length) grid.append(make("p", {className: "empty", textContent: t("살펴본 그림이 없습니다. 먼저 그림을 모아 주세요.")}));
    edit(side);
  }
  function edit(side) {
    if (!chosen) { side.replaceChildren(make("p", {className: "sub", textContent: t("왼쪽에서 그림을 누르면 여기서 자르는 자리를 고칠 수 있습니다.")})); return; }
    const p = chosen, [w, h] = p.size;
    let box = [...p.box || p.found || [0, 0, w, h]];
    const frame = make("div", {id: "frame"}), sheet = make("div", {id: "sheet"}, make("img", {src: url("large", name, p.key, "&raw=1"), alt: p.title}), frame), view = make("div", {className: "view"}, sheet);
    const place = () => { frame.style.cssText = `left:${box[0] / w * 100}%;top:${box[1] / h * 100}%;width:${(box[2] - box[0]) / w * 100}%;height:${(box[3] - box[1]) / h * 100}%`; };
    for (const [x, y, cursor] of [[0, 0, "nwse"], [1, 0, "nesw"], [0, 1, "nesw"], [1, 1, "nwse"], [.5, 0, "ns"], [.5, 1, "ns"], [0, .5, "ew"], [1, .5, "ew"]])
      frame.append(make("b", {style: `left:${x * 100}%;top:${y * 100}%;cursor:${cursor}-resize`, dataset: {x, y}}));
    frame.onpointerdown = event => {
      event.preventDefault(); frame.setPointerCapture(event.pointerId);
      const from = [event.clientX, event.clientY], start = [...box], scale = w / sheet.getBoundingClientRect().width, {x, y} = event.target.dataset;
      frame.onpointermove = e => {
        const dx = (e.clientX - from[0]) * scale, dy = (e.clientY - from[1]) * scale;
        if (x === undefined) { const mx = Math.min(w - start[2], Math.max(-start[0], dx)), my = Math.min(h - start[3], Math.max(-start[1], dy)); box = [start[0] + mx, start[1] + my, start[2] + mx, start[3] + my]; }
        else {
          if (x === "0") box[0] = Math.min(box[2] - 64, Math.max(0, start[0] + dx)); if (x === "1") box[2] = Math.max(box[0] + 64, Math.min(w, start[2] + dx));
          if (y === "0") box[1] = Math.min(box[3] - 64, Math.max(0, start[1] + dy)); if (y === "1") box[3] = Math.max(box[1] + 64, Math.min(h, start[3] + dy));
        }
        place();
      };
      frame.onpointerup = frame.onpointercancel = () => { frame.onpointermove = null; };
    };
    const cut = b => async () => { await ask("/api/box", {name, key: p.key, box: b}); await reload(); say(t("저장했습니다.")); };
    side.replaceChildren(make("strong", {textContent: p.title}), ...p.check.length ? [make("div", {className: "sub", textContent: p.check.map(r => REASONS[r] || r).join(" ")})] : [], view,
      make("div", {className: "row"}, button(t("이대로 자르기"), () => cut(box.map(Math.round))(), {className: "key"}), button(t("자르지 않기"), cut("whole")), youtube && button(t("알아서 자르게 되돌리기"), cut(null)), button(t("여러 컷으로 나누기"), () => { tab = "long"; draw(); })));
    const fit = () => { const room = view.getBoundingClientRect(), scale = Math.min(room.width / w, room.height / h); sheet.style.width = w * scale + "px"; };
    new ResizeObserver(fit).observe(view); place();
  }

  /* ---------- tall pictures: a click adds a cut, a click on a cut takes it away */
  function tall() {
    const list = long(), box = make("div", {className: "scroll"}), side = make("div", {className: "side"});
    if (chosen && !list.includes(chosen)) list.unshift(chosen);
    body.replaceChildren(make("p", {className: "sub", style: "margin:0", textContent: t("컷 사이에 빈 띠가 있으면 거기서 나눕니다. 조각을 누르면 학습에서 빠지고, 다시 누르면 돌아옵니다.")}), make("div", {className: "split"}, box, side));
    filled = fill(box, list, s => {
      const word = s.parts ? t`조각 ${s.parts.length}개` : s.mode ? {cut: t`조각 ${s.pieces.length}개`, unclear: t("정해 주셔야 합니다. 정하기 전에는 학습에 안 들어갑니다."), whole: t("통째로 학습에 들어갑니다.")}[s.mode] : t("한 장으로 들어갑니다.");
      const parts = s.pieces ? s.pieces.map(p => {
        const cell = make("button", {className: "pic" + (p.on ? "" : " out"), onclick: act(async () => { p.on = !p.on; cell.classList.toggle("out", !p.on); await ask("/api/pieces", {name, items: {[p.key]: p.on}}); })}, make("img", {src: url("small", name, p.key), loading: "lazy", alt: ""}));
        if (p.flaw) cell.append(make("span", {className: "tag warn", textContent: FLAWS[p.flaw]}));
        return cell;
      }) : s.parts ? s.parts.map((_, n) => make("div", {className: "pic"}, make("img", {src: url("small", name, s.key.replace(".png", `_p${n + 1}.png`)), alt: ""}))) : [make("div", {className: "pic"}, make("img", {src: url("small", name, s.key, "&raw=1"), loading: "lazy", alt: ""}))];
      return make("div", {className: "group"}, make("div", {className: "row"}, make("div", {className: "grow"}, make("strong", {textContent: s.title || s.key}), make("div", {className: "sub" + (s.mode === "unclear" ? " bad" : ""), textContent: `${s.size.join("×")}, ${word}`})),
        button(s.mode === "cut" || s.parts ? t("자르는 곳 고치기") : t("직접 나누기"), async () => { chosen = s; await lines(side); }, {className: s.mode === "unclear" ? "key" : ""}),
        (s.mode ? s.mode !== "whole" : s.parts) && button(t("통째로 넣기"), async () => { await ask("/api/split", {name, key: s.key, cuts: null}); await reload(); })), make("div", {className: "parts"}, ...parts));
    }, 20);
    if (!list.length) box.append(make("p", {className: "empty", textContent: t("나눌 만한 긴 그림이 없습니다. 여백 탭에서 그림을 고르고 \"여러 컷으로 나누기\"를 누르면 직접 나눌 수도 있습니다.")}));
    act(() => lines(side))();
  }
  async function lines(side) {
    if (!chosen) { side.replaceChildren(make("p", {className: "sub", textContent: t("\"자르는 곳 고치기\"를 누르면 긴 그림이 여기에 보입니다.")})); return; }
    const s = chosen, {cuts, size: [, height]} = await get("bands", {name, key: s.key});
    const strip = Boolean(s.mode), sheet = make("div", {id: "sheet", style: "width:100%;cursor:crosshair"}, make("img", {src: strip ? url("strip", name, s.key) : url("large", name, s.key, "&raw=1"), alt: "", style: `aspect-ratio:${s.size[0]}/${height}`}));
    const paint = () => {
      sheet.querySelectorAll("button").forEach(b => b.remove());
      for (const cut of cuts) sheet.append(make("button", {className: "line", title: t("눌러서 다시 붙이기"), style: `top:${cut[0] / height * 100}%;height:${(cut[1] - cut[0]) / height * 100}%`, onclick: event => { event.stopPropagation(); cuts.splice(cuts.indexOf(cut), 1); paint(); }}));
    };
    sheet.onclick = event => { const r = sheet.getBoundingClientRect(), y = Math.round((event.clientY - r.top) / r.height * height); cuts.push([y, y]); paint(); };
    paint();
    side.replaceChildren(make("strong", {textContent: s.title || s.key}), make("div", {className: "sub", textContent: t("그림을 누르면 그 자리에서 자르고, 붉은 띠를 누르면 다시 붙습니다.")}),
      make("div", {className: "row"}, button(t("이대로 나누기"), async () => { await ask("/api/split", {name, key: s.key, cuts}); await reload(); say(t("나눴습니다.")); }, {className: "key"}),
        strip && button(t("처음대로"), async () => { await ask("/api/split", {name, key: s.key, cuts: "again"}); await reload(); })), make("div", {style: "overflow:auto;min-height:0"}, sheet));
  }

  /* ---------- pictures that look the same */
  function same() {
    const box = make("div", {className: "scroll", style: "overflow:auto;min-height:0"});
    const only = async groups => { const items = Object.fromEntries(groups.flatMap(g => g.slice(1).map(p => [p.key, "drop"]))); await ask("/api/decide", {name, items, same: true}); await reload(); say(t`${number(Object.keys(items).length)}장을 뺐습니다. 1차 고르기의 "버린 것"에서 되살릴 수 있습니다.`); };
    body.replaceChildren(make("div", {className: "row"}, make("span", {className: "sub grow", textContent: t("거의 똑같은 그림끼리 모았습니다. 표정이나 옷만 다른 그림도 여기 모이니, 둘 다 쓰려면 그대로 두세요. 맨 앞이 가장 큰 그림입니다.")}),
      twins.length ? button(t("모든 묶음에서 대표만 남기기"), () => only(twins)) : null), box);
    filled = fill(box, twins, group => make("div", {className: "group"}, make("div", {className: "parts"}, ...group.map((p, at) => make("button", {className: "pic", title: p.title, onclick: () => zoom(group.map(q => ({src: url("large", name, q.key), text: q.title})), at)},
      make("img", {src: url("small", name, p.key), loading: "lazy", alt: p.title}), make("span", {className: "tag", textContent: (at ? "" : t("대표 ")) + (p.size || []).join("×")})))),
      make("div", {className: "row"}, button(t("대표만 남기기"), () => only([group])), button(t("서로 다른 그림입니다"), async () => { await ask("/api/loosen", {name, keys: group.map(p => p.key)}); await reload(); }))), 30);
    if (!twins.length) box.append(make("p", {className: "empty", textContent: t("거의 똑같은 그림이 없습니다.")}));
  }
  draw();
  return {close: () => filled?.stop(), tick: async (state, ended) => { if (ended && state.past[0]?.artist === name && state.past[0].kind === "prepare") await reload(); }};
}
