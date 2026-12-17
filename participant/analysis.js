"use strict";

const statusLine = document.querySelector("#analysis-status");
const errorLine = document.querySelector("#analysis-error");
const intakeNotes = document.querySelector("#intake-notes");
const results = document.querySelector("#analysis-results");
const refresh = document.querySelector("#refresh-analysis");
const layoutNames = { unified: "Unified", side_by_side: "Side by side" };
const decimal = new Intl.NumberFormat("en", { maximumFractionDigits: 2 });
const signedDecimal = new Intl.NumberFormat("en", { maximumFractionDigits: 2, signDisplay: "exceptZero" });
const chartData = new WeakMap();
const chartObserver = new ResizeObserver(entries => {
  for (const { target } of entries) drawPairs(target, chartData.get(target));
});

function amount(value, unit = "", format = decimal) {
  return value == null ? "—" : `${format.format(value)}${unit}`;
}

function interval(range, unit) {
  return range ? `${amount(range[0], "", signedDecimal)} to ${amount(range[1], unit, signedDecimal)}` : "—";
}

function pValue(value) {
  if (value == null) return "—";
  return value < 0.0001 ? "< 0.0001" : value.toFixed(4);
}

function quantity(count, label) {
  return `${count} ${label}${count === 1 ? "" : "s"}`;
}

function addRow(body, heading, cells) {
  const row = body.insertRow();
  const label = document.createElement("th");
  label.scope = "row";
  label.textContent = heading;
  row.append(label);
  for (const cell of cells) row.insertCell().textContent = cell;
}

function outcomeCard(measure, outcome) {
  const { summary, pairs } = outcome;
  const accuracy = measure === "accuracy";
  const title = accuracy ? "Accuracy" : "Response time";
  const unit = accuracy ? "%" : " s";
  const effectUnit = accuracy ? " pp" : " s";
  const card = document.querySelector("#outcome-card").content.firstElementChild.cloneNode(true);
  card.querySelector("h2").textContent = title;
  card.querySelector("[data-pairs]").textContent = quantity(pairs.length, "pair");
  card.querySelector("[data-rule]").textContent = accuracy
    ? "Percent correct across all scored trials. Higher is better."
    : "Participant median of eligible correct responses. Lower is faster.";

  const canvas = card.querySelector("canvas");
  if (pairs.length) {
    canvas.setAttribute("aria-label", `${title} paired plot for ${pairs.length} participants. Layout statistics follow below.`);
    chartData.set(canvas, { pairs, accuracy });
    chartObserver.observe(canvas);
  } else {
    canvas.hidden = true;
    card.querySelector("figcaption").hidden = true;
    const empty = card.querySelector(".chart-empty");
    empty.textContent = "No participants meet the timing-pair criteria yet.";
    empty.hidden = false;
  }

  card.querySelector("caption").textContent = `${title} by layout`;
  const layoutRows = card.querySelector("[data-layout-values]");
  for (const [key, name] of Object.entries(layoutNames)) {
    addRow(layoutRows, name, [amount(summary?.[`${key}_mean`], unit), amount(summary?.[`${key}_sd`], unit)]);
  }
  card.querySelector("[data-effect]").textContent = amount(summary?.difference, effectUnit, signedDecimal);
  card.querySelector("[data-interval]").textContent = interval(summary?.interval, effectUnit);
  card.querySelector("[data-p]").textContent = pValue(outcome.p);
  card.querySelector("[data-adjusted-p]").textContent = pValue(outcome.adjusted_p);
  return card;
}

function drawPairs(canvas, { pairs, accuracy }) {
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (!width || !height) return;
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const context = canvas.getContext("2d");
  if (!context) return;
  context.scale(scale, scale);

  const left = 46;
  const right = width - 16;
  const top = 17;
  const bottom = height - 28;
  const centers = [left + (right - left) * 0.25, left + (right - left) * 0.75];
  const largest = Math.max(...pairs.flat());
  const step = accuracy ? 25 : [0.25, 0.5, 1, 2, 5, 10, 15].find(value => value * 4 >= largest);
  const y = value => bottom - value / (step * 4) * (bottom - top);
  const colors = ["#2455ad", "#127561"];
  context.font = "12px system-ui";
  context.lineWidth = 1;
  context.textBaseline = "middle";
  context.textAlign = "right";
  for (let i = 0; i <= 4; i++) {
    const value = step * i;
    context.beginPath();
    context.strokeStyle = "#dbe4ee";
    context.moveTo(left, y(value));
    context.lineTo(right, y(value));
    context.stroke();
    context.fillStyle = "#54657a";
    context.fillText(amount(value, accuracy ? "%" : " s"), left - 7, y(value));
  }

  pairs.forEach(([unified, side], index) => {
    const jitter = ((index * 0.61803398875) % 1 - 0.5) * 22;
    const x = centers.map(center => center + jitter);
    const points = [y(unified), y(side)];
    context.beginPath();
    context.strokeStyle = "#63799366";
    context.moveTo(x[0], points[0]);
    context.lineTo(x[1], points[1]);
    context.stroke();
    points.forEach((point, layout) => {
      context.beginPath();
      context.arc(x[layout], point, 3, 0, Math.PI * 2);
      context.fillStyle = colors[layout];
      context.fill();
      context.strokeStyle = "white";
      context.stroke();
    });
  });

  context.font = "600 12px system-ui";
  context.textAlign = "center";
  Object.values(layoutNames).forEach((label, index) => {
    context.fillStyle = colors[index];
    context.fillText(label, centers[index], bottom + 17);
  });
}

function showAnalysis(data) {
  const count = data.tracks.code + data.tracks.text;
  statusLine.textContent = count
    ? `${quantity(count, "completed session")} · ${data.tracks.code} Code · ${data.tracks.text} Text`
    : "No completed study sessions yet.";
  const skipped = [
    [data.intake.pilots, "pilot session", "excluded"],
    [data.intake.invalid_sessions, "invalid session", "excluded"],
    [data.intake.colliding_sessions, "session", "with reused slots excluded"],
    [data.intake.duplicate_rows, "duplicate row", "removed"],
  ].filter(([total]) => total).map(([total, label, action]) => `${quantity(total, label)} ${action}`);
  intakeNotes.textContent = skipped.join(" · ");
  intakeNotes.hidden = skipped.length === 0;
  results.hidden = count === 0;
  chartObserver.disconnect();
  if (!count) return;

  const cards = Object.entries(data.outcomes).map(([measure, outcome]) => outcomeCard(measure, outcome));
  document.querySelector("#outcomes").replaceChildren(...cards);
  const { min_ms: min, max_ms: max, minimum_per_layout: minimum } = data.timing_rules;
  const maxSeconds = max / 1000;
  document.querySelector("#timing-rules").textContent =
    `Incorrect answers count as errors for accuracy. Timing exclusions are counted in order by the first rule that applies. The rules exclude incorrect answers, interruptions (lost focus, hidden tab, or resized window), responses under ${min} ms, and responses over ${maxSeconds} s. A timing pair requires at least ${minimum} eligible correct responses in each layout.`;
  const exclusions = document.querySelector("#timing-exclusions");
  exclusions.replaceChildren();
  const timingLabels = {
    incorrect: "Incorrect", interrupted: "Interrupted", short: `Under ${min} ms`,
    long: `Over ${maxSeconds} s`, eligible: "Eligible",
  };
  for (const [key, label] of Object.entries(timingLabels)) {
    addRow(exclusions, label, data.exclusions.map(({ counts }) => counts[key] ?? 0));
  }

  const sensitivity = data.sensitivity;
  const uncapped = `This comparison keeps the other timing rules and removes the ${maxSeconds}-second cap.`;
  document.querySelector("#timing-sensitivity").textContent = sensitivity
    ? `${uncapped} The mean paired change is ${amount(sensitivity.difference, " s", signedDecimal)} across ${quantity(sensitivity.n, "pair")}. ${sensitivity.interval ? `The 95% interval is ${interval(sensitivity.interval, " s")}.` : "A 95% interval requires at least two pairs."}`
    : `${uncapped} There are no eligible timing pairs.`;
}

async function loadAnalysis() {
  refresh.disabled = true;
  statusLine.textContent = "Reading the saved responses…";
  errorLine.hidden = true;
  try {
    const response = await fetch("/api/analysis", { cache: "no-store" });
    if (!response.ok) throw new Error("The study server could not load the analysis.");
    const data = await response.json();
    if (data.intake.unreadable_files) throw new Error("The saved CSV could not be read or did not match the study format.");
    showAnalysis(data);
  } catch (error) {
    statusLine.textContent = "";
    intakeNotes.hidden = true;
    results.hidden = true;
    errorLine.textContent = error.message;
    errorLine.hidden = false;
  } finally {
    refresh.disabled = false;
  }
}

refresh.addEventListener("click", loadAnalysis);
loadAnalysis();
