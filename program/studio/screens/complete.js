// Suggestions for the tag under the cursor of a text box with tags between commas, as ComfyUI's autocomplete does.
import {get, make, number, t} from "/screens/lib.js";

/* The tag around `at`: where it starts and ends, without the comma. */
function around(text, at) {
  const start = Math.max(text.lastIndexOf(",", at - 1), text.lastIndexOf("\n", at - 1)) + 1;
  const after = text.slice(at).search(/[,\n]/);
  return [start, after < 0 ? text.length : at + after];
}

/* The box with its list under it. `name` is the work, whose training tags come first. */
export function complete(area, name) {
  const list = make("div", {className: "drop tags", hidden: true, role: "listbox"});
  let found = [], at = 0, asked = 0, timer = 0, own = false;
  const close = () => { clearTimeout(timer); asked++; found = []; list.hidden = true; };
  const mark = () => { [...list.children].forEach((e, n) => e.setAttribute("aria-selected", n === at)); list.children[at]?.scrollIntoView({block: "nearest"}); };
  function take(entry) {
    const text = area.value, [start, end] = around(text, area.selectionStart);
    const lead = text.slice(start, end).match(/^\s*/)[0] || (start && text[start - 1] === "," ? " " : "");
    const comma = text[end] === ",";
    const put = lead + entry.tag + (comma ? "" : ", ");
    close(); area.focus(); area.setSelectionRange(start, end);
    own = true;
    if (!document.execCommand("insertText", false, put)) { area.setRangeText(put, start, end, "end"); area.dispatchEvent(new Event("input", {bubbles: true})); }   // Ctrl+Z takes it back
    own = false;
    if (comma) { const next = area.selectionStart + (area.value[area.selectionStart + 1] === " " ? 2 : 1); area.setSelectionRange(next, next); }
  }
  async function look() {
    const cursor = area.selectionStart, [start] = around(area.value, cursor), typed = area.value.slice(start, cursor).trim(), mine = ++asked;
    if (!typed || cursor !== area.selectionEnd) return close();
    let answer;
    try { answer = await get("tagwords", {name, text: typed}); } catch { return close(); }
    if (mine !== asked || document.activeElement !== area) return;
    found = answer; at = 0;
    list.replaceChildren(...found.map(entry => make("button", {type: "button", role: "option", tabIndex: -1, onmousedown: event => event.preventDefault(), onclick: () => take(entry)},
      make("span", {className: `grow ${entry.kind}`, textContent: entry.tag}), entry.learnt ? make("span", {className: "learnt", textContent: t`학습 ${number(entry.learnt)}장`}) : "",
      make("span", {className: "sub", textContent: entry.count ? number(entry.count) : ""}))));
    list.hidden = !found.length; mark();
  }
  area.addEventListener("input", () => { if (own) return; clearTimeout(timer); found = []; timer = setTimeout(look, 90); });
  area.addEventListener("click", close);
  area.addEventListener("blur", close);
  area.addEventListener("keydown", event => {
    if (event.isComposing || event.keyCode === 229) return;   // Enter and the arrows belong to the Korean input
    if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return close();
    if (list.hidden || !found.length) return;
    const step = {ArrowDown: 1, ArrowUp: -1}[event.key];
    if (step) at = (at + step + found.length) % found.length, mark();
    else if ((event.key === "Enter" || event.key === "Tab") && !event.shiftKey && !event.ctrlKey && !event.altKey) take(found[at]);
    else if (event.key === "Escape") close(), event.stopPropagation();
    else return;
    event.preventDefault();
  });
  return make("div", {className: "grow", style: "position:relative;min-width:0"}, area, list);
}
