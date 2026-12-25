"use strict";
/* The page changes the machine in memory; the server checks it and writes the file.
   The machine has the same structure as the JSON file. */

const $ = (id) => document.getElementById(id);
const TOKEN = document.querySelector("meta[name=fsmforge-token]").content;

let machine;
let path = null;
let savedText;
let selected;

const findState = (name) => machine.states.find((state) => state.name === name);
const isChanged = () => JSON.stringify(machine) !== savedText;

/* Create an HTML element: properties, attributes with a dash in the name, children. */
function element(tag, properties = {}, ...children) {
  const result = document.createElement(tag);
  for (const [name, value] of Object.entries(properties)) {
    if (name.includes("-")) result.setAttribute(name, value);
    else result[name] = value;
  }
  result.append(...children);
  return result;
}

/* ---- Server */

async function send(address, data) {
  let response;
  try {
    response = await fetch(address, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Fsmforge-Token": TOKEN },
      body: JSON.stringify(data),
    });
  } catch {
    throw new Error("fsmforge does not answer: it was probably closed. "
      + "The changes that are not saved are only in this page.");
  }
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(answer.error || `fsmforge answered ${response.status}`);
  return answer;
}

let checkTimer;
let lastCheck = 0;

function checkSoon() {
  clearTimeout(checkTimer);
  checkTimer = setTimeout(check, 120);
}

async function check() {
  const number = ++lastCheck;
  let lines;
  try {
    const { errors, warnings } = await send("/check", machine);
    lines = [
      ...errors.map((text) => ["error", `error: ${text}`]),
      ...warnings.map((text) => ["warning", `warning: ${text}`]),
    ];
    if (!lines.length) lines = [["good", "Ready to generate"]];
  } catch (error) {
    lines = [["error", error.message]];
  }
  // A later check has already started: this answer is old
  if (number !== lastCheck) return;
  $("checks").replaceChildren(
    ...lines.map(([className, textContent]) => element("p", { className, textContent })));
}

async function save() {
  let name = null;
  if (path === null) {
    $("file-name").value = `${machine.name}.json`;
    if (!await ask("name-dialog")) return;
    name = $("file-name").value.trim();
  }
  const text = JSON.stringify(machine);
  const data = { machine: JSON.parse(text), name, overwrite: false };
  try {
    let answer = await send("/save", data);
    if (!answer.saved) {
      $("overwrite-title").textContent = `Overwrite ${answer.path}?`;
      if (!await ask("overwrite-dialog")) return;
      answer = await send("/save", { ...data, overwrite: true });
    }
    path = answer.path;
    savedText = text;
    drawFile();
  } catch (error) {
    notify(element("div", { textContent: `Not saved. ${error.message}` }));
  }
}

/* Show a dialog and return true if it was confirmed. */
function ask(id) {
  const dialog = $(id);
  dialog.returnValue = "cancel";
  dialog.showModal();
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "ok"), { once: true });
  });
}

/* ---- Drawing of the page */

let pointerIsDown = false;
const waiting = [];

/* Run an action that changes the page, but never while the button of the mouse is down.

   Leaving a field with a click changes the page between the press and the release: the
   element under the pointer would be replaced or moved, and the click lost. */
function whenReleased(action) {
  if (pointerIsDown) waiting.push(action);
  else action();
}

let releaseTimer;

function release() {
  clearTimeout(releaseTimer);
  pointerIsDown = false;
  for (const action of waiting.splice(0)) action();
}

window.addEventListener("pointerdown", () => {
  clearTimeout(releaseTimer);
  pointerIsDown = true;
}, true);
// The click event follows the release of the button, but not always: the timer is for a
// release without a click
window.addEventListener("click", release);
for (const type of ["pointerup", "pointercancel"]) {
  window.addEventListener(type, () => { releaseTimer = setTimeout(release); }, true);
}

/* Draw again the parts that depend on the machine, then call "after". */
function draw(after) {
  whenReleased(() => {
    const key = document.activeElement?.dataset.key;
    drawMachine();
    if (key && !document.activeElement?.dataset.key) {
      document.querySelector(`[data-key="${CSS.escape(key)}"]`)?.focus();
    }
    after?.();
  });
}

function drawMachine() {
  drawOnlyMap();
  drawEditor();
  drawFile();
  checkSoon();
}

function drawOnlyMap() {
  const left = $("map").scrollLeft;
  $("map").replaceChildren(drawMap(machine, selected));
  $("map").scrollLeft = left;
}

function drawFile() {
  $("file").textContent = (path ?? "new machine") + (isChanged() ? " (not saved)" : "");
  $("command-hint").hidden = path !== null;
  $("command-box").hidden = path === null;
  if (path !== null) {
    const file = /\s/.test(path) ? `"${path}"` : path;
    $("command").textContent = `fsmforge generate ${file} --output src/${machine.name}`;
  }
}

function drawEditor() {
  const state = findState(selected);
  if (!state) {
    $("editor").replaceChildren(element("p", {
      className: "empty", textContent: "This machine has no states. Add the first one." }));
    return;
  }
  const name = element("input", {
    id: "state-name", value: state.name, spellcheck: false, autocomplete: "off",
    "aria-label": "Name of the state", "data-key": "state-name" });
  name.addEventListener("change", () => renameState(state, name));
  const initial = element("input", {
    id: "initial", type: "checkbox", checked: state.name === machine.initial,
    "data-key": "initial" });
  initial.addEventListener("change", () => {
    machine.initial = initial.checked ? state.name : null;
    draw();
  });
  const remove = element("button", { id: "remove-state", textContent: "Remove state" });
  remove.addEventListener("click", () => removeState(state));
  const add = element("button", {
    id: "add-transition", textContent: "Add transition", "data-key": "add-transition" });
  add.addEventListener("click", () => {
    const target = machine.states.find((other) => other !== state) ?? state;
    state.transitions.push({ target: target.name });
    draw(() => [...document.querySelectorAll(".condition")].pop().focus());
  });

  const [startup, routine] = functionNames(state.name);
  const transitions = state.transitions.map(
    (transition, i) => transitionRow(state, transition, i));
  if (!transitions.length) {
    transitions.push(element("p", {
      className: "empty", textContent: "The machine never leaves this state." }));
  }
  $("editor").replaceChildren(
    element("div", { className: "state-row" },
      name, element("label", {}, initial, "Initial state"), remove),
    element("div", { className: "functions" },
      element("div", {}, element("code", { textContent: `${startup}()` }), " runs once on entry"),
      element("div", {}, element("code", { textContent: `${routine}()` }), " runs every cycle")),
    element("h2", { textContent: "Transitions: the first true one is taken" }),
    ...transitions,
    add);
}

function transitionRow(state, transition, i) {
  const number = i + 1;
  const target = element("select", {
    className: "target", "aria-label": `Target of transition ${number}`,
    "data-key": `target ${i}` });
  const names = machine.states.map((other) => other.name);
  if (!names.includes(transition.target)) {
    // Possible in a file written by hand
    target.append(new Option(`${transition.target} (missing)`, transition.target));
  }
  target.append(...names.map((name) => new Option(name, name)));
  target.value = transition.target;
  target.addEventListener("change", () => {
    transition.target = target.value;
    draw();
  });

  const condition = element("input", {
    className: "condition", value: transition.when ?? "", placeholder: "always taken",
    spellcheck: false, autocomplete: "off", "aria-label": `Condition of transition ${number}`,
    "data-key": `condition ${i}` });
  condition.addEventListener("input", () => {
    const text = condition.value.trim();
    if (text) transition.when = text;
    else delete transition.when;
    // The editor stays as it is: the user is writing in it
    drawOnlyMap();
    drawFile();
    checkSoon();
  });

  const button = (key, text, label, disabled, action) => {
    const result = element("button", {
      textContent: text, title: label, disabled, "data-key": `${key} ${i}`,
      "aria-label": `${label}: transition ${number}` });
    result.addEventListener("click", () => {
      action();
      draw();
    });
    return result;
  };
  const move = (step) => () => {
    state.transitions.splice(i, 1);
    state.transitions.splice(i + step, 0, transition);
  };
  return element("div", { className: "transition" },
    element("span", { className: "priority", textContent: number }),
    element("span", { textContent: "go to" }), target,
    element("span", { className: "when", textContent: "when" }), condition,
    button("up", "↑", "Raise priority", i === 0, move(-1)),
    button("down", "↓", "Lower priority", i === state.transitions.length - 1, move(1)),
    button("remove", "×", "Remove", false, () => state.transitions.splice(i, 1)));
}

function notify(...content) {
  const dismiss = element("button", { textContent: "Dismiss" });
  dismiss.addEventListener("click", hideNotice);
  whenReleased(() => {
    $("notice").replaceChildren(element("div", {}, ...content), dismiss);
    $("notice").hidden = false;
  });
}

function hideNotice() {
  whenReleased(() => { $("notice").hidden = true; });
}

/* ---- Changes to the machine */

const functionNames = (state) =>
  ["startup", "routine"].map((kind) => `${machine.name}_${state}_${kind}`);

/* The generator never changes the file with the user functions: say what to rename. */
function notifyRenaming(pairs) {
  notify("If you have already generated the C code, rename in it:",
    ...pairs.map(([before, after]) =>
      element("div", {}, element("code", { textContent: `${before} → ${after}` }))));
}

function renameState(state, field) {
  const before = state.name;
  const after = field.value.trim();
  if (after === before || !after || findState(after)) {
    field.value = before;
    if (after !== before) {
      notify(after ? `There is already a state named ${after}.` : "A state must have a name.");
    }
    return;
  }
  const functions = functionNames(before);
  state.name = after;
  for (const { transitions } of machine.states) {
    for (const transition of transitions) {
      if (transition.target === before) transition.target = after;
    }
  }
  if (machine.initial === before) machine.initial = after;
  if (selected === before) selected = after;
  notifyRenaming(functionNames(after).map((name, i) => [functions[i], name]));
  draw();
}

async function removeState(state) {
  const text = (transition) => transition.when ?? "always";
  const incoming = machine.states.filter((other) => other !== state).flatMap((other) =>
    other.transitions.filter((transition) => transition.target === state.name)
      .map((transition) => `from ${other.name}: ${text(transition)}`));
  const outgoing = state.transitions.map(
    (transition) => `to ${transition.target}: ${text(transition)}`);
  if (incoming.length || outgoing.length) {
    $("remove-title").textContent = `Remove ${state.name}?`;
    $("remove-list").replaceChildren(
      ...[...incoming, ...outgoing].map((textContent) => element("li", { textContent })));
    if (!await ask("remove-dialog")) return;
  }
  machine.states = machine.states.filter((other) => other !== state);
  for (const other of machine.states) {
    other.transitions = other.transitions.filter(({ target }) => target !== state.name);
  }
  if (machine.initial === state.name) machine.initial = null;
  selected = machine.initial ?? machine.states[0]?.name;
  hideNotice();
  draw();
}

function addState() {
  let number = machine.states.length + 1;
  while (findState(`state_${number}`)) number++;
  const name = `state_${number}`;
  machine.states.push({ name, transitions: [] });
  if (machine.states.length === 1) machine.initial = name;
  selected = name;
  hideNotice();
  draw(() => {
    $("state-name").focus();
    $("state-name").select();
  });
}

function renameMachine() {
  const before = machine.name;
  machine.name = $("machine-name").value.trim();
  $("machine-name").value = machine.name;
  if (machine.name === before) return;
  if (machine.states.length) {
    notifyRenaming([
      [`${before}_...`, `${machine.name}_...`],
      [`${before}_fsm_user.c`, `${machine.name}_fsm_user.c`],
    ]);
  }
  draw();
}

/* ---- Start */

$("machine-name").addEventListener("change", renameMachine);
$("add-state").addEventListener("click", addState);
$("save").addEventListener("click", save);
$("file-name").addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.isComposing) return;
  // Enter would press the first button of the form, which is Cancel
  event.preventDefault();
  $("name-ok").click();
});
$("map").addEventListener("click", (event) => {
  const stop = event.target.closest(".stop");
  if (!stop) return;
  selected = stop.dataset.state;
  draw();
});
$("map").addEventListener("keydown", (event) => {
  const stop = event.target.closest(".stop");
  if (!stop || (event.key !== "Enter" && event.key !== " ")) return;
  event.preventDefault();
  selected = stop.dataset.state;
  draw();
});
$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("command").textContent);
    $("copy").textContent = "Copied";
  } catch {
    $("copy").textContent = "Not copied: select the text";
  }
  setTimeout(() => { $("copy").textContent = "Copy command"; }, 2000);
});
window.addEventListener("keydown", (event) => {
  if (!(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== "s") return;
  event.preventDefault();
  if (document.querySelector("dialog[open]")) return;
  // Leaving the field applies the name that the user is writing
  const field = document.activeElement;
  field?.blur();
  field?.focus();
  save();
});
window.addEventListener("beforeunload", (event) => {
  if (machine && isChanged()) event.preventDefault();
});

async function start() {
  const answer = await (await fetch("/machine")).json();
  ({ machine, path } = answer);
  savedText = JSON.stringify(machine);
  selected = machine.initial ?? machine.states[0]?.name;
  $("machine-name").value = machine.name;
  draw();
}
start();
