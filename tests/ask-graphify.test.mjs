import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { setTimeout as delay } from "node:timers/promises";

const require = createRequire(import.meta.url);
const { JSDOM } = require("/tmp/ask-graphify-test/node_modules/jsdom");

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const widget = readFileSync(join(root, "ask-graphify.js"), "utf8");
const TOKEN = "phc_BPqGbvsTRuoVm6ZhMYrKZ4m8Stk4KtUZMWFZgFXP59Px";

function sse(events) {
  const body = events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join("") + "data: [DONE]\n\n";
  return new Response(body, { status: 200, headers: { "content-type": "text/event-stream" } });
}

function deferred() {
  let resolve;
  const promise = new Promise((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

async function waitFor(check, label) {
  const start = Date.now();
  while (Date.now() - start < 3000) {
    const value = check();
    if (value) return value;
    await delay(20);
  }
  throw new Error("timed out waiting for " + label);
}

function createHarness(options = {}) {
  const events = [];
  const requests = [];
  const dom = new JSDOM("<!doctype html><html><body><main id=\"content\"><p>Install Graphify with the hosted app.</p></main></body></html>", {
    url: "https://docs.graphify.com/platform/overview?utm=1#top",
    pretendToBeVisual: true,
    runScripts: "outside-only",
  });
  const { window } = dom;
  window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
  window.crypto.randomUUID = () => "11111111-2222-4333-8444-555555555555";
  window.TextDecoder = TextDecoder;
  window.TextEncoder = TextEncoder;
  window.Response = Response;
  window.ReadableStream = ReadableStream;
  window.AbortController = AbortController;
  if (options.analytics !== false) {
    window.posthog = {
      __loaded: true,
      config: { token: TOKEN },
      capture(name, props, captureOptions) {
        if (options.throwOnCapture) throw new Error("analytics down");
        events.push({ name, props, options: captureOptions });
      },
      has_opted_out_capturing() {
        return Boolean(options.optedOut);
      },
    };
  }
  window.fetch = async (url, init) => {
    requests.push({ url, body: JSON.parse(init.body), signal: init.signal });
    if (options.fetch) return options.fetch(url, init, requests.length);
    return sse([{ type: "text-delta", delta: "Use the Graphify app." }]);
  };
  window.eval(widget);
  const doc = window.document;
  const launcher = doc.querySelector(".graphify-ask-launcher");
  const form = doc.querySelector(".graphify-ask-form");
  const input = doc.querySelector(".graphify-ask-form textarea");
  launcher.click();
  return { window, doc, events, requests, form, input, launcher };
}

async function submit(harness, text) {
  harness.input.value = text;
  harness.form.requestSubmit();
  await waitFor(() => !harness.doc.querySelector(".graphify-ask-panel").classList.contains("is-busy"), "answer finished");
  await waitFor(() => harness.events.filter((event) => event.name === "docs.ask_graphify.answer").length >= harness.requests.length || harness.events.length === 0, "answer event");
}

function questions(harness) {
  return harness.events.filter((event) => event.name === "docs.ask_graphify.question");
}

function answers(harness) {
  return harness.events.filter((event) => event.name === "docs.ask_graphify.answer");
}

const results = [];
async function test(name, fn) {
  try {
    await fn();
    results.push({ name, ok: true });
    console.log("ok", name);
  } catch (error) {
    results.push({ name, ok: false, error });
    console.error("fail", name);
    console.error(error);
  }
}

await test("records a typed question and a successful answer", async () => {
  const harness = createHarness();
  await submit(harness, "How do I connect a repository?");
  await waitFor(() => answers(harness).length === 1, "one answer");
  assert.equal(questions(harness).length, 1);
  assert.equal(questions(harness)[0].props.question, "How do I connect a repository?");
  assert.equal(questions(harness)[0].props.page_path, "/platform/overview");
  assert.equal(questions(harness)[0].props.is_starter, false);
  assert.equal(questions(harness)[0].props.turn_index, 1);
  assert.equal(answers(harness)[0].props.status, "success");
  assert.equal(answers(harness)[0].props.question_id, questions(harness)[0].props.question_id);
  assert.equal(answers(harness)[0].props.has_sources, false);
  assert.equal("answer" in answers(harness)[0].props, false);
  assert.equal(JSON.stringify(answers(harness)[0].props).includes("Use the Graphify app."), false);
  assert.equal(harness.requests[0].body.messages[0].parts[0].text, "How do I connect a repository?");
});

await test("marks starter questions and keeps follow-ups in order", async () => {
  const harness = createHarness();
  harness.doc.querySelector(".graphify-ask-starters button").click();
  await waitFor(() => !harness.doc.querySelector(".graphify-ask-panel").classList.contains("is-busy"), "starter finished");
  await waitFor(() => answers(harness).length === 1, "starter answer");
  assert.equal(questions(harness)[0].props.is_starter, true);
  assert.equal(questions(harness)[0].props.question, "How do I use Graphify with MCP?");
  await submit(harness, "What about GitLab?");
  await waitFor(() => answers(harness).length === 2, "follow-up answer");
  assert.equal(questions(harness)[1].props.is_starter, false);
  assert.equal(questions(harness)[1].props.turn_index, 2);
});

await test("treats a selected-text question as a normal submit", async () => {
  const harness = createHarness();
  await submit(harness, "> Install Graphify with the hosted app.\n\nWhat does this mean?");
  await waitFor(() => answers(harness).length === 1, "quoted answer");
  assert.equal(questions(harness)[0].props.is_starter, false);
  assert.match(questions(harness)[0].props.question, /What does this mean\?/);
});

await test("redacts secrets in analytics and still sends the original question", async () => {
  const harness = createHarness();
  const secret = "Contact me at reader@example.com with token=super-secret-value and Bearer abcdefghijk";
  await submit(harness, secret);
  await waitFor(() => questions(harness).length === 1, "redacted question");
  assert.equal(questions(harness)[0].props.question.includes("reader@example.com"), false);
  assert.equal(questions(harness)[0].props.question.includes("super-secret-value"), false);
  assert.equal(questions(harness)[0].props.question.includes("abcdefghijk"), false);
  assert.equal(questions(harness)[0].props.question_redacted, true);
  assert.equal(harness.requests[0].body.messages[0].parts[0].text, secret);
  assert.equal(JSON.stringify(harness.events).includes("reader@example.com"), false);
});

await test("caps the analytics copy at 1000 characters", async () => {
  const harness = createHarness();
  const long = "graphify ".repeat(200);
  await submit(harness, long);
  await waitFor(() => questions(harness).length === 1, "truncated question");
  assert.equal(Array.from(questions(harness)[0].props.question).length, 1000);
  assert.equal(questions(harness)[0].props.question_truncated, true);
  assert.equal(harness.requests[0].body.messages[0].parts[0].text, long.trim());
});

await test("records sources on a successful answer", async () => {
  const harness = createHarness({
    fetch: async () => sse([
      { type: "source-url", url: "https://docs.graphify.com/platform/overview", title: "Overview", sourceId: "S1" },
      { type: "text-delta", delta: "Open the overview." },
    ]),
  });
  await submit(harness, "Where is the overview?");
  await waitFor(() => answers(harness).length === 1, "sourced answer");
  assert.equal(answers(harness)[0].props.status, "success");
  assert.equal(answers(harness)[0].props.has_sources, true);
  assert.equal(answers(harness)[0].props.source_count, 1);
  assert.equal(answers(harness)[0].props.answer_length, "Open the overview.".length);
});

await test("records http, stream, empty, and network failures", async () => {
  const http = createHarness({ fetch: async () => new Response("nope", { status: 503 }) });
  await submit(http, "Why did indexing fail?");
  await waitFor(() => answers(http).length === 1, "http answer");
  assert.equal(answers(http)[0].props.status, "error");
  assert.equal(answers(http)[0].props.error_type, "http");
  assert.equal(answers(http)[0].props.http_status, 503);

  const stream = createHarness({ fetch: async () => sse([{ type: "error", errorText: "model failed" }]) });
  await submit(stream, "Why did the stream fail?");
  await waitFor(() => answers(stream).length === 1, "stream answer");
  assert.equal(answers(stream)[0].props.status, "error");
  assert.equal(answers(stream)[0].props.error_type, "stream");
  assert.equal(JSON.stringify(stream.events).includes("model failed"), false);

  const empty = createHarness({ fetch: async () => sse([]) });
  await submit(empty, "Why was the answer empty?");
  await waitFor(() => answers(empty).length === 1, "empty answer");
  assert.equal(answers(empty)[0].props.error_type, "empty");

  const network = createHarness({ fetch: async () => { throw new Error("offline"); } });
  await submit(network, "Why is the network down?");
  await waitFor(() => answers(network).length === 1, "network answer");
  assert.equal(answers(network)[0].props.error_type, "network");
  assert.equal(JSON.stringify(network.events).includes("offline"), false);
});

await test("records stopped when the reader closes or clears the chat", async () => {
  const gate = deferred();
  const harness = createHarness({
    fetch: async (_url, init) => {
      await Promise.race([
        gate.promise,
        new Promise((_, reject) => init.signal.addEventListener("abort", () => reject(Object.assign(new Error("aborted"), { name: "AbortError" })))),
      ]);
      return sse([{ type: "text-delta", delta: "late" }]);
    },
  });
  harness.input.value = "Please stop this answer";
  harness.form.requestSubmit();
  await waitFor(() => harness.requests.length === 1, "in-flight request");
  harness.doc.querySelector(".graphify-ask-close").click();
  await waitFor(() => answers(harness).length === 1, "close answer");
  assert.equal(answers(harness)[0].props.status, "stopped");

  const clearGate = deferred();
  const cleared = createHarness({
    fetch: async (_url, init, count) => {
      if (count > 1) return sse([{ type: "text-delta", delta: "Use the Graphify app." }]);
      await Promise.race([
        clearGate.promise,
        new Promise((_, reject) => init.signal.addEventListener("abort", () => reject(Object.assign(new Error("aborted"), { name: "AbortError" })))),
      ]);
      return sse([{ type: "text-delta", delta: "late" }]);
    },
  });
  cleared.input.value = "Please clear this answer";
  cleared.form.requestSubmit();
  await waitFor(() => cleared.requests.length === 1, "clear request");
  cleared.doc.querySelector(".graphify-ask-tools button").click();
  await waitFor(() => answers(cleared).length === 1, "clear answer");
  assert.equal(answers(cleared)[0].props.status, "stopped");
  cleared.launcher.click();
  await submit(cleared, "A new first question");
  await waitFor(() => questions(cleared).length === 2, "question after clear");
  assert.equal(questions(cleared)[1].props.turn_index, 1);
});

await test("records a stopped answer when the page is hidden", async () => {
  const gate = deferred();
  const harness = createHarness({
    fetch: async (_url, init) => {
      await Promise.race([
        gate.promise,
        new Promise((_, reject) => init.signal.addEventListener("abort", () => reject(Object.assign(new Error("aborted"), { name: "AbortError" })))),
      ]);
      return sse([{ type: "text-delta", delta: "late" }]);
    },
  });
  harness.input.value = "Question before leaving";
  harness.form.requestSubmit();
  await waitFor(() => questions(harness).length === 1, "question before hide");
  harness.window.dispatchEvent(new harness.window.Event("pagehide"));
  await waitFor(() => answers(harness).length === 1, "pagehide answer");
  assert.equal(answers(harness)[0].props.status, "stopped");
  assert.equal(answers(harness)[0].options.transport, "sendBeacon");
  gate.resolve();
  await delay(50);
  assert.equal(answers(harness).length, 1);
});

await test("keeps chatting when analytics is missing, opted out, or throws", async () => {
  const missing = createHarness({ analytics: false });
  await submit(missing, "Does the chat still work?");
  assert.match(missing.doc.querySelector(".graphify-ask-md").textContent, /Graphify app/);
  assert.equal(missing.events.length, 0);

  const opted = createHarness({ optedOut: true });
  await submit(opted, "Does opt out still answer?");
  await delay(100);
  assert.match(opted.doc.querySelector(".graphify-ask-md").textContent, /Graphify app/);
  assert.equal(opted.events.length, 0);

  const broken = createHarness({ throwOnCapture: true });
  await submit(broken, "Does a capture error still answer?");
  assert.match(broken.doc.querySelector(".graphify-ask-md").textContent, /Graphify app/);
});

await test("hides question and answer text from autocapture and shows the notice", async () => {
  const harness = createHarness();
  assert.equal(harness.doc.querySelector(".graphify-ask").classList.contains("ph-no-capture"), true);
  assert.equal(harness.doc.querySelector(".graphify-ask-disclaimer").textContent, "AI may make mistakes. Verify important information.");
  assert.match(harness.doc.querySelector(".graphify-ask-privacy").textContent, /We record questions to improve these docs/);
  assert.equal(harness.doc.querySelector(".graphify-ask-privacy a").href, "https://graphify.com/privacy");
});

const failed = results.filter((result) => !result.ok);
if (failed.length) {
  console.error(`${failed.length} failed`);
  process.exit(1);
}
console.log(`${results.length} passed`);
