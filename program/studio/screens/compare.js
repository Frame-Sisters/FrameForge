// Step 7: the original on the left, then every saved LoRA from left to right; the approved ones go to ComfyUI.
import {act, ask, button, get, make, number, say, zoom, t} from "/screens/lib.js";
import {foot} from "/screens/app.js";

export async function open(screen, app) {
  const {name} = app, loras = await get("loras", {name});
  screen.className = "fixed";
  if (!loras.length) { screen.append(make("p", {className: "empty", textContent: t("구워 둔 LoRA가 아직 없습니다. 6단계에서 구우면 비교표가 저절로 만들어집니다.")})); foot("", t("6. 굽기로"), () => app.go(6)); return {}; }
  let lora = (loras.find(l => l.name === app.lora) || loras[0]).name, table = null, all = false, loaded = null;  // whose table is on the screen
  const place = make("div", {className: "sheet"}), pick = make("select", {onchange: act(async () => { lora = app.lora = pick.value; await load(); })}, ...loras.map(l => make("option", {value: l.name, selected: l.name === lora, textContent: `[${t(l.base)}${l.model ? ` · ${l.model}` : ""}] ` + t`${l.name} (그림 ${number(l.pictures)}장, ${number(l.steps)}번)`})));
  pick.setAttribute("aria-label", "LoRA");
  const wide = make("input", {type: "range", min: 110, max: 460, value: localStorage.wide || 190, style: "width:130px;padding:0"}); wide.setAttribute("aria-label", t("그림 크기"));
  wide.oninput = () => { localStorage.wide = wide.value; place.style.setProperty("--wide", wide.value + "px"); }; wide.oninput();
  const only = make("label", {className: "row sub"}, make("input", {type: "checkbox", onchange: event => { all = event.target.checked; draw(); }}), t("승인한 것만 보기"));
  screen.append(make("div", {className: "row"}, make("div", {className: "grow"}, make("h1", {textContent: t("7. 비교하고 승인")}), make("p", {className: "sub", style: "margin:0", textContent: t("맨 왼쪽이 원본이고 오른쪽으로 갈수록 오래 구운 것입니다. 원본은 태그가 가장 비슷한 그림이고, 아래 단추로 바꿀 수 있습니다.")})), pick, only, t("크기"), wide),
    place, make("div", {className: "row cmpacts"}, button(t("컴피 열기: XY와 배합"), async () => say((await ask("/api/comfy", {})).said), {className: "key"}), button(t("승인본 폴더 열기"), () => ask("/api/open", {name, what: "approved"})), button(t("고른 것만 남기고 나머지 버리기"), () => clear(), {className: "hot"}), button(t("이 LoRA 통째로 버리기"), () => whole(), {className: "hot"}), button(t("이 작업 마치기"), async () => { await ask("/api/done", {name, on: true}); await app.go(0); say(t`${name} 작업을 마쳤습니다. 작가 목록 맨 아래 "마친 작업"에 있습니다.`); }, {title: t("작가 목록에서 아래로 내립니다. 그림과 LoRA는 그대로 있고, 언제든 다시 열 수 있습니다.")}), make("span", {className: "sub", textContent: t("승인한 LoRA는 컴피 목록을 새로고침하면 뜹니다.")})));
  async function load() {
    const wanted = lora, now = await get("compare", {name, lora: wanted});
    if (wanted !== lora) return;  // another one was chosen while this one was on its way
    table = now; loaded = wanted; draw();
  }
  const sample = file => `/sample?lora=${encodeURIComponent(lora)}&file=${encodeURIComponent(file)}`;
  const first = (row, at) => `/original?name=${encodeURIComponent(name)}&lora=${encodeURIComponent(lora)}&row=${row}&at=${at}`;
  /* The whole LoRA; an approved one is asked about once more, since ComfyUI may be using it. */
  function whole() {
    if (loaded !== lora) return;
    const approved = table.columns.some(c => c.approved), said = make("p", {textContent: t`${lora}의 저장본과 시험 그림을 모두 휴지통으로 보냅니다.`});
    let asked = !approved;
    const go = button(t("전부 버리기"), async () => {
      if (!asked) { asked = true; said.className = "bad"; said.textContent = t("승인본이 있는 LoRA입니다. 컴피에서 쓰고 있을 수 있습니다. 승인본 폴더의 파일도 함께 휴지통으로 갑니다."); go.textContent = t("승인본까지 버리기"); return; }
      go.disabled = true;
      try { await ask("/api/discard", {name, lora, keep: [], approved}); } catch (problem) { go.disabled = false; throw problem; }
      box.close(); say(t`${lora}을 통째로 휴지통으로 보냈습니다.`); app.lora = null; await app.refresh();
    }, {className: "hot"});
    const box = make("dialog", {className: "ask"}, make("h1", {id: "wholetitle", textContent: t("이 LoRA를 버릴까요?")}), approved && make("span", {className: "chip warn", textContent: t("승인본")}), said,
      make("div", {className: "row"}, button(t("그만두기"), () => box.close(), {className: "key"}), go));
    box.setAttribute("aria-labelledby", "wholetitle"); box.onclose = () => box.remove();
    screen.append(box); box.showModal();
  }
  /* Which saved ones stay. The approved ones are ticked; nothing goes before the button in here is pressed. */
  function clear() {
    if (loaded !== lora) return;
    const saved = table.columns.filter(c => c.file), size = list => (list.reduce((sum, c) => sum + c.size, 0) / 1e9).toFixed(1), go = button("", async () => {
      const keep = left(); go.disabled = true;
      try { await ask("/api/discard", {name, lora, keep: keep.map(c => c.step)}); } catch (problem) { go.disabled = false; throw problem; }
      box.close(); say(keep.length ? t`${keep.length}개를 남기고 나머지를 휴지통으로 보냈습니다.` : t`${lora}을 통째로 휴지통으로 보냈습니다.`); await app.refresh();
    }, {className: "hot"});
    const ticks = saved.map(c => make("input", {type: "checkbox", checked: c.approved, onchange: () => count()})), left = () => saved.filter((_, n) => ticks[n].checked), said = make("p", {style: "margin:0"});
    const count = () => {
      const keep = left(), gone = saved.filter(c => !keep.includes(c));
      go.textContent = keep.length ? t`나머지 ${gone.length}개 버리기` : t("전부 버리기"); go.disabled = !gone.length;
      said.textContent = !gone.length ? t("버릴 것이 없습니다.") : keep.length ? t`${keep.length}개를 남기고 ${gone.length}개(${size(gone)}GB)와 그 시험 그림을 휴지통으로 보냅니다.` : t`고른 것이 없어 ${lora}을 시험 그림까지 통째로 휴지통으로 보냅니다(${size(gone)}GB).`;
    };
    const box = make("dialog", {className: "ask"}, make("h1", {id: "cleartitle", textContent: t("남길 것을 고르세요")}), make("p", {className: "sub", textContent: t("컴피가 쓰는 승인본 폴더의 파일은 건드리지 않습니다. 버린 것은 윈도우 휴지통에서 되살릴 수 있습니다.")}),
      make("div", {className: "stay"}, ...saved.map((c, n) => make("label", {}, ticks[n], make("span", {className: "grow", textContent: c.title + (c.passes ? ", " + t`${c.passes}바퀴` : "")}), c.approved && make("span", {className: "sub", textContent: t("승인됨")})))), said,
      make("div", {className: "row"}, button(t("그만두기"), () => box.close(), {className: "key"}), go));
    box.setAttribute("aria-labelledby", "cleartitle"); box.onclose = () => box.remove();
    screen.append(box); count(); box.showModal();
  }
  function draw() {
    const columns = table.columns.filter(c => !all || c.approved), left = place.scrollLeft, top = place.scrollTop;
    const approve = c => async () => { if (loaded !== lora) return; const {file} = await ask("/api/approve", {name, lora, step: c.step, on: !c.approved}); c.approved = !c.approved; draw(); say(c.approved ? t`${c.title}을 승인했습니다. 컴피에는 ${file.replace(".safetensors", "")}로 뜹니다.` : t`${c.title}의 승인을 거뒀습니다. 구운 LoRA는 그대로 있습니다.`); };
    const head = make("tr", {}, make("th", {}, make("strong", {textContent: t("원본")})), ...columns.map(c => make("th", {className: c.approved ? "yes" : ""}, make("strong", {textContent: c.title}), make("div", {className: "sub", textContent: c.passes ? t`${c.passes}바퀴` : c.step === "average" ? t("막판 저장본 평균") : ""}),
      c.file ? button(c.approved ? t("승인됨 ✓") : t("승인"), approve(c), {ariaPressed: String(!!c.approved), style: "margin-top:4px"}) : null)));
    const rows = table.rows.map((r, row) => {
      const list = () => [...r.originals ? [{src: first(row, r.at), text: t("원본")}] : [], ...columns.filter(c => c.pictures[row]).map(c => ({src: sample(c.pictures[row]), text: `${lora} ${c.title}` + (c.passes ? ", " + t`${c.passes}바퀴` : "")}))];
      const show = src => { const l = list(); zoom(l, Math.max(0, l.findIndex(x => x.src === src))); };
      const image = src => make("img", {src, loading: "lazy", alt: "", title: r.prompt, onclick: () => show(src)});
      const turn = step => button(step > 0 ? t("다음 원본") : t("이전"), async () => { r.at = (r.at + step + r.originals) % r.originals; draw(); await ask("/api/original", {name, lora, row, at: r.at}); }, {className: "plain sub"});
      return make("tr", {}, make("td", {}, r.originals ? [image(first(row, r.at)), r.originals > 1 && make("div", {className: "row", style: "gap:0"}, turn(-1), turn(1), make("span", {className: "sub", textContent: `${r.at + 1}/${r.originals}`}))] : make("div", {className: "sub", style: "width:var(--wide)", textContent: t("비슷한 원본이 없습니다.")})),
        ...columns.map(c => make("td", {}, c.pictures[row] ? image(sample(c.pictures[row])) : make("span", {className: "sub", textContent: t("그림 없음")}))));
    });
    place.replaceChildren(make("table", {}, make("thead", {}, head), make("tbody", {}, ...rows)));
    place.scrollLeft = left; place.scrollTop = top;
  }
  await load();
  let files = "";  // the table may not be there yet: another LoRA was chosen while the first one was on its way
  return {tick: async state => {  // a LoRA that is still being baked keeps getting new columns
    const wanted = lora;
    if (state.bake?.name !== wanted || loaded !== wanted) return;
    const now = await get("compare", {name, lora: wanted});
    if (wanted !== lora) return;
    const key = JSON.stringify(now.columns.map(c => c.pictures.length));
    if (key !== files) { files = key; table = now; draw(); }
  }};
}
