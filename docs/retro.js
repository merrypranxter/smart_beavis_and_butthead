/* Smart Beavis & Butt-Head -- retro doodads. Vanilla JS, no dependencies.
   Everything here is client-side only: the counter and guestbook live in your
   own browser's localStorage. No server, no tracking, no data leaves the page. */
(function () {
  "use strict";

  /* --- fake visitor counter (per-browser, persistent, Angelfire-style) --- */
  var hit = document.getElementById("hitcount");
  if (hit) {
    var BASE = 4237;
    var n = parseInt(localStorage.getItem("sbbh_hits") || "0", 10) + 1;
    localStorage.setItem("sbbh_hits", String(n));
    hit.textContent = String(BASE + n).padStart(8, "0");
  }

  /* --------------------------- random post button --------------------------- */
  var rnd = document.getElementById("random-post");
  var posts = window.SBBH_POSTS || [];
  if (rnd) {
    rnd.addEventListener("click", function (e) {
      e.preventDefault();
      if (!posts.length) return;
      var here = location.pathname.split("/").pop();
      var pool = posts.filter(function (u) { return u.split("/").pop() !== here; });
      if (!pool.length) pool = posts;
      location.href = pool[Math.floor(Math.random() * pool.length)];
    });
  }

  /* ------------------------------- guestbook ------------------------------- */
  var form = document.getElementById("gb-form");
  var list = document.getElementById("gb-entries");
  var KEY = "sbbh_guestbook";

  function load() {
    try { return JSON.parse(localStorage.getItem(KEY) || "[]"); }
    catch (_) { return []; }
  }
  function save(entries) { localStorage.setItem(KEY, JSON.stringify(entries.slice(0, 100))); }

  function render() {
    if (!list) return;
    var entries = load();
    if (!entries.length) {
      list.innerHTML = '<li><span class="gb-who">nobody yet</span>'
        + '<p class="gb-body">be the first dillweed to sign. heh heh.</p></li>';
      return;
    }
    list.innerHTML = entries.map(function (e) {
      return "<li><span class=\"gb-when\">" + esc(e.when) + "</span>"
        + "<span class=\"gb-who\">" + esc(e.name) + "</span>"
        + "<p class=\"gb-body\">" + esc(e.msg) + "</p></li>";
    }).join("");
  }

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  if (form && list) {
    render();
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var name = (document.getElementById("gb-name").value || "").trim();
      var msg = (document.getElementById("gb-msg").value || "").trim();
      if (!name || !msg) return;
      var entries = load();
      var d = new Date();
      entries.unshift({
        name: name.slice(0, 32),
        msg: msg.slice(0, 240),
        when: (d.getMonth() + 1) + "/" + d.getDate() + "/" + d.getFullYear()
      });
      save(entries);
      form.reset();
      render();
    });
  }

  /* ------------------ optional chiptune ("MIDI"), muted by default ---------- */
  var btn = document.getElementById("tunes-btn");
  if (btn && window.AudioContext) {
    var ctx = null, timer = null, step = 0, playing = false;
    // a dopey little loop (semitone offsets from A3=220Hz)
    var notes = [0, 7, 12, 7, 3, 10, 15, 10];
    function freq(semi) { return 220 * Math.pow(2, semi / 12); }
    function tick() {
      var osc = ctx.createOscillator();
      var gain = ctx.createGain();
      osc.type = "square";
      osc.frequency.value = freq(notes[step % notes.length]);
      gain.gain.setValueAtTime(0.06, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.18);
      osc.connect(gain).connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.2);
      step++;
    }
    btn.addEventListener("click", function () {
      if (!ctx) ctx = new AudioContext();
      if (playing) {
        clearInterval(timer); timer = null; playing = false;
        btn.innerHTML = "&#9654; play tunes";
      } else {
        if (ctx.state === "suspended") ctx.resume();
        tick();
        timer = setInterval(tick, 200);
        playing = true;
        btn.innerHTML = "&#9209; stop tunes";
      }
    });
  } else if (btn) {
    btn.disabled = true;
  }
})();
