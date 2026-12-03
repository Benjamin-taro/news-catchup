// 月別・話題別ページの絞り込み（「👍 だけ」と話題のボタン）。build_site.py が _site/browse.js にコピーする。
// JS が動かない環境では絞り込みのボタンを出さず、全件をそのまま見せる。
(() => {
  const bar = document.querySelector(".filter-bar");
  if (!bar) return;
  const rows = [...document.querySelectorAll(".row")];
  const groups = [...document.querySelectorAll(".group")];
  const status = bar.querySelector(".filter-status");
  let topic = "";
  let upOnly = false;

  function apply() {
    let shown = 0;
    for (const r of rows) {
      const ok = (!topic || r.dataset.topics.split(" ").includes(topic)) && (!upOnly || r.dataset.up === "1");
      r.hidden = !ok;
      if (ok) shown++;
    }
    for (const g of groups) {
      const n = g.querySelectorAll(".row:not([hidden])").length;
      g.hidden = n === 0;
      const c = g.querySelector(".group-count");
      if (c) c.textContent = `${n} 件`;
    }
    for (const b of bar.querySelectorAll("[data-topic]")) {
      b.setAttribute("aria-pressed", String(b.dataset.topic === topic));
    }
    const up = bar.querySelector("[data-up]");
    if (up) up.setAttribute("aria-pressed", String(upOnly));
    status.textContent = topic || upOnly ? `${shown} / ${rows.length} 件を表示` : "";
  }

  bar.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.hasAttribute("data-up")) upOnly = !upOnly;
    else if (b.dataset.topic) topic = topic === b.dataset.topic ? "" : b.dataset.topic;
    apply();
  });
  bar.hidden = false;
})();
