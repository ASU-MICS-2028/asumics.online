// The page is already fully rendered; this only adds search, filters and the profile dialog.
{
const P = JSON.parse(document.getElementById("people").textContent);
const byId = Object.fromEntries(P.map(p => [p.id, p]));
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const haystack = Object.fromEntries(P.map(p => [p.id,
  [p.name, p.focus, p.one_liner, ...p.profile, ...p.now, ...p.before].join(" ").toLowerCase()]));

// ---------- search and filters ----------
const cards = [...document.querySelectorAll("#grid .p")];
const chips = document.getElementById("f");
let area = "All", q = "";
function filter() {
  let shown = 0;
  for (const c of cards) {
    const p = byId[c.dataset.id];
    const ok = (area === "All" || p.areas.includes(area)) && (!q || haystack[p.id].includes(q));
    c.hidden = !ok;
    shown += ok;
  }
  document.getElementById("none").hidden = shown > 0;
}
chips.addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  area = b.dataset.a;
  for (const x of chips.children) x.setAttribute("aria-pressed", x === b);
  filter();
});
document.getElementById("q").addEventListener("input", e => { q = e.target.value.trim().toLowerCase(); filter(); });

// ---------- profile dialog ----------
const dlg = document.getElementById("dlg");
let opener = null;
const list = a => a.length ? `<ul>${a.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "<span>None listed</span>";
const ext = u => /^https?:/.test(u) ? ' target="_blank" rel="noopener"' : "";

function openProfile(id, from) {
  const p = byId[id];
  if (!p) return;
  opener = from || document.querySelector(`.more[data-id="${CSS.escape(id)}"]`);
  dlg.innerHTML = `<div class="dh"><span class="av"><span aria-hidden="true">${esc(p.ini)}</span><img src="${esc(p.avatar)}" alt="${esc(p.name)}" width="64" height="64" onerror="this.remove()"></span>
   <div><h3 id="dn">${esc(p.name)}</h3><p>${esc(p.focus)}</p></div><button class="x" type="button" aria-label="Close">×</button></div>
   <div class="db">${p.profile.map(x => `<p>${esc(x)}</p>`).join("")}
   <div class="facts"><div><b>Now</b>${list(p.now)}</div><div><b>Before</b>${list(p.before)}</div><div><b>Education</b>${list(p.education)}</div><div><b>Recognition and credentials</b>${list(p.recognition)}</div></div>
   <div class="links">${p.links.map(l => `<a href="${esc(l.url)}"${ext(l.url)}>${esc(l.label)}</a>`).join("")}</div>
   ${p.note ? `<p class="note">${esc(p.note)}</p>` : ""}</div>`;
  dlg.querySelector(".x").onclick = () => dlg.close();
  if (!dlg.open) dlg.showModal();
  dlg.scrollTop = 0;
  history.replaceState(null, "", "#" + id);
}
document.getElementById("grid").addEventListener("click", e => {
  const b = e.target.closest(".more");
  if (b) openProfile(b.dataset.id, b);
});
dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); });
dlg.addEventListener("close", () => {
  if (byId[location.hash.slice(1)]) history.replaceState(null, "", "#class");
  opener?.focus();
});
const route = () => { const id = location.hash.slice(1); if (byId[id]) openProfile(id); };
addEventListener("hashchange", route);
route();
}
