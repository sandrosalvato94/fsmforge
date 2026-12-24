"use strict";
/* Map of the machine: the states are the stops of an oval, clockwise from the top, and
   each transition is a line with the color of the state it leaves. */

const STOP_HEIGHT = 50;
const COLORS = 12;
// Beyond this number only the transitions of the selected state show their condition
const CROWDED = 8;
// Points of a line where its label can be: from the middle towards the two ends
const LABEL_POINTS = Array.from({ length: 23 }, (_, i) =>
  0.5 + (i % 2 ? -1 : 1) * Math.ceil(i / 2) * 0.035);

function svgElement(parent, tag, attributes, text) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  if (text !== undefined) element.textContent = text;
  parent.append(element);
  return element;
}

/* Return the drawing of a machine. The stops have the attribute data-state. */
function drawMap(machine, selected) {
  const { stops, width, height } = placeStops(machine.states);
  const root = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  root.setAttribute("viewBox", `0 0 ${width} ${height}`);
  root.setAttribute("role", "group");
  root.setAttribute("aria-label", "States and transitions");
  // It shrinks with the window, but the text must remain readable
  root.style.maxWidth = `${width}px`;
  root.style.minWidth = `${Math.round(width * 0.75)}px`;

  const count = machine.states.reduce((sum, state) => sum + state.transitions.length, 0);
  const crowded = count > CROWDED;
  const labels = [];
  // The lines of the selected state are drawn last, above the others
  const ordered = [...machine.states].sort(
    (a, b) => (a.name === selected) - (b.name === selected));
  for (const state of ordered) {
    const isSelected = state.name === selected;
    const style = isSelected ? "" : crowded ? " far" : " dim";
    const used = new Map();
    state.transitions.forEach((transition, i) => {
      const from = stops.get(state.name);
      const to = stops.get(transition.target);
      if (!to) return;
      // Transitions between the same states: each one has its own line
      const repetition = used.get(transition.target) ?? 0;
      used.set(transition.target, repetition + 1);
      const line = from === to
        ? loopLine(from, repetition, height / 2) : curvedLine(from, to, repetition);
      const group = svgElement(root, "g", { class: `way c${from.color}${style}` });
      svgElement(group, "path", { class: "line", d: line.path });
      svgElement(group, "path", { class: "arrow", d: line.arrow });
      if (isSelected || !crowded) {
        const priority = state.transitions.length > 1 ? `${i + 1}  ` : "";
        labels.push({ points: line.points, isSelected,
          text: priority + (transition.when || "always") });
      }
    });
  }
  drawLabels(root, labels, stops);
  for (const state of machine.states) {
    drawStop(root, state.name, stops.get(state.name), {
      isInitial: state.name === machine.initial, isSelected: state.name === selected });
  }
  return root;
}

function placeStops(states) {
  const n = states.length;
  const widths = states.map((state) => Math.max(110, state.name.length * 10 + 34));
  const widest = Math.max(110, ...widths);
  const radiusX = n < 2 ? 0 : n < 5 ? 200 : 225;
  let radiusY = n < 2 ? 0 : Math.max(200, n * 36);
  const position = (i) => {
    const angle = -Math.PI / 2 + (2 * Math.PI * i) / n;
    return [radiusX * Math.cos(angle), radiusY * Math.sin(angle)];
  };
  // Between two stops, one above the other, there must be room for a label
  const tooClose = () => states.some((_, i) => {
    const j = (i + 1) % n;
    const [x1, y1] = position(i);
    const [x2, y2] = position(j);
    return Math.abs(x1 - x2) < (widths[i] + widths[j]) / 2 + 16
      && Math.abs(y1 - y2) < STOP_HEIGHT + 34;
  });
  while (n > 1 && radiusY < 200 * n && tooClose()) radiusY += 20;

  const width = 2 * radiusX + widest + 50;
  // Room for the transitions of a state to itself, above and below the oval
  const loops = Math.max(1, ...states.map((state) =>
    state.transitions.filter(({ target }) => target === state.name).length));
  const height = 2 * radiusY + STOP_HEIGHT + 130 + loops * 52;
  const stops = new Map(states.map((state, i) => {
    const [x, y] = position(i);
    return [state.name,
      { x: width / 2 + x, y: height / 2 + y, width: widths[i], color: i % COLORS }];
  }));
  return { stops, width, height };
}

/* Point where the segment from the center of a stop to (x, y) crosses its border. */
function borderPoint(stop, x, y, gap) {
  const dx = x - stop.x;
  const dy = y - stop.y;
  const scale = Math.min(
    (stop.width / 2 + gap) / Math.max(Math.abs(dx), 1e-6),
    (STOP_HEIGHT / 2 + gap) / Math.max(Math.abs(dy), 1e-6));
  return [stop.x + dx * scale, stop.y + dy * scale];
}

/* Triangle with the tip in (x, y) that points in the direction (ux, uy). */
function arrow(x, y, ux, uy) {
  return `M${x} ${y}l${-ux * 17 - uy * 10} ${-uy * 17 + ux * 10}l${uy * 20} ${-ux * 20}z`;
}

function curvedLine(from, to, repetition) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const length = Math.hypot(dx, dy);
  // The bend is always on the same side of the direction: the line from A to B and the
  // one from B to A do not overlap
  const bend = 62 * (repetition + 1);
  const cx = (from.x + to.x) / 2 + (dy / length) * bend;
  const cy = (from.y + to.y) / 2 - (dx / length) * bend;
  const [x1, y1] = borderPoint(from, cx, cy, 0);
  const [x2, y2] = borderPoint(to, cx, cy, 3);
  const last = Math.hypot(x2 - cx, y2 - cy) || 1;
  const ux = (x2 - cx) / last;
  const uy = (y2 - cy) / last;
  return {
    path: `M${x1} ${y1}Q${cx} ${cy} ${x2 - ux * 12} ${y2 - uy * 12}`,
    arrow: arrow(x2, y2, ux, uy),
    points: LABEL_POINTS.map((t) => [
      (1 - t) ** 2 * x1 + 2 * t * (1 - t) * cx + t ** 2 * x2,
      (1 - t) ** 2 * y1 + 2 * t * (1 - t) * cy + t ** 2 * y2]),
  };
}

/* Transition of a state to itself, on the outer side of the oval. */
function loopLine(stop, repetition, middle) {
  const side = stop.y <= middle ? -1 : 1;
  const y = stop.y + (side * STOP_HEIGHT) / 2;
  const half = 26 + repetition * 9;
  const top = y + side * (48 + repetition * 26);
  const bend = top - side * 24;
  return {
    path: `M${stop.x - half} ${y}V${bend}Q${stop.x - half} ${top} ${stop.x} ${top}`
      + `T${stop.x + half} ${bend}V${y + side * 13}`,
    arrow: arrow(stop.x + half, y + side * 3, 0, -side),
    points: [[stop.x, top + side * 14]],
  };
}

/* Each label goes to the first free point of its line, or to the least covered one. */
function drawLabels(root, labels, stops) {
  const taken = [...stops.values()].map(
    (stop) => [stop.x, stop.y, stop.width / 2 + 4, STOP_HEIGHT / 2 + 4]);
  // First the selected state, then the lines with fewer points to choose from
  labels.sort((a, b) => b.isSelected - a.isSelected || a.points.length - b.points.length);
  for (const { points, text, isSelected } of labels) {
    const width = text.length * 7.9 + 14;
    const covered = ([x, y]) => taken.reduce((sum, [cx, cy, halfWidth, halfHeight]) =>
      sum + Math.max(0, halfWidth + width / 2 - Math.abs(x - cx))
        * Math.max(0, halfHeight + 12 - Math.abs(y - cy)), 0);
    const [x, y] = points.reduce(
      (best, point) => (covered(point) < covered(best) ? point : best));
    taken.push([x, y, width / 2, 11]);
    const group = svgElement(root, "g", { class: isSelected ? "label selected" : "label" });
    svgElement(group, "rect", { x: x - width / 2, y: y - 11, width, height: 22, rx: 11 });
    svgElement(group, "text", { x, y: y + 4.5 }, text);
  }
}

function drawStop(root, name, stop, { isInitial, isSelected }) {
  const group = svgElement(root, "g", {
    class: `stop c${stop.color}${isSelected ? " selected" : ""}`,
    "data-state": name,
    "data-key": `stop ${name}`,
    tabindex: 0,
    role: "button",
    "aria-pressed": isSelected,
    "aria-label": isInitial ? `${name}, initial state` : name,
  });
  svgElement(group, "rect", {
    x: stop.x - stop.width / 2, y: stop.y - STOP_HEIGHT / 2,
    width: stop.width, height: STOP_HEIGHT, rx: STOP_HEIGHT / 2 });
  svgElement(group, "text", { x: stop.x, y: stop.y + (isInitial ? -1 : 5) }, name);
  if (isInitial) {
    svgElement(group, "text", { class: "role", x: stop.x, y: stop.y + 16 }, "initial");
  }
}
