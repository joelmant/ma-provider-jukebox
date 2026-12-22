import { TEXT } from "./text.js";

const started = performance.now();
let lastUpdate = null;
let longestGap = 0;
let updates = 0;
let reconnects = 0;

const show = (id, text) => {
  document.getElementById(id).textContent = text;
};

// Music Assistant sandboxes the page, so a browser refuses both with an error
const access = (use) => {
  try {
    use();
    return TEXT.allowed;
  } catch {
    return TEXT.blocked;
  }
};

const duration = (milliseconds) => {
  const total = Math.floor(milliseconds / 1000);
  const parts = [Math.floor(total / 3600), Math.floor(total / 60) % 60, total % 60];
  return parts.map((part) => String(part).padStart(2, "0")).join(":");
};

const showGap = () => {
  // the wait that is still going on counts, or a dead connection would look healthy
  const now = performance.now();
  const gap = lastUpdate === null ? 0 : now - lastUpdate;
  show("longest-gap", TEXT.seconds(Math.max(longestGap, gap) / 1000));
  show("open-for", duration(now - started));
};

document.title = TEXT.title;
for (const element of document.querySelectorAll("[data-text]")) {
  element.textContent = TEXT[element.dataset.text];
}
show("state", TEXT.connecting);
show("updates", updates);
show("reconnects", reconnects);
show("cookies", access(() => document.cookie));
show("storage", access(() => window.localStorage));
showGap();
const clock = setInterval(showGap, 1000);

const events = new EventSource("events");
events.addEventListener("open", () => {
  show("state", TEXT.live);
});
events.addEventListener("message", (event) => {
  const status = JSON.parse(event.data);
  const now = performance.now();
  if (lastUpdate !== null) {
    longestGap = Math.max(longestGap, now - lastUpdate);
  }
  lastUpdate = now;
  updates += 1;
  show("updates", updates);
  show("portal-port", status.portal_port);
});
events.addEventListener("error", () => {
  if (events.readyState === EventSource.CLOSED) {
    // the server refused the address: it lapsed, or the plugin was reloaded
    clearInterval(clock);
    show("state", TEXT.ended);
    return;
  }
  reconnects += 1;
  show("reconnects", reconnects);
  show("state", TEXT.reconnecting);
});
