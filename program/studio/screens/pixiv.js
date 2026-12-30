// Everything about the login at pixiv; shown wherever pictures from there are asked for.
import {act, ask, button, get, make, t} from "/screens/lib.js";

/* How far back to fetch. Old drawings in an older style spoil the training. */
export function reach(now = {}) {
  const kind = now?.recent ? "recent" : now?.since ? "since" : "all", name = `reach${Math.random()}`;
  const number = (value, low, high, label) => { const e = make("input", {type: "number", min: low, max: high, value, style: "width:84px;padding:1px 6px"}); e.setAttribute("aria-label", label); e.onfocus = () => { e.closest("label").querySelector("[type=radio]").checked = true; }; return e; };
  const year = new Date().getFullYear(), recent = number(now?.recent || 300, 1, 100000, t("받을 장수")), since = number(now?.since || year - 2, 2007, year, t("받을 해"));
  const option = (value, ...inside) => make("label", {}, make("input", {type: "radio", name, value, checked: value === kind}), ...inside);
  const box = make("div", {className: "choice"}, option("all", t("전부")), option("recent", t("최근 "), recent, t(" 장만")), option("since", since, t(" 년 이후만")));
  return {box, read: () => { const chosen = box.querySelector(":checked").value; return {reach: chosen, number: chosen === "recent" ? +recent.value || 300 : +since.value || year}; }};
}

export function login() {
  const box = make("div", {className: "note", hidden: true, style: "margin-top:12px"});
  let wanted = false, drawn = "", state = null;
  const tell = what => () => ask("/api/pixiv", {what}).then(tick);
  function draw() {
    const {login} = state, waiting = ["opening", "waiting", "checking"].includes(login.state);
    const parts = [];
    if (!state.installed || state.setting || state.problem) parts.push(make("p", {className: state.problem ? "bad" : "", textContent: state.setting ? t("받기 프로그램(gallery-dl)을 설치하는 중입니다. 1분쯤 걸립니다.") : state.problem || t("픽시브에서 받으려면 받기 프로그램(gallery-dl)이 필요합니다.")}),
      state.setting ? make("progress") : button(t("설치"), tell("install"), {type: "button", className: "key"}));
    else if (waiting) {
      const pasted = make("input", {placeholder: t("여기에 주소 붙여 넣기"), autocomplete: "off", spellcheck: false, className: "grow"});
      pasted.oninput = act(async () => { const text = pasted.value; if (text.trim()) { pasted.value = ""; await ask("/api/code", {text}); await tick(); } });
      parts.push(make("p", {}, make("strong", {textContent: {opening: t("로그인 페이지를 여는 중입니다."), waiting: t("브라우저에 열린 픽시브 페이지에서 로그인해 주세요."), checking: t("로그인을 확인하는 중입니다.")}[login.state]})),
        make("p", {className: "sub", textContent: t("로그인한 뒤 브라우저가 FrameForge(또는 Python)를 열겠냐고 물으면 \"열기\"를 누르면 끝납니다.")}),
        make("div", {className: "row"}, button(t("로그인 페이지 다시 열기"), tell("login"), {type: "button"}), button(t("취소"), tell("cancel"), {type: "button"})),
        make("details", {style: "margin-top:8px", open: !login.by_itself}, make("summary", {className: "sub", textContent: t("열겠냐고 묻지 않거나 넘어가지 않을 때")}),
          make("ol", {}, ...[t("\"로그인 페이지 다시 열기\"를 누르고, 로그인하기 전에 F12를 눌러 \"네트워크\" 탭을 엽니다."), t("로그인한 뒤 목록 맨 아래 callback?state= 줄을 우클릭해 URL을 복사합니다."), t("30초 안에 아래 칸에 붙여 넣습니다.")].map(t => make("li", {textContent: t}))), pasted));
    } else if (!state.logged_in) parts.push(make("p", {className: login.state === "failed" ? "bad" : "", textContent: login.state === "failed" ? login.error : t("처음 한 번만 픽시브에 로그인해 주세요.")}),
      button(t("픽시브 로그인"), tell("login"), {type: "button", className: "key"}));
    else {
      const folder = make("input", {value: state.folder, spellcheck: false, className: "grow"});
      parts.push(make("p", {textContent: t("픽시브에 로그인돼 있습니다. 작가 주소를 넣고 받기 시작을 누르면 됩니다. 계정이 막히지 않게 한 장마다 2~4초씩 쉽니다.")}),
        make("details", {}, make("summary", {className: "sub", textContent: t("픽시브 설정")}), make("div", {className: "row", style: "margin-top:8px"}, t("새 작가를 저장할 곳"), folder,
          button(t("바꾸기"), () => ask("/api/pixiv", {what: "move", folder: folder.value}).then(tick), {type: "button"}), button(t("다시 로그인"), tell("login"), {type: "button"}), button(t("받기 프로그램 새로 설치"), tell("install"), {type: "button"}))));
    }
    box.replaceChildren(...parts);
  }
  async function tick() {
    if (!wanted) return;
    state = await get("pixiv");
    const key = JSON.stringify([state.installed, state.setting, state.problem, state.logged_in, state.login, state.folder]);
    if (key !== drawn) { drawn = key; draw(); }
    box.hidden = false;
  }
  return {box, tick, show: on => { if (on !== wanted) { wanted = on; box.hidden = true; if (on) act(tick)(); } }, ready: () => state?.logged_in};
}
