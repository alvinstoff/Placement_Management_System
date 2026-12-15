"use strict";
const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const setCookie = (name, value) => { document.cookie = `${name}=${value}; path=/; max-age=31536000; SameSite=Lax`; };
const page = document.body.dataset;

/* theme and cookie note, both kept in cookies */
document.addEventListener("click", e => {
  const t = e.target.closest("[data-theme-button],[data-cookie-ok],[data-close]");
  if (!t) return;
  if (t.matches("[data-theme-button]")) {
    const dark = (document.documentElement.dataset.theme || (matchMedia("(prefers-color-scheme:dark)").matches ? "dark" : "light")) === "dark";
    document.documentElement.dataset.theme = dark ? "light" : "dark"; setCookie("placement_theme", dark ? "light" : "dark");
  } else if (t.matches("[data-cookie-ok]")) { setCookie("placement_notice", "1"); t.closest(".cookie").remove(); }
  else t.closest(".toast").remove();
});
$$(".toast").forEach(t => setTimeout(() => t.remove(), 8000));

/* stop double clicks from sending a form twice */
document.addEventListener("submit", e => { if (e.target.method === "post") setTimeout(() => $$("button", e.target).forEach(b => b.disabled = true)); });
addEventListener("pageshow", e => { if (e.persisted) location.reload(); });

/* filters apply as soon as a list is changed; typing waits for Enter or the Search button */
$$(".filters select, .filters input[type=checkbox]").forEach(x => x.addEventListener("change", () => x.form.requestSubmit()));

/* uploads: check size and type before sending, and show the picture or file name. The server checks again. */
$$(".drop").forEach(box => {
  const input = $("input[type=file]", box), says = $("[data-says]", box), keep = says.textContent;
  const look = () => {
    const file = input.files[0]; says.classList.remove("bad");
    if (!file) { says.textContent = keep; return; }
    const ok = input.accept.split(",").some(a => a.startsWith(".") ? file.name.toLowerCase().endsWith(a) : file.type === a);
    const size = file.size > 1048576 ? (file.size / 1048576).toFixed(1) + " MB" : Math.ceil(file.size / 1024) + " KB";
    if (!ok || file.size > input.dataset.maxMb * 1048576) {
      says.textContent = ok ? `${file.name} is ${size}. The limit is ${input.dataset.maxMb} MB.` : `${file.name} is not an allowed type.`;
      says.classList.add("bad"); input.value = ""; return;
    }
    says.textContent = `${file.name}, ${size}. Ready to save.`;
    const old = $("img,.ph", box);
    if (old) { const img = new Image(); img.alt = "Preview of the chosen picture"; img.src = URL.createObjectURL(file); old.replaceWith(img); }
  };
  input.addEventListener("change", look);
  for (const n of ["dragover", "dragleave", "drop"]) box.addEventListener(n, e => { e.preventDefault(); box.classList.toggle("over", n === "dragover"); if (n === "drop" && e.dataTransfer.files.length) { input.files = e.dataTransfer.files; look(); } });
});

/* tick every applicant at once */
const all = $("#pick-all");
if (all) all.addEventListener("change", () => $$("[name=pick]").forEach(p => p.checked = all.checked));

/* live pages: ask if anything changed, then swap only the parts marked data-live */
let stamp = page.stamp, left = +page.seconds, warned = false;
const signedIn = left > 0, quiet = { headers: { "X-Background": "1" } };
async function look() {
  if (document.hidden) return;
  try {
    const r = await (await fetch(page.stampUrl, quiet)).json();
    if (signedIn && !r.signed_in) { location.href = page.login; return; }
    if (signedIn) left = r.seconds;
    if (String(r.stamp) === stamp) return;
    stamp = String(r.stamp);
    const live = $$("[data-live]"); if (!live.length) return;
    const fresh = await fetch(location.href, quiet); if (fresh.redirected || !fresh.ok) return;
    const doc = new DOMParser().parseFromString(await fresh.text(), "text/html");
    live.forEach(el => { const n = doc.getElementById(el.id); if (n && !el.contains(document.activeElement) && n.innerHTML !== el.innerHTML) el.innerHTML = n.innerHTML; });
  } catch (e) { /* the server is restarting; the next look will catch up */ }
}
setInterval(look, 5000); document.addEventListener("visibilitychange", look);

/* time left before this session ends */
const clock = $("#clock");
if (clock) {
  const tick = () => {
    clock.textContent = left > 86400 ? Math.round(left / 86400) + " days" : Math.floor(left / 60) + ":" + String(left % 60).padStart(2, "0");
    if (left <= 120 && !warned) { warned = true; $("#timeout").showModal(); }
    if (left <= 0) { location.href = page.login; return; } left--;
  };
  tick(); setInterval(tick, 1000);
  $("#stay").onclick = async () => { const r = await (await fetch(page.stampUrl)).json(); if (!r.signed_in) location.href = page.login; left = r.seconds; warned = false; $("#timeout").close(); };
}
