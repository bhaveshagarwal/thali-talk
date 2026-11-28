"use strict";

const byId = (id) => document.getElementById(id);
const ui = Object.fromEntries([
  "mic", "prompt", "example", "sample", "sound", "status", "reset", "transcript",
  "results", "constraints", "options", "recipe", "ingredients", "steps", "copy",
  "typing", "read-recipe", "text-form", "text-input", "transcript-label",
  "transcript-text", "recipe-title", "recipe-meta", "chat-log", "history", "reply", "recipe-nutrition",
  "edit-transcript", "language", "stop-reading",
].map((id) => [id, byId(id)]));

const START = "“Dinner for two. We have paneer and palak. No onion or garlic.”";
const HINGLISH = "“Aaj dinner ke liye paneer aur palak hai.”";
const CLIP_LIMIT = 15_000;
const PERMISSION_WAIT_LIMIT = 15_000;
const MIC_RETRY_KEY = "thali-talk-retry-microphone";
const isDesktopFirefox = navigator.userAgent.includes("Firefox/") && !navigator.userAgent.includes("Android");
const state = {
  version: 0,
  phase: "ready",
  recorder: null,
  micAttempt: 0,
  permissionTimer: null,
  permissionRequest: null,
  timer: null,
  options: [],
  servings: 2,
  card: null,
  controller: null,
  sampleOptions: false,
};

function report(message, error = false) {
  ui.status.textContent = error ? "" : message;
  if (error) showReply(message);
}

function phase(next) {
  state.phase = next;
  const recording = next === "recording";
  const connecting = next === "connecting";
  const waiting = connecting || next === "processing";
  ui.mic.disabled = next === "processing";
  ui.mic.dataset.pending = String(connecting);
  ui.mic.setAttribute("aria-pressed", String(recording));
  ui.mic.setAttribute("aria-label", connecting ? "Cancel microphone request" : recording ? "Stop recording" : "Start recording");
  const busy = recording || next === "processing";
  ui.sample.disabled = busy;
  ui.language.disabled = recording || waiting;
  ui["edit-transcript"].disabled = busy;
  ui["text-form"].querySelector("button").disabled = busy;
  ui.options.querySelectorAll("button").forEach((button) => {
    button.disabled = busy;
  });
}

function describePrompt() {
  const choosing = state.options.length > 0 && !state.card;
  ui.prompt.textContent = choosing ? "Speak an option number" : "Speak your dinner request";
  const hindi = ui.language.value === "hi";
  const example = hindi
    ? (state.options.length > 1 ? "“Doosra option.”" : "“Pehla option.”")
    : (state.options.length > 1 ? "“Option two.” You can also say “Start over.”" : "“Option one.” You can also say “Start over.”");
  ui.example.textContent = choosing ? example : (hindi ? HINGLISH : START);
  ui.sample.textContent = choosing && state.sampleOptions
    ? "Try sample voice choice" : "Try sample recording";
}

let speechContext;
let speechRequest;
let speechSource;

function unlockSpeech() {
  try {
    speechContext ??= new AudioContext();
    if (speechContext.state === "suspended") speechContext.resume().catch(() => {});
  } catch {
    // The transcript and recipe remain usable in browsers without Web Audio.
  }
}

function setReading(active) {
  ui["read-recipe"].disabled = active;
  ui["stop-reading"].hidden = !active;
}

function cancelSpeech() {
  setReading(false);
  speechRequest?.abort();
  speechRequest = null;
  if (speechSource) {
    speechSource.stop();
    speechSource = null;
  }
}

async function say(message, manual = false) {
  if ((!ui.sound.checked && !manual) || !speechContext) return;
  cancelSpeech();
  const controller = new AbortController();
  speechRequest = controller;
  if (manual) setReading(true);
  const deadline = setTimeout(() => controller.abort(), 15_000);
  try {
    const response = await fetch("/api/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: message }),
      signal: controller.signal,
    });
    if (!response.ok) throw new Error("Read-aloud voice is unavailable.");
    const audio = await speechContext.decodeAudioData(await response.arrayBuffer());
    if (speechRequest !== controller) return;
    const source = speechContext.createBufferSource();
    source.buffer = audio;
    source.connect(speechContext.destination);
    source.addEventListener("ended", () => {
      source.disconnect();
      if (speechSource === source) {
        speechSource = null;
        setReading(false);
      }
    });
    source.start();
    speechSource = source;
  } catch {
    if (manual && speechRequest === controller) {
      setReading(false);
      report("Read-aloud audio is unavailable. You can follow the recipe in chat.", true);
    }
  } finally {
    clearTimeout(deadline);
    if (speechRequest === controller) speechRequest = null;
  }
}

function leaveRecording() {
  clearTimeout(state.timer);
  state.timer = null;
  if (!state.recorder) return;
  if (state.recorder.state === "recording") {
    state.recorder.stop();
    phase("processing");
  }
  state.recorder.stream.getTracks().forEach((track) => track.stop());
  state.recorder = null;
}

function clearResults() {
  state.options = [];
  state.card = null;
  state.sampleOptions = false;
  ui.options.replaceChildren();
  ui.results.hidden = true;
  ui.recipe.hidden = true;
}

function reset() {
  state.version += 1;
  invalidateMicrophoneRequest();
  state.controller?.abort();
  state.controller = null;
  leaveRecording();
  cancelSpeech();
  clearResults();
  ui.history.querySelectorAll(".archived").forEach((message) => message.remove());
  ui["chat-log"].scrollTop = 0;
  ui.transcript.hidden = true;
  ui.reply.hidden = true;
  ui.typing.open = false;
  ui.reset.hidden = true;
  ui["text-input"].value = "";
  phase("ready");
  describePrompt();
  report("");
}

async function request(path, options, signal) {
  const response = await fetch(path, { ...options, signal });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "Something went wrong. Please try again.");
  }
  return response.json();
}

async function runTurn(action) {
  if (state.phase === "connecting") invalidateMicrophoneRequest();
  cancelSpeech();
  unlockSpeech();
  const version = state.version;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 28_000);
  state.controller = controller;
  ui.reset.hidden = false;
  phase("processing");
  report("One moment…");
  try {
    await action(controller.signal, version);
  } catch (error) {
    if (state.version !== version) return;
    report(error.name === "AbortError"
      ? "The request took too long. Please try again."
      : error.message === "Failed to fetch"
        ? "The app could not reach the server. Try again when it is ready."
        : error.message, true);
  } finally {
    clearTimeout(timer);
    if (state.version === version) {
      state.controller = null;
      phase("ready");
    }
  }
}

function revealMessage(element, previous) {
  const log = ui["chat-log"];
  const message = element.getBoundingClientRect();
  const frame = log.getBoundingClientRect();
  const pairTop = previous?.getBoundingClientRect().top ?? message.top;
  const fitsTogether = message.bottom - pairTop <= log.clientHeight - 24;
  const top = fitsTogether ? pairTop : message.top;
  if (message.bottom > frame.bottom - 12 || top < frame.top + 12) {
    log.scrollTop += top - frame.top - 12;
  }
}

function archiveAssistant(element, text) {
  if (element.hidden) return;
  const bubble = makeElement("div", "", "bubble assistant archived");
  bubble.append(makeElement("p", text));
  element.before(bubble);
  element.hidden = true;
}

function archiveOptions() {
  archiveAssistant(ui.results, `Dinner options · ${state.options.map((item) => item.name).join(", ")}.`);
}

function archiveRecipe() {
  if (!state.card) return;
  archiveAssistant(ui.recipe, `${state.card.name} · ${ui["recipe-meta"].textContent}.`);
}

function showTranscript(text, source) {
  if (!ui.transcript.hidden) {
    const previous = makeElement("div", "", "bubble outgoing archived");
    previous.append(makeElement("span", ui["transcript-label"].textContent));
    previous.append(makeElement("p", ui["transcript-text"].textContent));
    ui.transcript.before(previous);
  }
  const replyText = ui.reply.firstChild?.textContent ?? "";
  archiveAssistant(ui.reply, replyText);
  ui.history.append(ui.transcript, ui.reply);
  ui["edit-transcript"].hidden = source !== "voice" && source !== "sample";
  ui["transcript-label"].textContent = {
    sample: "Sample recording transcript",
    typed: "Your message",
    voice: "What I heard",
    tap: "Your selection",
  }[source];
  ui["transcript-text"].textContent = text;
  ui.transcript.hidden = false;
  revealMessage(ui.transcript);
}

function showReply(message) {
  ui.reply.textContent = message;
  ui.reply.hidden = false;
  const previous = ui.reply.previousElementSibling;
  revealMessage(ui.reply, previous === ui.transcript && !previous.hidden ? previous : undefined);
}

function nutritionText(nutrition) {
  return `About ${nutrition.kcal_per_serving} kcal · ${nutrition.protein_g_per_serving} g protein per serving`;
}

function constraintText(turn) {
  const pieces = [`${turn.servings} ${turn.servings === 1 ? "serving" : "servings"}`];
  if (turn.pantry.length) pieces.push(`Have ${turn.pantry.join(", ")}`);
  if (turn.excluded.length) pieces.push(`Skip ${turn.excluded.join(", ")}`);
  return pieces.join(" · ");
}

function makeElement(tag, text, className = "") {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

function showOptions(turn, source) {
  state.options = turn.options;
  state.servings = turn.servings;
  state.sampleOptions = source === "sample";
  ui.constraints.textContent = constraintText(turn);
  state.options.forEach((item, index) => {
    const li = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "option";
    button.setAttribute("aria-pressed", "false");
    button.append(makeElement("span", `Option ${index + 1} · ${item.minutes} min`, "ordinal"));
    button.append(makeElement("strong", item.name));
    button.append(makeElement("span", nutritionText(item.nutrition), "nutrition"));
    button.append(makeElement("span", `Uses ${item.matches.join(", ")}.`));
    button.append(makeElement("span", item.missing.length ? `Also needs ${item.missing.join(", ")}.` : "Just add pantry staples as needed."));
    button.addEventListener("click", () => {
      showTranscript(`Option ${index + 1}`, "tap");
      runTurn((signal, version) => selectOption(index + 1, signal, version));
    });
    li.append(button);
    ui.options.append(li);
  });
  ui.results.hidden = false;
  ui.reply.before(ui.results);
  revealMessage(ui.results, ui.transcript);
  describePrompt();
  report("Say an option number or choose a dish below.");
  say(state.options.map((item, i) => `Option ${i + 1}, ${item.name}, about ${item.minutes} minutes.`).join(" ") +
    " Say an option number.");
}

function ingredientText(item) {
  return `${item.grams} g ${item.name}${item.prep ? ` (${item.prep})` : ""}`;
}

function showRecipe(card, choice) {
  archiveOptions();
  archiveRecipe();
  state.card = card;
  ui["recipe-title"].textContent = card.name;
  ui["recipe-meta"].textContent = `${card.minutes} min · ${card.servings} ${card.servings === 1 ? "serving" : "servings"}`;
  ui["recipe-nutrition"].textContent = nutritionText(card.nutrition);
  ui.ingredients.replaceChildren(...card.ingredients.map((item) => makeElement("li", ingredientText(item))));
  ui.steps.replaceChildren(...card.steps.map((step) => makeElement("li", step)));
  ui.options.querySelectorAll("button").forEach((button, index) => {
    button.setAttribute("aria-pressed", String(index + 1 === choice));
  });
  ui.recipe.hidden = false;
  ui.reply.before(ui.recipe);
  ui["recipe-title"].focus({ preventScroll: true });
  revealMessage(ui.recipe);
  describePrompt();
  report(`${card.name} is ready to read or copy.`);
  say(`${card.name}. About ${card.minutes} minutes and ${card.nutrition.kcal_per_serving} calories per serving.`);
}

async function selectOption(choice, signal, version) {
  const item = state.options[choice - 1];
  if (!item) {
    const message = state.options.length
      ? `Choose an option from 1 to ${state.options.length}.`
      : "Speak a dinner request first.";
    report(message, true);
    say(message);
    return;
  }
  const card = await request(`/api/recipes/${encodeURIComponent(item.id)}?servings=${state.servings}`, {}, signal);
  if (version === state.version) showRecipe(card, choice);
}

async function applyTurn(result, source, signal, version) {
  if (version !== state.version) return;
  const turn = result.turn;
  if (["options", "clarify", "no_matches"].includes(turn.kind)) {
    archiveOptions();
    archiveRecipe();
    clearResults();
  }
  showTranscript(result.text, source);
  if (turn.kind === "reset") {
    reset();
    say("What would you like for dinner?");
  } else if (turn.kind === "choice") {
    await selectOption(turn.number, signal, version);
  } else if (turn.kind === "options") {
    showOptions(turn, source);
  } else if (turn.kind === "nutrition") {
    ui.status.textContent = "";
    const selected = state.card;
    const card = turn.recipe_id && turn.recipe_id !== selected?.id
      ? await request(`/api/recipes/${encodeURIComponent(turn.recipe_id)}`, {}, signal)
      : selected;
    if (version !== state.version) return;
    const message = card
      ? `${card.name} has about ${card.nutrition.kcal_total} calories and ${card.nutrition.protein_g_total} grams of protein in the full recipe for ${card.servings}. Per serving, that’s about ${card.nutrition.kcal_per_serving} calories and ${card.nutrition.protein_g_per_serving} grams of protein.`
      : "Choose a recipe first and I can tell you its estimated calories and protein.";
    showReply(message);
    say(message);
  } else {
    describePrompt();
    const alternatives = turn.excluded && ["spinach", "paneer", "tomato", "potato"]
      .filter((ingredient) => !turn.excluded.includes(ingredient))
      .map((ingredient) => ingredient === "spinach" ? "palak" : ingredient);
    const hint = alternatives?.length ? ` Try adding ${alternatives.slice(0, 3).join(", ")}.` : "";
    const message = turn.message || `My recipe list has no match for those ingredients and exclusions.${hint}`;
    report(message, true);
    say(message);
  }
}

async function processAudio(blob, source, signal, version) {
  const choosing = Boolean(state.options.length && !state.card);
  const language = source === "sample" ? "en" : ui.language.value;
  const result = await request(`/api/transcribe?choosing=${choosing}&language=${language}`, {
    method: "POST",
    headers: { "Content-Type": blob.type || "audio/webm" },
    body: blob,
  }, signal);
  await applyTurn(result, source, signal, version);
}

function invalidateMicrophoneRequest() {
  clearTimeout(state.permissionTimer);
  state.permissionTimer = null;
  state.micAttempt += 1;
}

function reloadAndRetryMicrophone() {
  try {
    sessionStorage.setItem(MIC_RETRY_KEY, "1");
  } catch {
    // If storage is unavailable, the user can tap the microphone after reloading.
  }
  window.location.reload();
}

function showMicrophoneHelp(message, { reload = false, steps } = {}) {
  report(message, true);
  const controls = makeElement("div", "", "mic-recovery");
  const retry = makeElement("button", reload ? "Reload and retry microphone" : "Retry microphone", "secondary");
  retry.type = "button";
  retry.addEventListener("click", reload ? reloadAndRetryMicrophone : toggleMic);
  const permissionSteps = isDesktopFirefox
    ? "If Firefox still shows a block, click the permissions icon beside the web address and click × next to Use the microphone. Then tap the microphone in chat."
    : "If the browser has saved a block, open the site controls beside the web address and set Microphone to Allow or Ask.";
  if (reload) controls.append(makeElement("p", "Reloading starts a fresh chat and asks for the microphone again."));
  controls.append(makeElement("p", steps ?? permissionSteps), retry);
  ui.reply.append(controls);
  revealMessage(ui.reply);
}

function isMicrophoneDeviceError(error) {
  return ["NotFoundError", "OverconstrainedError", "NotReadableError", "AbortError"].includes(error.name);
}

function microphoneError(error) {
  if (error.name === "NotAllowedError" || error.name === "SecurityError") {
    showMicrophoneHelp("Microphone access is blocked. You can retry, use a sample recording, or type.", {
      reload: isDesktopFirefox,
    });
  } else if (isMicrophoneDeviceError(error)) {
    const missing = error.name === "NotFoundError" || error.name === "OverconstrainedError";
    const steps = navigator.userAgent.includes("Macintosh")
      ? "Check System Settings → Privacy & Security → Microphone for your browser, then check that your microphone appears under Sound → Input. Tap Retry microphone."
      : "In your device’s sound settings, choose a microphone and check that your browser has microphone access. Then retry.";
    showMicrophoneHelp(missing
      ? "Your browser couldn’t find a microphone. You can still use a sample recording or type."
      : "Your browser found a microphone but couldn’t open it. Close any other app using it and retry.", { steps });
  } else {
    report("The microphone could not start. Check your device or try the sample recording.", true);
  }
}

async function openMicrophone(isCurrent) {
  const media = navigator.mediaDevices;
  try {
    return await media.getUserMedia({ audio: true });
  } catch (error) {
    if (!isMicrophoneDeviceError(error) || !isCurrent()) throw error;
    // Browsers may omit device IDs until the site has microphone permission.
    const devices = await media.enumerateDevices().catch(() => []);
    const input = devices.find(({ kind, deviceId }) =>
      kind === "audioinput" && deviceId && deviceId !== "default" && deviceId !== "communications");
    if (!input || !isCurrent()) throw error;
    return media.getUserMedia({ audio: { deviceId: { exact: input.deviceId } } });
  }
}

async function toggleMic() {
  if (state.phase === "connecting") {
    invalidateMicrophoneRequest();
    phase("ready");
    showMicrophoneHelp("Microphone request canceled. You can enter a request or use the sample.", {
      reload: Boolean(state.permissionRequest),
    });
    return;
  }
  if (state.phase === "recording") {
    leaveRecording();
    return;
  }
  if (state.phase !== "ready") return;
  if (!window.isSecureContext) {
    report("For live recording, open Thali Talk using localhost on the computer running Docker, or use an HTTPS link on another device. You can also try the sample recording or type.", true);
    return;
  }
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
    report("This browser does not support live recording on this page. Try a sample recording or type.", true);
    return;
  }
  if (state.permissionRequest) {
    showMicrophoneHelp("The browser still has a microphone request open. Check the prompt or start a fresh chat.", { reload: true });
    return;
  }
  cancelSpeech();
  unlockSpeech();
  const version = state.version;
  const attempt = ++state.micAttempt;
  const isCurrent = () => version === state.version && attempt === state.micAttempt;
  let request;
  let stream;
  if (ui.reply.querySelector(".mic-recovery")) ui.reply.hidden = true;
  ui.reset.hidden = false;
  phase("connecting");
  report("Look for a microphone prompt near the web address. Tap the mic again to cancel.");
  state.permissionTimer = setTimeout(() => {
    invalidateMicrophoneRequest();
    phase("ready");
    showMicrophoneHelp("The browser is still waiting for a microphone decision. You can keep typing or use a sample.", { reload: true });
  }, PERMISSION_WAIT_LIMIT);
  try {
    request = openMicrophone(isCurrent);
    state.permissionRequest = request;
    stream = await request;
    if (!isCurrent()) {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    if (!stream.getAudioTracks().some((track) => track.readyState === "live")) {
      throw new DOMException("No live audio track", "NotFoundError");
    }
    const formats = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4"];
    const mimeType = formats.find((format) => MediaRecorder.isTypeSupported(format));
    const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    const chunks = [];
    let failed = false;
    recorder.addEventListener("dataavailable", (event) => {
      if (event.data.size) chunks.push(event.data);
    });
    recorder.addEventListener("error", () => {
      failed = true;
      if (version !== state.version) return;
      leaveRecording();
      phase("ready");
      report("The recording stopped unexpectedly. Try your microphone again.", true);
    });
    recorder.addEventListener("stop", () => {
      stream.getTracks().forEach((track) => track.stop());
      if (failed || version !== state.version) return;
      const blob = new Blob(chunks, { type: recorder.mimeType || chunks[0]?.type });
      runTurn((signal, currentVersion) => processAudio(blob, "voice", signal, currentVersion));
    });
    state.recorder = recorder;
    recorder.start();
    state.timer = setTimeout(leaveRecording, CLIP_LIMIT);
    phase("recording");
    report("Listening. Press the microphone again when you finish.");
  } catch (error) {
    stream?.getTracks().forEach((track) => track.stop());
    if (!isCurrent()) return;
    leaveRecording();
    phase("ready");
    microphoneError(error);
  } finally {
    if (request && state.permissionRequest === request) state.permissionRequest = null;
    if (attempt === state.micAttempt) {
      clearTimeout(state.permissionTimer);
      state.permissionTimer = null;
    }
  }
}

ui.mic.addEventListener("click", toggleMic);
ui.reset.addEventListener("click", reset);
ui.language.addEventListener("change", describePrompt);
ui["edit-transcript"].addEventListener("click", () => {
  ui.typing.open = true;
  ui["text-input"].value = ui["transcript-text"].textContent;
  ui["text-input"].focus();
  ui["text-input"].select();
});
ui.sample.addEventListener("click", () => {
  cancelSpeech();
  const sample = state.sampleOptions && state.options.length && !state.card ? "choice" : "dinner";
  runTurn(async (signal, version) => {
    const response = await fetch(`/static/audio/${sample}.wav`, { signal });
    if (!response.ok) throw new Error("The sample recording is unavailable.");
    const audio = await response.blob();
    await processAudio(new Blob([audio], { type: "audio/wav" }), "sample", signal, version);
  });
});
ui["text-form"].addEventListener("submit", (event) => {
  event.preventDefault();
  const text = ui["text-input"].value.trim();
  if ((state.phase !== "ready" && state.phase !== "connecting") || !text) return;
  ui["text-input"].value = "";
  runTurn(async (signal, version) => {
    const turn = await request("/api/interpret", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }),
    }, signal);
    await applyTurn({ text, turn }, "typed", signal, version);
  });
});
ui.sound.addEventListener("change", () => { if (!ui.sound.checked) cancelSpeech(); });
ui["stop-reading"].addEventListener("click", () => {
  cancelSpeech();
  ui["read-recipe"].focus();
});
ui["read-recipe"].addEventListener("click", () => {
  const card = state.card;
  if (!card) return;
  const ingredients = card.ingredients.map((item) =>
    `${item.grams} grams of ${item.name}${item.prep ? `, ${item.prep}` : ""}`
  ).join(". ");
  const method = card.steps.map((step, i) => `Step ${i + 1}. ${step}`).join(" ");
  unlockSpeech();
  say(`${card.name}, for ${card.servings}. Ingredients. ${ingredients}. Method. ${method}`, true);
});
ui.copy.addEventListener("click", async () => {
  const card = state.card;
  if (!card) return;
  const text = [
    `*${card.name}* (${ui["recipe-meta"].textContent})`,
    nutritionText(card.nutrition),
    "",
    "*Ingredients*",
    ...card.ingredients.map((item) => `- ${ingredientText(item)}`),
    "",
    "*Method*",
    ...card.steps.map((step, i) => `${i + 1}. ${step}`),
  ].join("\n");
  try {
    await navigator.clipboard.writeText(text);
    report("Recipe copied. Paste it into WhatsApp or notes.");
  } catch {
    report("Clipboard access was unavailable. You can select and copy the recipe on screen.", true);
  }
});
window.addEventListener("pagehide", reset);

try {
  if (sessionStorage.getItem(MIC_RETRY_KEY) === "1") {
    sessionStorage.removeItem(MIC_RETRY_KEY);
    toggleMic();
  }
} catch {
  // The microphone button remains available when session storage is disabled.
}
