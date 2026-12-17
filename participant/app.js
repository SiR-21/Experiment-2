"use strict";

(() => {
  const main = document.querySelector("#main");
  const setup = document.querySelector("#setup");
  const isPages = location.hostname.endsWith(".github.io");
  const apiOrigin = isPages ? globalThis.studyHostedApi : "";
  const mode = new URLSearchParams(location.hash.slice(1)).get("mode") === "pilot" ? "pilot" : "study";
  const minWidth = 760;
  const rows = [];
  let session;
  let plan;
  let active = null;
  let inProgress = false;
  let receipt;

  document.querySelector("#pilot-notice").hidden = mode !== "pilot";
  setup.reset();
  setup.hidden = location.protocol === "file:" || (isPages && !apiOrigin);
  const serverNotice = document.querySelector("#server-notice");
  serverNotice.hidden = !setup.hidden;
  if (isPages && !apiOrigin) serverNotice.textContent = "Online collection is being set up. Contact the organizer for the current study link.";

  function element(tag, value, className) {
    const node = document.createElement(tag);
    if (value !== undefined) node.textContent = value;
    if (className) node.className = className;
    return node;
  }

  function button(label, action, primary = false) {
    const node = element("button", label, primary ? "primary" : undefined);
    node.type = "button";
    node.addEventListener("click", action);
    return node;
  }

  function screen(kicker, title, className) {
    const panel = element("section", undefined, `panel ${className}`);
    const heading = element("h1", title);
    heading.id = "screen-title";
    heading.tabIndex = -1;
    panel.setAttribute("aria-labelledby", heading.id);
    panel.append(element("p", kicker, "eyebrow"), heading);
    main.replaceChildren(panel);
    window.scrollTo(0, 0);
    heading.focus({ preventScroll: true });
    return panel;
  }

  async function post(path, data) {
    let response;
    let result;
    try {
      response = await fetch(`${apiOrigin}${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });
      result = await response.json();
    } catch {
      throw new Error("The study server is unavailable. Ask the organizer to check it, then try again.");
    }
    if (!response.ok) throw new Error(result.error);
    return result;
  }

  function guardViewport(error) {
    const ready = window.innerWidth >= minWidth;
    error.hidden = ready;
    error.textContent = ready ? "" : "Widen the browser window on your laptop or desktop, then try again.";
    return ready;
  }

  function readiness(label, title, details, callToAction, next) {
    const panel = screen(label, title, "transition");
    for (const detail of details) panel.append(element("p", detail));
    const error = element("p", undefined, "error");
    error.setAttribute("role", "alert");
    error.hidden = true;
    panel.append(error, button(callToAction, () => {
      if (guardViewport(error)) next();
    }, true));
  }

  setup.addEventListener("submit", async event => {
    event.preventDefault();
    const submit = setup.querySelector("button[type=submit]");
    if (submit.disabled) return;
    const data = new FormData(setup);
    const error = document.querySelector("#setup-error");
    if (!guardViewport(error)) return;

    const track = data.get("comfortable") === "yes" ? "code" : "text";
    submit.disabled = true;
    const submitLabel = submit.textContent;
    submit.textContent = "Starting session…";
    let assignment;
    try {
      assignment = await post("/api/sessions", { mode, track });
    } catch (failure) {
      error.textContent = failure.message;
      error.hidden = false;
      submit.textContent = submitLabel;
      submit.disabled = false;
      return;
    }

    const { slot, participant_id, session_number } = assignment;
    receipt = assignment.receipt;
    plan = design.schedule(track, slot);
    session = {
      version: design.version, mode, participant_id, session_number, track, slot,
      sequence: plan.sequence, seed: plan.seed,
      programming_frequency: data.get("programming"),
      diff_familiarity: data.get("familiarity"),
    };
    inProgress = true;
    practiceReady(0);
  });

  function practiceReady(index) {
    const layout = plan.blocks[index].layout;
    const detail = layout === "unified"
      ? "The previous and proposed lines appear in one column. A minus sign marks a removed line and a plus sign marks an added line."
      : "The previous version is on the left and the proposed version is on the right. Changed lines have a minus or plus sign.";
    const details = [detail, "You’ll see feedback after this practice response."];
    if (index === 0 && mode === "study") details.unshift(`Session ${session.session_number} · ${session.participant_id}`);
    readiness(`Practice ${index + 1} of 2`, design.labels[layout], details, "Show practice task", () => {
      trial(scenarios.practice[index], layout, `Practice ${index + 1} of 2`, null,
        () => index === 0 ? practiceReady(1) : measuredReady(0, 0));
    });
  }

  function measuredReady(blockIndex, offset) {
    const block = plan.blocks[blockIndex];
    const number = blockIndex * 8 + offset + 1;
    const start = offset === 0;
    const details = start
      ? [`The next eight tasks use the ${design.labels[block.layout].toLowerCase()} layout.`,
         "Timing is automatic. During these tasks, you won’t see correctness feedback."]
      : ["Take a brief pause if needed. The next task is timed once it appears."];
    readiness(`Task ${number} of 16`, start ? `Block ${blockIndex + 1} of 2` : "Ready for the next task?",
      details, "Show task", () => trial(block.tasks[offset], block.layout, `Task ${number} of 16`,
        { number, block: blockIndex + 1 }, () => {
          if (offset < 7) measuredReady(blockIndex, offset + 1);
          else if (blockIndex === 0) measuredReady(1, 0);
          else finish();
        }));
  }

  function diffLine(value, state = "") {
    const node = element("div", undefined, `line ${state}`);
    const sign = element("span", { old: "−", new: "+" }[state] || " ", "sign");
    sign.setAttribute("aria-hidden", "true");
    if (state) node.append(element("span", state === "old" ? "Removed " : "Added ", "sr-only"));
    node.append(sign, element(session.track === "code" ? "code" : "span", value, "words"));
    return node;
  }

  function makeDiff(task, layout) {
    const { before, after } = scenarios.material(task, session.track);
    const diff = element("section", undefined, "diff");
    diff.setAttribute("aria-label", "Change comparison");
    if (layout === "unified") {
      diff.append(element("h2", "Unified · − Removed / + Added"));
      for (const [i, line] of before.entries()) {
        if (line === after[i]) diff.append(diffLine(line));
        else diff.append(diffLine(line, "old"), diffLine(after[i], "new"));
      }
    } else {
      const table = element("table");
      const head = table.createTHead().insertRow();
      for (const title of ["Before", "After"]) {
        const th = element("th", title);
        th.scope = "col";
        head.append(th);
      }
      const body = table.createTBody();
      for (const [i, line] of before.entries()) {
        const row = body.insertRow();
        const changed = line !== after[i];
        row.insertCell().append(diffLine(line, changed ? "old" : ""));
        row.insertCell().append(diffLine(after[i], changed ? "new" : ""));
      }
      diff.append(table);
    }
    return diff;
  }

  function trial(task, layout, label, measured, next) {
    const panel = screen(label, task.title, "trial");
    const request = element("section", undefined, "request");
    request.append(element("h2", "Change request"),
      element("p", `${task.request} Keep everything else unchanged.`));
    const prompt = element("p", "Does this modification implement the request without introducing any unintended changes?", "prompt");
    prompt.id = "trial-question";
    const responses = element("div", undefined, "responses");
    responses.setAttribute("role", "group");
    responses.setAttribute("aria-labelledby", prompt.id);
    const expected = task.extra ? "no" : "yes";
    let answered = false;

    function answer(value) {
      const ended = performance.now();
      if (answered || (measured && active?.started === undefined)) return;
      answered = true;
      const correct = Number(value === expected);
      if (measured) {
        rows.push({
          ...session, trial: measured.number, block: measured.block, scenario: task.id, layout,
          expected, answer: value, correct, rt_ms: Math.max(0, ended - active.started).toFixed(1),
          attention_lost: Number(active.attentionLost || document.hidden || !document.hasFocus()),
          resized: Number(active.resized), viewport_width: active.width, viewport_height: active.height,
        });
        active = null;
        next();
      } else {
        for (const choice of responses.children) choice.disabled = true;
        const message = element("section", undefined, "callout feedback");
        message.tabIndex = -1;
        message.append(element("h2", `Answer: ${expected === "yes" ? "Yes" : "No"}`),
          element("p", task.feedback), button("Continue", next, true));
        panel.append(message);
        message.focus();
      }
    }

    for (const value of ["yes", "no"]) {
      const choice = button(value === "yes" ? "Yes" : "No", () => answer(value));
      choice.disabled = Boolean(measured);
      responses.append(choice);
    }
    panel.append(request, makeDiff(task, layout), prompt, responses);

    if (measured) {
      active = { attentionLost: false, resized: false };
      requestAnimationFrame(() => {
        active.width = window.innerWidth;
        active.height = window.innerHeight;
        active.attentionLost ||= document.hidden || !document.hasFocus();
        active.resized ||= active.width < minWidth;
        active.started = performance.now();
        for (const choice of responses.children) choice.disabled = false;
      });
    }
  }

  document.addEventListener("visibilitychange", () => {
    if (active && document.hidden) active.attentionLost = true;
  });
  window.addEventListener("blur", () => {
    if (active) active.attentionLost = true;
  });
  window.addEventListener("resize", () => {
    if (active) active.resized = true;
  });
  window.addEventListener("beforeunload", event => {
    if (!inProgress) return;
    event.preventDefault();
    event.returnValue = "";
  });

  function finish() {
    const panel = screen(mode === "pilot" ? "Pilot complete" : "Session complete",
      "Thank you for taking part", "transition");
    if (mode === "study") panel.append(element("p", `Session ${session.session_number} · ${session.participant_id}`));
    const status = element("p");
    status.setAttribute("role", "status");
    const retry = button("Retry saving", save, true);
    const next = button(mode === "pilot" ? "Start another pilot" : "Start next participant", () => location.reload(), true);
    next.hidden = true;
    panel.append(status, retry, next);
    save();

    async function save() {
      retry.hidden = true;
      status.classList.remove("error");
      status.textContent = "Saving your responses…";
      try {
        await post("/api/responses", { rows, receipt });
        inProgress = false;
        status.textContent = "Your responses have been saved.";
        next.hidden = false;
      } catch (error) {
        status.textContent = error.message;
        status.classList.add("error");
        retry.hidden = false;
      }
    }
  }
})();
