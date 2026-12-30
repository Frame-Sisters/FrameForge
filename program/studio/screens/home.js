// The first page: every artist with the step reached, and the field for a new one.
import {language, act, ask, button, get, make, number, say, url, t} from "/screens/lib.js";
import {login, reach} from "/screens/pixiv.js";
import {search} from "/screens/booru.js";

export async function open(screen, app) {
  const cards = make("div", {className: "cards"}), panel = login(), many = make("summary"), rows = make("div"), done = make("details", {className: "box", hidden: true}, many, rows);
  const gone = make("summary"), goneRows = make("div"), picked = new Set(), removed = make("details", {className: "box", hidden: true}, gone, goneRows);
  let drawn = "";
  const address = make("input", {className: "grow", placeholder: t("유튜브 채널이나 영상, 픽시브 작가 주소"), spellcheck: false, autocomplete: "off", style: "flex:4 1 150px"});
  address.setAttribute("aria-label", t("작가 주소"));
  const name = make("input", {placeholder: t("이름 (비우면 알아서)"), maxLength: 60, spellcheck: false, style: "flex:1 1 150px;max-width:230px"});
  name.setAttribute("aria-label", t("작가 이름"));
  const amount = make("input", {type: "number", min: 1, max: 500, value: 20, style: "width:84px"});
  const youtube = make("label", {className: "sub"}, t("처음 받을 쇼츠 "), amount, t(" 편")), trial = make("label", {className: "row sub"}, make("input", {type: "checkbox"}), t("5장만 받아 보기"));
  const far = reach();
  const kind = () => /pixiv|^\d+$/.test(address.value) ? "pixiv" : /youtu|^@/.test(address.value) ? "youtube" : "";
  const look = () => { youtube.hidden = kind() !== "youtube"; trial.hidden = far.box.hidden = kind() !== "pixiv"; panel.show(kind() === "pixiv"); };
  address.oninput = look; look();
  const start = make("button", {className: "key", textContent: t("받기 시작")});
  /* Pictures that are on the PC already need no step 1. */
  const own = body => async () => { const made = await ask("/api/pick", body); if (made.name) { await ask("/api/reach", {name: made.name, step: 2}); await app.go(2, made.name); } };
  const form = make("form", {className: "box", onsubmit: act(async () => {
    start.disabled = true;
    try {
      const made = await ask("/api/new", {address: address.value, name: name.value, amount: +amount.value || 20, trial: trial.firstChild.checked, ...far.read()});
      address.value = name.value = "";
      await app.go(1, made.name);
    } finally { start.disabled = false; }
  })}, make("h2", {textContent: t("새로 시작하기")}), make("div", {className: "ways"},
    make("div", {}, make("h3", {textContent: t("주소로 받아 오기")}), make("div", {className: "row"}, address, name, start), make("div", {className: "row", style: "margin-top:8px"}, youtube, far.box, trial)),
    make("div", {}, make("h3", {textContent: t("이미 모아 둔 그림 쓰기")}), make("div", {className: "row"}, button(t("폴더째 고르기"), own({}), {type: "button", className: "key"}), button(t("그림 파일만 고르기"), own({files: true}), {type: "button"})),
      make("p", {className: "sub", style: "margin:8px 0 0", textContent: t("모으기를 건너뛰고 바로 2 다듬기로 갑니다. 원래 파일은 바꾸지 않습니다.")}))), panel.box);
  const danbooru = search(made => app.go(1, made));
  danbooru.append(make("img", {className: "mascot", src: "/screens/mascot.png", alt: "", draggable: false}));
  form.querySelector(".ways").append(danbooru);
  const tongue = make("select", {onchange: act(async () => { await ask("/api/language", {code: tongue.value}); location.reload(); })},
    ...Object.entries(language.languages).map(([code, said]) => make("option", {value: code, textContent: said, disabled: !language.ready.includes(code), selected: code === language.now, lang: code})));
  tongue.setAttribute("aria-label", "Language");
  /* The page looks by itself every few seconds; this also takes in what was put into the folders by hand. */
  const again = button(t("새로고침"), async () => { await ask("/api/reread", {}); drawn = ""; await draw(); say(t("목록을 다시 읽었습니다.")); });
  screen.append(make("div", {className: "row"}, make("div", {className: "grow"}, make("h1", {textContent: t("작가 목록")}), make("p", {className: "sub", textContent: t("작가마다 지금 어디까지 왔는지 봅니다. 이어서 하기를 누르면 하던 단계로 갑니다.")})), again, make("label", {className: "row", style: "gap:10px"}, make("span", {textContent: "🌐 Language", lang: "en"}), tongue)), form, cards, done, removed);

  async function draw() {
    const all = await get("artists"), off = await get("hidden"), key = JSON.stringify([all, off, app.state.jobs.map(j => [j.artist, j.title, j.state]), app.state.bake?.artist]);
    if (key === drawn) return;
    drawn = key;
    const list = all.filter(a => !a.done), over = all.filter(a => a.done);
    done.hidden = !over.length; many.textContent = t`마친 작업 ${number(over.length)}개`;
    rows.replaceChildren(...over.map(a => make("div", {className: "row", style: "margin-top:12px"}, make("strong", {textContent: a.name}), make("span", {className: "sub grow", textContent: t`모은 그림 ${number(a.all)}장, LoRA ${number(a.loras)}개`}),
      button(t("비교표 보기"), () => app.go(7, a.name)), button(t("다시 열기"), async () => { await ask("/api/done", {name: a.name, on: false}); drawn = ""; await draw(); }))));
    removed.hidden = !off.length; gone.textContent = t`목록에서 뺀 작가 ${number(off.length)}명`;
    goneRows.replaceChildren(...off.map(a => make("div", {className: "row", style: "margin-top:12px"}, make("strong", {textContent: a.name}), make("span", {className: "sub grow", textContent: a.all === undefined ? "" : t`모은 그림 ${number(a.all)}장, LoRA ${number(a.loras)}개`}),
      button(t("다시 열기"), async () => { await ask("/api/hide", {name: a.name, on: false}); picked.delete(a.name); drawn = ""; await draw(); say(t`${a.name}을 다시 열었습니다.`); }),
      button(t("완전히 지우기"), () => erasing([a.name]), {className: "hot"}))));
    /* Several at once. */
    const several = button(t("고른 작가 완전히 지우기"), () => erasing([...picked]), {className: "hot", disabled: !picked.size});
    [...goneRows.children].forEach((row, at) => {
      const name = off[at].name, tick = make("input", {type: "checkbox", checked: picked.has(name), onchange: () => { picked[tick.checked ? "add" : "delete"](name); several.disabled = !picked.size; }});
      tick.setAttribute("aria-label", t`${name} 고르기`); row.prepend(tick);
    });
    if (off.length > 1) goneRows.append(make("div", {className: "row", style: "margin-top:12px"}, several));
    cards.replaceChildren(...list.map(a => {
      const job = app.state.jobs.find(j => j.artist === a.name), baking = app.state.bake?.artist === a.name;
      const said = baking ? t("굽는 중") : job ? job.state === "waiting" ? t`${job.title} 차례를 기다리는 중` : t`${job.title} 하는 중` : a.fresh ? t`새 그림 ${number(a.fresh)}장` : "";
      return make("div", {className: "box card"},
        a.cover.length ? make("div", {className: "cover"}, a.cover.map(k => make("img", {src: url("small", a.name, k), alt: "", loading: "lazy"}))) : null,
        make("div", {className: "row"}, make("h2", {className: "grow", textContent: a.name, style: "margin:0"}), make("span", {className: "sub", textContent: a.source})),
        make("div", {className: "stages"}, ...[1, 2, 3, 4, 5, 6, 7].map(n => make("i", {className: n <= a.step ? "on" : ""}))),
        make("div", {}, `${a.step}. ${app.titles[a.step]} `, make("span", {className: "sub", textContent: said})),
        make("div", {className: "sub", textContent: t`모은 그림 ${number(a.all)}장, 학습에 넣을 그림 ${number(a.chosen)}장, LoRA ${number(a.loras)}개`}),
        make("div", {className: "row"}, button(t("이어서 하기"), () => app.go(a.step, a.name), {className: "key"}), make("span", {className: "grow"}),
          button(t("목록에서 빼기"), async event => {
            if (event.target.dataset.sure) { await ask("/api/hide", {name: a.name}); drawn = ""; await draw(); return say(t`${a.name}을 목록에서 뺐습니다. 그림과 기록은 그대로 있고, 작가 목록 맨 아래 "목록에서 뺀 작가"에서 다시 열 수 있습니다.`); }
            event.target.dataset.sure = 1; event.target.textContent = t("정말 빼기");
          }, {className: "plain sub", hidden: a.kind === "youtube"})));
    }), ...!all.length ? [make("p", {className: "sub", textContent: t("아직 작가가 없습니다. 위에서 주소를 넣거나 모아 둔 그림을 골라 시작하세요.")})] : []);
  }
  /* First what would go and which LoRAs with it, then once more; approved ones are asked about on their own. */
  async function erasing(names) {
    const {artists} = await ask("/api/erasing", {names}), stuck = artists.filter(a => a.busy), size = bytes => bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1)}GB` : `${Math.max(1, Math.round(bytes / 1e6))}MB`;
    const ticks = [], box = make("dialog", {className: "ask"}), foot = make("div", {className: "row"}), sum = make("p", {style: "margin:12px 0 0"});
    const ticked = () => ticks.filter(x => x.tick.checked).map(x => x.lora);
    const count = () => { sum.textContent = t`작가 ${number(artists.length)}명, 그림 ${number(artists.reduce((n, a) => n + a.pictures, 0))}장, ${size(artists.reduce((n, a) => n + a.bytes, 0) + ticked().reduce((n, l) => n + l.bytes, 0))}를 휴지통으로 보냅니다.` + (ticked().length ? " " + t`LoRA ${number(ticked().length)}개 포함.` : ""); start(); };
    const go = agreed => async event => { event.target.disabled = true; try { await ask("/api/erase", {names, loras: ticked().map(l => l.name), agreed}); } finally { box.close(); picked.clear(); drawn = ""; await draw(); } say(t("휴지통으로 보냈습니다.")); };
    const step = (said, text, work) => foot.replaceChildren(...said ? [make("div", {className: "bad", style: "width:100%", textContent: said})] : [], button(t("그만두기"), () => box.close(), {className: "key"}), button(text, work, {className: "hot", disabled: stuck.length > 0}));
    const start = () => step("", t("휴지통으로 보내기"), () => step(t("정말 지울까요? 휴지통에서 되살릴 수 있습니다."), t("정말 지우기"), event => {
      const sure = ticked().filter(l => l.approved).map(l => l.name);
      return sure.length ? step(t`승인본이 있는 LoRA입니다: ${sure.join(", ")}. 컴피에서 쓰고 있을 수 있습니다. 승인본 폴더의 파일도 함께 휴지통으로 갑니다.`, t("승인본까지 지우기"), go(true)) : go(false)(event);
    }));
    box.append(make("h1", {id: "erasetitle", textContent: t("완전히 지우기")}), ...artists.map(a => make("div", {style: "margin-top:10px"},
      make("strong", {textContent: a.name}), make("span", {className: "sub", style: "margin-left:8px", textContent: t`그림 ${number(a.pictures)}장, ${size(a.bytes)}`}),
      a.busy && make("div", {className: "bad", textContent: a.busy}),
      a.source && make("div", {className: "sub", textContent: t`고르신 원본 폴더(${a.source})는 그대로 둡니다.`}),
      ...a.loras.map(l => { const tick = make("input", {type: "checkbox", onchange: count}); ticks.push({tick, lora: l});
        return make("label", {className: "row", style: "margin-top:4px"}, tick, make("span", {textContent: `LoRA ${l.name} (${size(l.bytes)})`}), l.approved && make("span", {className: "chip warn", textContent: t("승인본")})); }))),
      sum, make("p", {className: "sub", textContent: t("체크한 LoRA만 시험 그림, 중간 저장본과 함께 지웁니다. 체크하지 않은 LoRA는 그대로 남습니다.")}), foot);
    box.setAttribute("aria-labelledby", "erasetitle"); box.onclose = () => box.remove();
    screen.append(box); count(); box.showModal();
  }
  await draw();
  let count = 0;
  return {tick: async (state, ended) => { await panel.tick(); if (ended || ++count % 4 === 0) await draw(); }};
}
