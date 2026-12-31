// Suggestions for the tag under the cursor of a prompt box, as on the baking screen of Frame Forge.
// With ComfyUI EasyUse Anima installed this stays off: that extension suggests in these boxes itself.
import { api } from "../../scripts/api.js";

const OTHER = /easyuse[-_ ]?anima/i;
let installed = null;  // asked once; the list of every extension's pages does not depend on which one loaded first
const elsewhere = async () => {
  installed ??= api.getExtensions().then(pages => pages.some(page => OTHER.test(page))).catch(() => false);
  return await installed || !!window.easyuseAnimaHookAutocompleteInput;
};

/* The tag around `at`: where it starts and ends, without the comma. */
function around(text, at) {
  const start = Math.max(text.lastIndexOf(",", at - 1), text.lastIndexOf("\n", at - 1)) + 1;
  const after = text.slice(at).search(/[,\n]/);
  return [start, after < 0 ? text.length : at + after];
}

/* Where the cursor is on the screen: a hidden copy of the box's text up to it is measured. The canvas may be zoomed. */
function caret(area) {
  const style = getComputedStyle(area), copy = document.createElement("div"), mark = document.createElement("span");
  for (const key of ["boxSizing", "width", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "borderTopWidth", "borderRightWidth",
    "borderBottomWidth", "borderLeftWidth", "fontFamily", "fontSize", "fontWeight", "letterSpacing", "lineHeight", "wordBreak", "overflowWrap"])
    copy.style[key] = style[key];
  Object.assign(copy.style, { position: "fixed", left: "-9999px", top: "0", visibility: "hidden", whiteSpace: "pre-wrap", borderStyle: "solid" });
  mark.textContent = "\u200b";
  copy.append(area.value.slice(0, area.selectionStart), mark);
  document.body.append(copy);
  const x = mark.offsetLeft + copy.clientLeft, y = mark.offsetTop + copy.clientTop, high = parseFloat(style.lineHeight) || mark.offsetHeight;
  copy.remove();
  const box = area.getBoundingClientRect(), scale = box.width / area.offsetWidth || 1;
  return { left: box.left + x * scale, top: box.top + (y - area.scrollTop) * scale, bottom: box.top + (y - area.scrollTop + high) * scale };
}

export function complete(area) {
  const list = document.createElement("div");  // on the page itself: inside the panel it would be cut off
  list.className = "ff-menu ff-tags";
  list.setAttribute("role", "listbox");
  let found = [], at = 0, asked = 0, timer = 0, own = false;
  const shut = event => { if (!list.contains(event.target) && (event.type === "wheel" || event.target !== area)) close(); };
  const close = () => {
    clearTimeout(timer); asked++; found = []; list.remove();
    for (const type of ["pointerdown", "wheel"]) removeEventListener(type, shut, true);
  };
  const mark = () => { [...list.children].forEach((e, n) => e.setAttribute("aria-selected", n === at)); list.children[at]?.scrollIntoView({ block: "nearest" }); };
  function take(entry) {
    const text = area.value, [start, end] = around(text, area.selectionStart);
    const lead = text.slice(start, end).match(/^\s*/)[0] || (start && text[start - 1] === "," ? " " : "");
    const comma = text[end] === ",";
    const put = lead + entry.tag + (comma ? "" : ", ");
    close(); area.focus(); area.setSelectionRange(start, end);
    own = true;
    if (!document.execCommand("insertText", false, put)) { area.setRangeText(put, start, end, "end"); area.dispatchEvent(new Event("input", { bubbles: true })); }  // Ctrl+Z takes it back
    own = false;
    if (comma) { const next = area.selectionStart + (area.value[area.selectionStart + 1] === " " ? 2 : 1); area.setSelectionRange(next, next); }
  }
  function row(entry) {
    const made = document.createElement("button"), name = document.createElement("span"), count = document.createElement("small");
    Object.assign(made, { type: "button", tabIndex: -1, onclick: () => take(entry) });
    made.setAttribute("role", "option");
    name.className = `ff-${entry.kind}`;
    name.textContent = entry.tag;
    count.textContent = entry.count.toLocaleString();
    made.append(name, count);
    return made;
  }
  async function look() {
    const cursor = area.selectionStart, [start] = around(area.value, cursor), typed = area.value.slice(start, cursor).trim(), mine = ++asked;
    if (!typed || cursor !== area.selectionEnd || await elsewhere()) return close();
    let answer;
    try {
      const got = await api.fetchApi(`/frameforge/tags?text=${encodeURIComponent(typed)}`);
      answer = got.ok ? await got.json() : [];
    } catch {
      return close();
    }
    if (mine !== asked || document.activeElement !== area) return;
    if (!answer.length) return close();
    found = answer; at = 0;
    list.replaceChildren(...found.map(row));
    document.body.append(list);
    const where = caret(area), high = list.offsetHeight, below = where.bottom + 4 + high <= innerHeight || where.top < high + 4;
    list.style.left = `${Math.max(4, Math.min(where.left, innerWidth - list.offsetWidth - 4))}px`;
    list.style.top = `${below ? where.bottom + 4 : where.top - high - 4}px`;
    for (const type of ["pointerdown", "wheel"]) addEventListener(type, shut, true);
    mark();
  }
  list.addEventListener("mousedown", event => event.preventDefault());  // the box keeps the focus
  area.addEventListener("input", () => { if (own) return; clearTimeout(timer); found = []; timer = setTimeout(look, 90); });
  area.addEventListener("click", close);
  area.addEventListener("blur", close);
  area.addEventListener("keydown", event => {
    if (event.isComposing || event.keyCode === 229) return;  // Enter and the arrows belong to the Korean input
    if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return close();
    if (!list.isConnected || !found.length) return;
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step) at = (at + step + found.length) % found.length, mark();
    else if ((event.key === "Enter" || event.key === "Tab") && !event.shiftKey && !event.ctrlKey && !event.altKey) take(found[at]);
    else if (event.key === "Escape") close();
    else return;
    event.preventDefault();
    event.stopPropagation();
  });
}
