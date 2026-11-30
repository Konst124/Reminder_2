"use strict";

/* Веб-версия напоминалки: то же расписание, крупный шрифт, звук и уведомления. */

const DEFAULT_SCHEDULE = [
  { name: "Омепразол", dose: "1 капсула (по назначению врача)", note: "за 30 минут до еды", times: ["08:00", "20:00"] },
  { name: "Бифидум", dose: "1 пакетик/капсула (по назначению врача)", note: "во время еды", times: ["08:00", "14:00", "20:00"] },
  { name: "Альфа Нормикс", dose: "по назначению врача", note: "после еды", times: ["08:00", "20:00"] },
  { name: "Ксарелта", dose: "по назначению врача", note: "во время ужина, строго в одно и то же время", times: ["20:00"] },
  { name: "Супрастин", dose: "по назначению врача", note: "вечером (может вызывать сонливость)", times: ["21:00"] },
];

const KEYS = {
  schedule: "meds_schedule_web",
  taken: "meds_taken_web",
  notified: "meds_notified_web",
  scale: "meds_scale_web",
};

const LATE_WINDOW_SEC = 3 * 60 * 60;
const CHECK_MS = 10000;

let schedule = load(KEYS.schedule, null) || JSON.parse(JSON.stringify(DEFAULT_SCHEDULE));
let swReg = null;
let beepTimer = null;
let alarmTimeout = null;
let audioCtx = null;

const statusEl = document.getElementById("status");
const listEl = document.getElementById("list");

function load(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw === null ? fallback : JSON.parse(raw);
  } catch (e) {
    return fallback;
  }
}

function save(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* приватный режим */ }
}

function pad(n) { return String(n).padStart(2, "0"); }

function localDay(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function setStatus(text) { statusEl.textContent = text; }

function eventKey(name, time) { return `${name}|${time}`; }

function validTime(value) { return /^([01]\d|2[0-3]):[0-5]\d$/.test(value || ""); }

/* ---------- интерфейс ---------- */

function render() {
  listEl.textContent = "";
  const day = localDay(new Date());
  const taken = load(KEYS.taken, {})[day] || [];

  for (const item of schedule) {
    const card = document.createElement("section");
    card.className = "card";
    card.dataset.med = item.name;

    const h2 = document.createElement("h2");
    h2.textContent = item.name;
    card.appendChild(h2);

    if (item.dose) {
      const dose = document.createElement("p");
      dose.className = "dose";
      dose.textContent = item.dose;
      card.appendChild(dose);
    }
    if (item.note) {
      const note = document.createElement("p");
      note.className = "note";
      note.textContent = item.note;
      card.appendChild(note);
    }

    for (const t of item.times.slice().sort()) {
      const key = eventKey(item.name, t);
      const row = document.createElement("div");
      row.className = "time-row";
      row.dataset.key = key;

      const input = document.createElement("input");
      input.type = "time";
      input.value = t;
      input.setAttribute("aria-label", `Время приёма ${item.name}`);
      input.addEventListener("change", () => {
        const value = input.value;
        if (!validTime(value)) {
          input.value = t;
          setStatus("Введите время как 08:00");
          return;
        }
        item.times = Array.from(new Set(item.times.filter(x => x !== t).concat(value))).sort();
        save(KEYS.schedule, schedule);
        setStatus(`Время сохранено: ${item.name} — ${value}`);
        render();
      });
      row.appendChild(input);

      const isTaken = taken.includes(key);
      const btn = document.createElement("button");
      btn.textContent = isTaken ? "ПРИНЯТО ✓" : "НЕ ПРИНЯТО";
      if (isTaken) btn.className = "taken";
      btn.addEventListener("click", () => {
        const all = load(KEYS.taken, {});
        const listForDay = all[day] || [];
        const idx = listForDay.indexOf(key);
        if (idx >= 0) listForDay.splice(idx, 1);
        else listForDay.push(key);
        all[day] = listForDay;
        save(KEYS.taken, all);
        stopAlarm();
        render();
      });
      row.appendChild(btn);
      card.appendChild(row);
    }
    listEl.appendChild(card);
  }
}

function applyScale() {
  const scale = load(KEYS.scale, 1);
  document.documentElement.style.setProperty("--scale", scale);
}

function changeScale(delta) {
  const current = load(KEYS.scale, 1);
  const next = Math.min(2, Math.max(0.85, Math.round((current + delta) * 100) / 100));
  save(KEYS.scale, next);
  applyScale();
  setStatus(`Размер шрифта: ${Math.round(next * 100)}%`);
}

/* ---------- звук (Web Audio API, без внешних файлов) ---------- */

function ensureAudio() {
  try {
    if (!audioCtx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      audioCtx = new Ctx();
    }
    if (audioCtx.state === "suspended") audioCtx.resume();
  } catch (e) { /* звук может быть заблокирован до нажатия */ }
}

function beep() {
  ensureAudio();
  if (!audioCtx) return;
  try {
    const base = audioCtx.currentTime;
    [0, 0.35, 0.7].forEach(offset => {
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = "square";
      osc.frequency.setValueAtTime(1150, base + offset);
      gain.gain.setValueAtTime(0.0001, base + offset);
      gain.gain.exponentialRampToValueAtTime(0.35, base + offset + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, base + offset + 0.25);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start(base + offset);
      osc.stop(base + offset + 0.28);
    });
  } catch (e) { console.warn("beep:", e); }
}

function startAlarm(seconds = 20) {
  stopAlarm();
  ensureAudio();
  beep();
  beepTimer = setInterval(beep, 1600);
  alarmTimeout = setTimeout(stopAlarm, seconds * 1000);
}

function stopAlarm() {
  if (beepTimer) { clearInterval(beepTimer); beepTimer = null; }
  if (alarmTimeout) { clearTimeout(alarmTimeout); alarmTimeout = null; }
}

function vibrate() {
  try { if (navigator.vibrate) navigator.vibrate([600, 250, 600, 250, 600]); } catch (e) { /* ignore */ }
}

/* ---------- уведомления ---------- */

async function registerWorker() {
  if (!("serviceWorker" in navigator) || location.protocol === "file:") return;
  try {
    swReg = await navigator.serviceWorker.register("./sw.js");
    await navigator.serviceWorker.ready;
  } catch (e) {
    console.warn("service worker:", e);
  }
}

async function askPermission() {
  if (!("Notification" in window)) {
    setStatus("Браузер не поддерживает уведомления");
    return;
  }
  const done = async perm => {
    if (perm === "granted") {
      await registerWorker();
      setStatus("Уведомления ВКЛЮЧЕНЫ. Держите вкладку открытой.");
      checkDue();
    } else {
      setStatus("Разрешите уведомления в настройках браузера");
    }
  };
  const result = Notification.requestPermission(done);
  if (result && typeof result.then === "function") result.then(done);
}

async function notify(title, body, tag) {
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  const options = {
    body,
    tag,
    requireInteraction: true,
    vibrate: [600, 250, 600, 250, 600],
    icon: "icon.svg",
  };
  try {
    if (swReg) { await swReg.showNotification(title, options); return; }
  } catch (e) { /* fallback ниже */ }
  try { new Notification(title, options); } catch (e) { console.warn("notification:", e); }
}

/* ---------- проверка расписания ---------- */

function checkDue() {
  const now = new Date();
  const day = localDay(now);
  const taken = load(KEYS.taken, {})[day] || [];
  const notifiedAll = load(KEYS.notified, {});
  const notified = notifiedAll[day] || [];
  let fired = false;

  for (const item of schedule) {
    for (const t of item.times) {
      const [h, m] = t.split(":").map(Number);
      if (!Number.isFinite(h) || !Number.isFinite(m)) continue;
      const due = new Date(now);
      due.setHours(h, m, 0, 0);
      const delta = (now - due) / 1000;
      const key = eventKey(item.name, t);
      if (delta < 0 || delta > LATE_WINDOW_SEC) continue;
      if (notified.includes(key) || taken.includes(key)) continue;

      notified.push(key);
      fired = true;
      const text = `${item.name} — ${item.dose}\n${item.note}\nВремя: ${t}`;
      notify("ПРИЁМ ЛЕКАРСТВА", text, "meds-" + day + "-" + key);
      startAlarm(20);
      vibrate();
      const row = listEl.querySelector(`[data-key="${CSS.escape(key)}"]`);
      if (row) row.classList.add("due");
      setStatus(`СЕЙЧАС ПРИЁМ: ${item.name} — ${t}`);
    }
  }

  if (fired) {
    notifiedAll[day] = notified;
    const days = Object.keys(notifiedAll).sort();
    while (days.length > 14) delete notifiedAll[days.shift()];
    save(KEYS.notified, notifiedAll);
  }
}

/* ---------- установка PWA на главный экран ---------- */

let installPrompt = null;
const installBtn = document.getElementById("installBtn");

window.addEventListener("beforeinstallprompt", event => {
  event.preventDefault();
  installPrompt = event;
  installBtn.hidden = false;
});

installBtn.addEventListener("click", async () => {
  if (!installPrompt) return;
  installPrompt.prompt();
  const choice = await installPrompt.userChoice;
  installBtn.hidden = true;
  installPrompt = null;
  setStatus(choice.outcome === "accepted"
    ? "Приложение установлено на главный экран"
    : "Установка отменена");
});

window.addEventListener("appinstalled", () => {
  installBtn.hidden = true;
  setStatus("Приложение установлено на главный экран");
});

/* ---------- запуск ---------- */

document.getElementById("permBtn").addEventListener("click", askPermission);
document.getElementById("testBtn").addEventListener("click", () => {
  startAlarm(6);
  vibrate();
  notify("ПРОВЕРКА НАПОМИНАНИЯ", "Если вы видите это и слышите звук — всё работает.", "meds-test");
  setStatus("Тестовое уведомление отправлено");
});
document.getElementById("stopBtn").addEventListener("click", () => {
  stopAlarm();
  setStatus("Звук выключен");
});
document.getElementById("minusBtn").addEventListener("click", () => changeScale(-0.15));
document.getElementById("plusBtn").addEventListener("click", () => changeScale(0.15));
document.addEventListener("visibilitychange", () => { if (!document.hidden) checkDue(); });

applyScale();
render();
registerWorker();
setStatus("Сегодня: " + localDay(new Date()) + ". Нажмите «ВКЛЮЧИТЬ УВЕДОМЛЕНИЯ».");
checkDue();
setInterval(checkDue, CHECK_MS);
