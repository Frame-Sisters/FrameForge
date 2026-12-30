// Step 4: tags and captions, made by the tagger; the person can change them.
import {act, ask, button, get, make, number, t} from "/screens/lib.js";
import {foot} from "/screens/app.js";
import {filling} from "/screens/booru.js";

export async function open(screen, app) {
  const {name, about} = app;
  screen.className = "fixed tagging";
  let waiting = await get("totag", {name}), shown = false;
  const text = make("strong", {className: "grow"}), start = button(t("태그 붙이기"), () => begin()), bar = make("progress", {hidden: true}), sub = make("div", {className: "sub"}), place = make("div", {className: "editor"});
  screen.append(make("div", {className: "heading"}, make("div", {}, make("h1", {textContent: t("4. 태깅")}), make("p", {className: "sub", style: "margin:0", textContent: t("남긴 그림에 태그를 달고 캡션을 만듭니다. 굽기가 돌고 있으면 끝날 때까지 줄을 섭니다.")})),
    make("div", {className: "status"}, make("div", {className: "row"}, text, start), bar, sub)), place);
  const reload = () => { shown = false; draw(app.state); };
  const fill = about.booru && about.tagged ? await filling(name, reload) : null;
  if (fill) place.before(fill);
  const begin = async () => { await ask("/api/tag", {name}); };
  function draw(state) {
    const job = state.jobs.find(j => j.artist === name && j.kind === "tag");
    const getting = state.jobs.find(j => j.artist === name && ["collect", "fetch", "booru", "prepare"].includes(j.kind));
    text.textContent = job ? (job.state === "waiting" || job.held || state.bake ? job.note || t("차례를 기다리는 중입니다.") : job.total ? t`태그를 다는 중입니다. ${number(job.done)} / ${number(job.total)}장` : job.note || t("태거를 준비하는 중입니다."))
      : waiting ? t`태그를 달 그림이 ${number(waiting)}장 있습니다.` : about.tagged ? t`${number(about.tagged)}장 모두 태그를 달았습니다.` : t("아직 남긴 그림이 없습니다.");
    start.hidden = !!job || !waiting; start.disabled = !!getting;
    bar.hidden = !job; if (job?.total) { bar.max = job.total; bar.value = job.done; } else bar.removeAttribute("value");
    sub.textContent = getting && !job ? t("이 작가의 그림을 아직 받거나 살펴보는 중입니다. 끝나면 시작할 수 있습니다.") : "";
    sub.hidden = !sub.textContent;
    foot(job ? t("기다리지 않고 다른 작가를 만지셔도 됩니다.") : waiting ? "" : about.tagged ? t("태그를 고치고 싶으면 그림을 골라 더하거나 빼세요. 바로 저장됩니다.") : "", waiting && !job ? t("태그 붙이기") : t("다음: 최종 선별"),
      waiting && !job ? begin : async () => { await ask("/api/reach", {name, step: 5}); await app.go(5); }, !!job || !!getting || !waiting && !about.tagged);
    if (!job && about.tagged && !shown) { shown = true; place.replaceChildren(make("iframe", {src: "/tags?name=" + encodeURIComponent(name), title: t("태그 고치기")})); }
    if (job && shown) { shown = false; place.replaceChildren(); }
  }
  return {tick: async (state, ended) => { if (ended && state.past[0]?.artist === name && state.past[0].kind === "tag") return app.refresh(); draw(state); }};
}
