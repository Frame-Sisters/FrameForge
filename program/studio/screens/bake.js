// Step 6: train the LoRA and watch the test pictures come in.
import {act, ask, button, get, make, number, save, saved, say, time, zoom, t} from "/screens/lib.js";
import {complete} from "/screens/complete.js";
import {foot} from "/screens/app.js";

const PROMPTS = 8, AVERAGE = 120;  // seconds to load everything again for the averaged LoRA
const lap = times => times <= 10 ? 0.5 : times <= 20 ? 1 : Math.ceil(times / 20), each = laps => laps < 1 ? t("반 바퀴마다") : laps === 1 ? t("한 바퀴마다") : t`${laps}바퀴마다`;  // as in recipes.py
const STATES = {starting: t("준비하는 중입니다. 모델을 읽고 그림을 변환합니다."), ending: t("마무리하는 중입니다."), averaging: t("다 구웠습니다. 막판 저장본들을 평균 낸 LoRA를 만드는 중입니다."), paused: t("잠시 멈췄습니다. 그래픽카드 메모리를 비워 두었습니다."), asking: t("첫 시험 그림입니다. 아직 아무것도 굽지 않은 모델 그대로의 그림입니다. 색이 깨졌거나 모델이 마음에 안 들면 그만두고 다른 모델을 고르세요."), finished: t("다 구웠습니다."), stopped: t("중간에 끝냈습니다."), failed: t("오류로 멈췄습니다.")};
const ASKED = {pause: t("이번 단계가 끝나면 멈춥니다."), resume: t("다시 시작하는 중입니다."), stop: t("저장하고 끝내는 중입니다.")}, OVER = ["finished", "stopped", "failed"];
/* What a training that has not begun is busy with, see train.Trainer.state. */
const doing = ([what, done, of]) => what === "model" ? t("모델을 읽는 중입니다.") : what === "main" ? t("본 모델을 읽는 중입니다.")
  : what === "pictures" ? of ? t`학습 그림을 변환하는 중입니다 (${done}/${of}).` : t("학습 그림을 변환하는 중입니다.")
  : what === "captions" ? of ? t`캡션을 읽어 두는 중입니다 (${done}/${of}).` : t("캡션을 읽어 두는 중입니다.")
  : what === "first" ? t`굽기 전 시험 그림을 그리는 중입니다 (${of}장 중 ${done}장 완성).` : what === "ready" ? t("준비를 마쳤습니다. 곧 굽기 시작합니다.") : t("학습 프로그램을 켜는 중입니다.");
export async function open(screen, app) {
  const {name} = app, place = make("div", {className: "baking"});
  screen.append(make("div", {}, make("h1", {textContent: t("6. 굽기")}), make("p", {className: "sub", style: "margin:0", textContent: t("저장할 때마다 시험 그림이 나옵니다. 창을 닫아도 계속 굽습니다.")})), place);
  let mode = null, drawn = "", fresh = false, renew = null;

  /* ---------- what is being baked */
  function show(job) {
    const key = JSON.stringify([job.state, job.asked, job.step, job.samples.length, job.files.length, job.left, job.doing]);
    if (mode === "job" && key === drawn) return;
    mode = "job"; drawn = key;
    const p = job.plan, over = OVER.includes(job.state), log = place.querySelector("details")?.open;
    const link = file => `/sample?lora=${encodeURIComponent(p.name)}&file=${encodeURIComponent(file)}`;
    const said = job.asked ? ASKED[job.asked] : job.memory ? t("그래픽카드 메모리가 모자라 멈췄습니다. 컴피나 게임을 끄고 이어서 구우세요. 메모리를 덜 쓰는 설정으로 낮춰서 이어 갑니다.") : job.state === "starting" && job.doing ? doing(job.doing) : STATES[job.state] || t`${number(job.step)} / ${number(p.steps)}번` + (job.left != null ? t`, ${time(job.left)} 남음` : "");
    let sure = 0;
    place.replaceChildren(make("div", {className: "box run"}, make("div", {className: "row"}, make("h2", {className: "grow", textContent: t`${p.name} (그림 ${number(p.pictures)}장)`}),
      job.state === "asking" ? [button(t("이대로 굽기"), () => answer("go"), {className: "key"}), button(t("그만두기"), () => answer("stop"), {className: "hot"})] : !over && !["ending", "averaging"].includes(job.state) && [button(job.state === "paused" ? t("이어서 굽기") : t("잠시 멈춤"), () => ask("/api/command", {command: job.state === "paused" ? "resume" : "pause"}), {disabled: !!job.asked || job.state === "starting", className: job.state === "paused" ? "key" : ""}),
        button(t("여기서 끝내기"), async event => { if (Date.now() - sure > 5000) { sure = Date.now(); event.target.textContent = t("정말 끝내기"); return; } await ask("/api/command", {command: "stop"}); }, {disabled: !!job.asked, className: "hot"})],
      button(t("폴더 열기"), () => ask("/api/open", {name, what: "lora", lora: p.name})), job.resume != null && button(job.resume ? t`${number(job.resume)}번부터 이어서 굽기` : t("처음부터 다시 굽기"), () => again(p.name, job.memory), {className: "key"}), over && button(t("새로 굽기"), () => { fresh = true; return form(); }, {className: job.resume != null ? "" : "key"})),
      make("div", {className: job.state === "failed" ? "said bad" : "said", textContent: said}), !over && job.state !== "asking" && make("progress", job.state === "starting" ? job.doing?.[2] ? {max: job.doing[2], value: job.doing[1]} : {} : {max: p.steps, value: job.state === "averaging" ? p.steps : job.step}), job.model && make("div", {className: "sub", textContent: t`모델: ${job.model}`}), p.out?.length > 0 && make("div", {className: "sub", textContent: t`캡션에서 빼고 이름에 맡긴 생김새: ${p.out.join(", ")}`}),
      make("div", {className: "sub", textContent: job.state === "asking" ? t("그만두면 이 이름으로 처음부터 다시 구울 수 있습니다. 누르실 때까지 기다립니다.") : job.files.length ? t`저장된 LoRA ${job.files.filter(f => f.step).length || job.files.length}개. 저장본끼리 비교하고 승인하는 것은 다음 단계에서 합니다.` : over ? "" : p.lap ? t`${each(p.lap)}(그림 ${number(p.every)}번) LoRA를 저장하고 시험 그림도 그립니다. 모두 ${p.at.length}개입니다.` : t`${number(p.every)}번마다 LoRA를 저장하고 시험 그림도 그립니다.`}),
      make("details", {open: log || job.state === "failed"}, make("summary", {className: "sub", textContent: t("자세한 기록")}), make("pre", {textContent: job.log.join("\n")}))),
      job.state === "asking" ? make("div", {}, ...job.samples.flatMap(s => s.pictures).map(f => make("img", {className: "look", src: link(f), alt: t("시험 그림"), onclick: () => zoom([{src: link(f), text: t("굽기 전")}])}))) : make("div", {className: "steps"}, ...[...job.samples].reverse().map(s => make("div", {className: "shot"}, make("div", {}, make("strong", {textContent: s.step === null ? t("막판 평균") : s.step ? t`${number(s.step)}번` : t("굽기 전")}), make("div", {className: "sub", textContent: s.step ? t`${+(s.step / p.pictures).toFixed(1)}바퀴` : ""})),
        make("div", {className: "pics"}, ...s.pictures.map((f, at) => make("img", {src: link(f), loading: "lazy", alt: t("시험 그림"), onclick: () => zoom(s.pictures.map(x => ({src: link(x), text: s.step === null ? t("막판 평균") : s.step ? t`${number(s.step)}번, ${+(s.step / p.pictures).toFixed(1)}바퀴` : t("굽기 전")})), at)})))))));
    foot(over || job.state === "asking" ? "" : t("다 구울 때까지 기다리지 않아도 됩니다."), t("다음: 비교하고 승인"), () => app.go(7), !job.samples.length);
  }

  const answer = async command => { await ask("/api/command", {command}); mode = null; await tick(app.state); };
  const again = async (lora, light) => { await ask("/api/again", {lora, light}); fresh = false; mode = null; await tick(app.state); };

  /* ---------- a new one */
  async function form() {
    mode = "form";
    place.replaceChildren(make("p", {className: "sub", textContent: t("학습 폴더를 살펴보는 중입니다.")}));
    await saved();
    const [about, listed] = await Promise.all([get("form", {name}), get("checkpoints", {name})]), n = about.count, typed = about.typed, files = {...typed.files};
    const first = about.bases[typed.base] ? typed.base : about.base, kind = typed.kind || about.kind;
    let found = listed, busy = null, told = "";
    const now = () => about.bases[value("base")], best = () => now().recipes[value("kind")];
    const lora = make("input", {value: typed.lora || about.bases[first].name, maxLength: 60, spellcheck: false}), times_ = make("input", {type: "number", min: 1, max: 200, style: "width:84px"});
    times_.setAttribute("aria-label", t("한 장당 번 수"));
    const radio = (group, list, chosen) => list.map(([value, text, extra]) => make("label", {}, make("input", {type: "radio", name: group, value, checked: value === chosen}), text, extra || ""));
    const kinds = make("div", {className: "choice"}, ...radio("kind", [["style", t("그림체")], ["character", t("캐릭터")]], kind)), advice = make("div", {className: "sub", style: "margin-top:6px"});
    const strength = make("div", {className: "choice"}, ...radio("strength", [["soft", t("약하게")], ["normal", t("보통")], ["strong", t("강하게")]], about.bases[first].recipes[kind].strength));
    const total = make("div", {className: "sub", style: "margin-top:6px"}), prompts = make("div", {style: "display:grid;gap:7px"});
    /* A box either follows the recommendation of its place or keeps what the person has written in it. */
    const DEFAULT = [0, 1, 2], have = new Set(about.have);
    const recommended = row => row.spot == null ? undefined : about.advised[value("kind")][row.spot];
    const missing = text => text.replace(/\\([()])/g, "$1").split(",").map(tag => tag.trim()).filter(tag => {
      const costume = tag.match(/^(.+?) \(.+\)$/);
      return !have.has(tag) && (about.without.includes(tag) || costume && have.has(costume[1]));
    });
    const settleBox = row => {
      if (row.auto) row.area.value = recommended(row) ?? "";
      row.hidden = row.auto && recommended(row) === undefined;
      row.back.hidden = row.auto || recommended(row) === undefined || row.area.value.trim() === recommended(row);
      const gone = missing(row.area.value);
      row.warning.hidden = !gone.length; row.warning.textContent = gone.length ? t`학습 그림에 없는 의상 태그입니다: ${gone.join(", ")}` : "";
    };
    const box = entry => {
      const auto = typeof entry === "number", area = make("textarea", {rows: 3, spellcheck: false, placeholder: t("그려 보고 싶은 태그를 적으세요."), value: auto ? "" : Array.isArray(entry) ? entry[1] : entry});
      const warning = make("div", {className: "bad sub"}), own = button(t("이 칸만 새 추천으로"), () => { row.auto = true; settleBox(row); changed(); });
      const row = make("div", {}, make("div", {className: "row", style: "align-items:start;flex-wrap:nowrap"}, complete(area, name), button(t("빼기"), () => { row.remove(); changed(); }, {title: t("이 시험 그림을 뺍니다.")})), own, warning);
      Object.assign(row, {examBox: true, area, warning, back: own, auto, spot: auto ? entry : Array.isArray(entry) ? entry[0] : null});
      area.oninput = () => { row.auto = false; settleBox(row); };
      return row;
    };
    const rows = () => [...prompts.children].filter(row => row.examBox);
    const another = button(t("시험 그림 추가"), () => { const row = box(""); another.before(row); settleBox(row); row.area.focus(); changed(); });
    const write = list => { prompts.replaceChildren(...list.slice(0, PROMPTS).map(box), another); };
    const state = () => rows().map(row => row.auto ? row.spot : row.spot == null ? row.area.value : [row.spot, row.area.value]);
    const fill = () => rows().forEach(settleBox);
    const pick = (group, value) => { place.querySelector(`input[name=${group}][value="${value}"]`).checked = true; };
    const value = group => place.querySelector(`input[name=${group}]:checked`).value, times = () => Math.min(200, Math.max(1, Math.round(+times_.value) || 1));
    const texts = () => rows().filter(row => !row.hidden).map(row => row.area.value.trim()).filter(Boolean), untouched = () => same(state(), DEFAULT);
    const count = () => {
      const steps = Math.max(10, n * times()), saves = Math.ceil(times() / lap(times())), drawn = texts().length;
      total.textContent = t`그림 ${number(n)}장 × ${times()}번 = 전체 ${number(steps)}번. ` + (now().seconds ? t`RTX 5080으로 약 ${time(steps * now().seconds + (drawn && drawn * (saves + 2) * now().picture + AVERAGE))} 걸립니다. ` : "") + t`${each(lap(times()))} 저장하면서 시험 그림도 그립니다. 저장본은 모두 ${saves}개입니다. 한 바퀴는 모든 그림을 한 번씩 보는 것입니다. 파일은 모두 약 ${((saves + 2) * now().mb / 1000).toFixed(1)}GB입니다.`;
      const {passes, few, many} = best();
      back.disabled = !byHand().passes && !byHand().strength && untouched();
      advice.textContent = [value("kind") === "style" ? t`그림체를 배우게 합니다. 그림 ${number(n)}장이면 한 장당 ${passes}번을 추천합니다.` : t`캐릭터의 생김새를 배우게 합니다. 그림 ${number(n)}장이면 한 장당 ${passes}번을 추천합니다.`,
        n < few ? t`그림이 ${few}장보다 적어 덜 배거나 그림을 베낄 수 있습니다.` : many && n > many ? t`캐릭터는 ${few}장에서 ${many}장이면 됩니다. 잘 나온 것만 남기면 더 좋습니다.` : ""].join(" ");
      another.hidden = rows().length >= PROMPTS;
    };
    /* The recommended values are filled in; whatever is changed by hand afterwards stays. */
    const advise = () => { const {passes, strength} = best(); times_.value = passes; pick("strength", strength); };
    kinds.onchange = () => { advise(); fill(); looks.hidden = value("kind") !== "character"; changed(); };
    /* The looks of a character: what is ticked is left out of the captions, so that the name stands for it. */
    const ticks = about.looks.map(([tag, count, usual]) => ({tag, usual, tick: make("input", {type: "checkbox", checked: typed.out ? typed.out.includes(tag) : usual}), count}));
    const out = () => ticks.filter(l => l.tick.checked).map(l => l.tag), usual = () => ticks.every(l => l.tick.checked === l.usual);
    let asked = 0, coming = null;
    const looks = make("div", {className: "field", hidden: kind !== "character"}, make("span", {textContent: t("이름에 맡길 생김새")}), make("div", {},
      make("div", {className: "choice"}, ...ticks.map(l => make("label", {}, l.tick, l.tag, make("span", {className: "sub", style: "margin-left:6px", textContent: t`${number(l.count)}장`})))), !ticks.length && make("div", {className: "sub", textContent: t("태그에서 생김새를 찾지 못했습니다.")}),
      make("div", {className: "sub", style: "margin-top:6px", textContent: t("켜 둔 태그는 이번에 굽는 캡션에서만 빼서, 이름만 적어도 그 생김새가 나오도록 가르칩니다. 원래 캡션 파일은 그대로입니다. 바꿔 입힐 옷과 자세, 배경 태그는 빼지 않습니다.")})));
    looks.onchange = act(async () => {
      const mine = ++asked;
      keep();
      const list = await (coming = get("advice", {name, out: out().join(",")}));
      if (mine !== asked) return;
      about.advised.character = list; fill(); changed();
    });
    /* Everything typed here is kept for this work at once. What equals the recommended value is kept as none, so that it follows the number of pictures. */
    const same = (a, b) => JSON.stringify(a) === JSON.stringify(b), byHand = () => ({passes: times() === best().passes ? null : times(), strength: value("strength") === best().strength ? null : value("strength")});
    const all = () => ({base: value("base"), kind: value("kind"), ...byHand(), lora: lora.value.trim() === now().name ? null : lora.value.trim() || null, card: value("card") === String(about.card) ? null : +value("card"), look: look.checked, boxes: untouched() ? null : state(), out: usual() ? null : out(), files});
    let kept = "";
    const keep = () => { const body = all(), key = JSON.stringify(body); if (key !== kept) { kept = key; save("/api/typed", {name, ...body}).catch(() => { kept = ""; }); } };
    const changed = () => { undo.remove(); count(); keep(); };
    /* A change of many values at once, with a button beside it that takes it back. */
    let before = null;
    function replace(work, beside) {
      const was = {passes: times_.value, strength: value("strength"), boxes: state()};
      work(); changed(); before = was; beside.after(undo);
    }
    const undo = button(t("방금 바꾼 것 취소"), () => { times_.value = before.passes; pick("strength", before.strength); write(before.boxes); fill(); changed(); });
    const back = button(t("추천값으로 되돌리기"), () => replace(() => { advise(); write(DEFAULT); fill(); }, back), {title: t("학습량, 세기, 시험 그림 태그를 추천값으로 되돌립니다.")});
    /* Test prompts under a name, to use them for another work. */
    let sets = about.sets, sure = null;
    const shelf = make("select"), title = make("input", {placeholder: t("태그 묶음 이름"), maxLength: 60, spellcheck: false, style: "width:170px"});
    shelf.setAttribute("aria-label", t("저장한 태그")); title.setAttribute("aria-label", t("태그 묶음 이름"));
    /* The second press within five seconds does it. */
    let later = 0, calm = () => {};  // calm puts the usual text back on the button that was asking
    const twice = (target, text, plain, about) => { const asked = `${text}\n${about}`; clearTimeout(later); calm(); calm = () => {}; if (sure === asked) { sure = null; return true; } sure = asked; target.textContent = text; calm = () => { target.textContent = plain; }; later = setTimeout(() => { calm(); calm = () => {}; if (sure === asked) sure = null; }, 5000); return false; };
    const shelve = chosen => {
      shelf.replaceChildren(make("option", {value: "", textContent: Object.keys(sets).length ? t("저장한 태그 불러오기") : t("저장한 태그 없음")}), ...Object.keys(sets).map(s => make("option", {value: s, textContent: s, selected: s === chosen})));
      shelf.disabled = !Object.keys(sets).length; drop.hidden = !shelf.value;
    };
    const drop = button(t("지우기"), async () => { if (!twice(drop, t("정말 지우기"), t("지우기"), shelf.value)) return; const gone = shelf.value; sets = (await ask("/api/promptset", {title: gone, drop: true})).sets; shelve(); say(t`'${gone}' 태그 묶음을 지웠습니다. 위에 적힌 태그는 그대로입니다.`); });
    const store = button(t("지금 태그 저장"), async () => {
      const wanted = title.value.trim();
      if (wanted in sets && !same(sets[wanted], texts()) && !twice(store, t("덮어쓰기"), t("지금 태그 저장"), wanted)) return;
      sets = (await ask("/api/promptset", {title: wanted, prompts: texts()})).sets; title.value = ""; shelve(wanted); store.textContent = t("지금 태그 저장"); say(t`'${wanted}' 이름으로 저장했습니다. 다른 작품에서도 불러올 수 있습니다.`);
    });
    shelf.onchange = () => { drop.hidden = !shelf.value; if (shelf.value) replace(() => { write(sets[shelf.value].map((text, at) => at < DEFAULT.length ? [at, text] : text)); fill(); }, drop); };
    shelve();
    const bases = make("div", {className: "choice"}, ...radio("base", Object.entries(about.bases).map(([key, b]) => [key, t(b.label)]), first)), model = make("div"), room = make("span");
    const fetch_ = async () => { delete files[value("base")]; keep(); await ask("/api/model", {name, base: value("base"), what: "fetch"}); say(t("모델 받기를 순번표에 올렸습니다. 다 받으면 여기서 구울 수 있습니다.")); };
    renew = async () => { await saved(); [about.bases, found] = await Promise.all([get("form", {name}).then(f => f.bases), get("checkpoints", {name})]); settle(); };
    /* Bakes on this file from now on, under the base it comes from. */
    async function use(file, base) {
      await ask("/api/model", {name, base, what: "use", path: file.path});
      files[base] = file.path; keep();
      if (value("base") !== base) { pick("base", base); bases.onchange(); }
      await renew();
    }
    /* The close look at one file: the whole of it is read once, and Civitai is asked. Without a path the person picks a file. */
    async function examine(path) {
      busy = path || "?"; told = ""; settle();
      try {
        const file = await ask("/api/checkpoint", {path});
        if (!file.path) return;
        const before = value("base");
        told = file.path;
        found = [...found.filter(f => f.path !== file.path), file];
        if (!file.problem && file.base) await use(file, file.base);
        if (!file.problem && file.base && file.base !== before) say(t`${t(about.bases[file.base].label)} 계열이라 베이스 모델도 바꿨습니다.`);
      } finally { busy = null; settle(); }
    }
    /* What the look has shown about one file, and the way to correct it. */
    function verdict(file) {
      const label = file.base && t(about.bases[file.base].label);
      const says = file.problem ? `${file.name}: ${file.problem}` : file.how === "original" ? t`${label} 원본입니다.` : file.how === "you" ? t`직접 고르신 대로 ${label} 계열로 굽습니다.` + (file.civitai ? " " + t`시빗 이름은 ${file.civitai}입니다.` : "")
        : file.how === "civitai" ? t`시빗에서 찾았습니다: ${file.civitai}, ${label} 계열입니다.`
        : (file.civitai ? t`시빗 이름은 ${file.civitai}인데 계열은 안 적혀 있습니다.` : file.offline ? t("시빗이 대답하지 않아 원본들과 비교했습니다.") : t("시빗에 없는 파일이라 원본들과 비교했습니다.")) + " " + (label ? t`${label}에 가장 가깝습니다.` : t("어느 계열인지 가려지지 않으니 직접 골라 주세요."));
      const change = make("select", {onchange: act(async () => change.value && use(file, change.value))}, !file.base && make("option", {value: "", textContent: t("계열 고르기")}),
        ...Object.keys(about.bases).filter(key => key !== "anima").map(key => make("option", {value: key, textContent: t(about.bases[key].label), selected: key === file.base})));
      change.setAttribute("aria-label", t("계열"));
      return make("div", {className: "note", style: "margin-top:8px"}, make("div", {className: file.problem ? "bad" : "", textContent: file.problem ? says : `${file.name}: ${says}`}), file.doubt && make("div", {className: "bad", textContent: file.doubt}),
        !file.problem && file.how !== "original" && make("div", {className: "row sub", style: "margin-top:6px"}, file.base ? t("계열이 틀렸으면 바꾸세요.") : "", change));
    }
    /* The checkpoints on this computer that belong to the chosen base, or to none for sure. */
    function models(b) {
      const base = value("base"), here = found.filter(f => !f.base || f.base === base).sort((a, z) => z.original - a.original || !!a.problem - !!z.problem), others = found.length - here.length, using = found.find(f => f.path === b.file);
      const row = f => make("label", {title: f.path}, make("input", {type: "radio", name: "checkpoint", checked: f.path === (busy || b.file), disabled: !!busy || !!f.problem, onchange: act(() => examine(f.path))}), make("strong", {textContent: f.name}),
        make("span", {className: "sub", textContent: `${(f.size / 1e9).toFixed(1)}GB`}), f.problem ? make("span", {className: "bad", textContent: f.problem}) : make("span", {className: "chip", textContent: f.original ? t("두루 꽂기 좋음") : t("이 체크포인트 전용")}),
        !f.problem && !f.base && make("span", {className: "chip warn", textContent: t("계열 모름")}));
      const shown = found.find(f => f.path === told) || using?.checked && using;
      return [make("div", {className: "models"}, ...here.map(row)), !here.length && make("div", {className: "sub", textContent: t("컴피 폴더에서 이 계열의 체크포인트를 찾지 못했습니다. 원본을 받거나 갖고 계신 파일을 고르세요.")}),
        busy ? make("div", {style: "margin-top:8px"}, make("div", {className: "sub", textContent: t("파일을 끝까지 읽어 보고 시빗에 이름을 물어보는 중입니다. 처음 한 번만 몇 초에서 1분쯤 걸립니다.")}), make("progress")) : shown && verdict(shown),
        make("div", {className: "row sub", style: "margin-top:8px"}, button(t("내 파일 고르기"), () => examine(), {disabled: !!busy}), using && !using.checked && !using.original && !using.problem && button(t("지금 파일 검사"), () => examine(using.path), {disabled: !!busy}), !here.some(f => f.original) && button(t("원본 받기 (7GB)"), fetch_, {className: here.length ? "" : "key"}),
          others > 0 && t`다른 계열 체크포인트 ${others}개는 위에서 그 모델을 누르면 나옵니다.`),
        make("div", {className: "sub", style: "margin-top:6px", textContent: t("원본에 구운 LoRA는 같은 계열에 두루 꽂을 수 있습니다. 다른 체크포인트에 구우면 그 체크포인트에서 가장 잘 나옵니다.")})];
    }
    const cards = make("div", {className: "choice"}, ...radio("card", [["8", "8GB"], ["12", "12GB"], ["16", t("16GB 이상")]], String(typed.card || about.card)));
    /* What depends on the base model: its file, whether it can start, and how much memory it needs. */
    function settle() {
      const b = now(), anima = value("base") === "anima", lacks = [...about.missing, ...b.missing], ready = anima ? !b.missing.length : b.file;
      model.replaceChildren(...(anima ? [make("div", {className: "sub", style: "margin-top:8px", textContent: t("Anima 베이스 1.0으로 굽습니다.")})] : models(b)).filter(Boolean));
      start.disabled = !n || !!busy || !!found.find(f => f.path === b.file)?.problem || !anima && found.some(f => f.path === told && !f.base && !f.problem) || about.missing.length > 0 || !ready;
      const lack = make("div", {className: "note", textContent: t`아직 준비되지 않았습니다: ${lacks.join(", ")}. train_setup.bat을 한 번 실행하면 설치됩니다.`});
      warned.replaceChildren(...lacks.length ? [lack] : []); warned.hidden = !lacks.length;
      memory();
    }
    function memory() {
      const b = now(), needs = b.needs[b.cards[value("card")]], low = about.free != null && about.free < needs;
      room.className = low ? "bad" : "sub";
      room.textContent = about.free == null ? "" : t`그래픽카드 메모리 ${(about.free / 1024).toFixed(1)}GB 비어 있음` + (low ? t(". 모자라면 컴피나 게임을 끌 때까지 줄에서 기다립니다.") : "");
    }
    const look = make("input", {type: "checkbox", checked: typed.look !== false});
    const warned = make("div", {hidden: true});
    let named = about.bases[first].name;
    bases.onchange = () => { if (!busy) told = ""; if (lora.value === named) lora.value = now().name; named = now().name; advise(); settle(); changed(); };
    cards.onchange = memory;
    const start = button(t("굽기 시작"), async () => {
      start.disabled = true;
      try { await coming; await null; await ask("/api/bake", {name, out: value("kind") === "character" ? out() : [], lora: lora.value, kind: value("kind"), base: value("base"), card: +value("card"), strength: value("strength"), passes: times(), prompts: texts(), look: look.checked, file: value("base") === "anima" ? null : now().file}); fresh = false; mode = null; say(t("굽기를 순번표에 올렸습니다.")); await tick(app.state); } finally { start.disabled = false; }
    }, {className: "key", disabled: true});
    const group = (...fields) => make("div", {className: "box"}, ...fields);
    place.replaceChildren(warned,
      ...about.unfinished.map(u => make("div", {className: "note row"}, make("span", {className: "grow", textContent: t`${u.name}: ${number(u.steps)}번 중 ${number(u.step)}번까지 굽다 만 LoRA입니다.`}),
        button(t("이어서 굽기"), () => again(u.name, false)))),
      make("div", {className: "groups"}, make("div", {}, group(
        make("div", {className: "field"}, make("span", {textContent: t("학습할 그림")}), make("div", {}, make("div", {textContent: n ? t`최종 선별을 마친 그림 ${number(n)}장` : t("학습에 넣을 그림이 없습니다. 최종 선별을 먼저 해 주세요.")}), make("div", {className: "parts", style: "margin-top:8px"}, ...about.examples.slice(0, 10).map(p => make("img", {src: "/example?path=" + encodeURIComponent(p), alt: "", style: "height:92px;border-radius:6px"}))))),
        make("div", {className: "field"}, make("span", {textContent: t("베이스 모델")}), make("div", {}, bases, model))), group(
        make("div", {className: "field"}, make("span", {textContent: t("LoRA 이름")}), lora),
        make("div", {className: "field"}, make("span", {textContent: t("배울 것")}), make("div", {}, kinds, advice)), looks,
        make("div", {className: "field"}, make("span", {textContent: t("학습량")}), make("div", {}, make("div", {className: "row"}, t("한 장당 "), times_, t(" 번")), total)),
        make("div", {className: "field"}, make("span", {textContent: t("세기")}), make("div", {}, strength, make("div", {className: "sub", style: "margin-top:6px", textContent: t("그림체가 덜 배면 강하게, 그림이 망가지거나 다 비슷해지면 약하게 다시 구우세요.")}))))), make("div", {}, group(
        make("div", {className: "field"}, make("span", {textContent: t("시험 그림")}), make("div", {}, prompts, make("div", {className: "row", style: "margin-top:8px"}, title, store, make("span", {className: "grow"}), shelf, drop), make("div", {className: "sub", style: "margin-top:6px", textContent: t("굽는 동안 이 태그로 같은 그림을 되풀이해 그려, 그림체가 배는 정도를 보여 줍니다.")}), make("label", {className: "row", style: "margin-top:10px"}, look, t("첫 그림을 보고 시작하기")), make("div", {className: "sub", textContent: t("굽기 전에 한 장을 먼저 그려 보여 드리고, 누르실 때까지 기다립니다. 바로 자리를 비우실 거면 끄세요.")})))), group(
        make("div", {className: "field"}, make("span", {textContent: t("그래픽카드")}), make("div", {}, cards, make("div", {className: "sub", style: "margin-top:6px", textContent: (about.memory ? t`이 컴퓨터는 ${Math.round(about.memory / 1024)}GB라 알아서 골랐습니다. ` : "") + t("작은 카드는 시간을 더 들여 메모리를 아끼고, 시험 그림을 작게 그립니다.")}))),
        make("div", {className: "field"}, make("span"), make("div", {}, make("div", {className: "row"}, start, back, room), make("div", {className: "sub", style: "margin-top:6px", textContent: t("여기 적은 것은 이 작품에 바로 저장되어, 나갔다 오거나 프로그램을 껐다 켜도 남습니다.")})))))));
    write(typed.boxes ?? DEFAULT); fill();
    advise(); settle();
    if (typed.passes) times_.value = typed.passes;
    if (typed.strength && place.querySelector(`input[name=strength][value="${typed.strength}"]`)) pick("strength", typed.strength);
    kept = JSON.stringify(all()); place.oninput = event => { if (event.target !== title && event.target !== shelf) changed(); }; count();
    foot(about.loras.length ? t`구워 둔 LoRA ${about.loras.length}개는 다음 단계에서 봅니다.` : "", t("다음: 비교하고 승인"), () => app.go(7), !about.loras.length);
  }
  async function tick(state, ended) {
    const waiting = state.jobs.find(j => j.artist === name && j.kind === "bake");
    if (waiting) {
      mode = "waiting";
      place.replaceChildren(make("div", {className: "box"}, make("h2", {textContent: waiting.title}), make("p", {textContent: waiting.note || t("차례를 기다리는 중입니다.")}), make("progress"), make("div", {className: "row", style: "margin-top:10px"},
        waiting.held && button(t("그냥 시작"), () => ask("/api/job", {number: waiting.number, what: "force"})), button(t("줄에서 빼기"), () => ask("/api/job", {number: waiting.number, what: "stop"})))));
      return foot(t("이 창을 닫으면 기다리던 굽기는 줄에서 빠집니다."), t("다음: 비교하고 승인"), () => app.go(7), true);
    }
    if (mode === "form" && ended) await renew?.();
    if (mode === "form" && (fresh || !state.bake || state.bake.artist !== name)) return;
    const job = await ask("/api/bake");
    if (job && job.artist === name && !fresh) show(job); else if (mode !== "form") await form();
  }
  return {tick};
}
