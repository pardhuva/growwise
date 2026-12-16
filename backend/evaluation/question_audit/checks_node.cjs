// Run the JavaScript, Node.js and Express answers. Needs Express installed.
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { Writable } = require("node:stream");
const { execFileSync } = require("node:child_process");
const express = require("express");

const results = {};
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const script = (code, env = {}) =>
  execFileSync(process.execPath, ["-e", code], { env: { ...process.env, ...env } })
    .toString().trim().split(/\s+/).join(",");

async function main() {
  let letVisible = true;
  (function () {
    if (true) { var a = 1; let b = 2; }
    results[43] = a === 1;
    try { b; } catch { letVisible = false; }
  })();
  results[43] = results[43] && !letVisible;

  async function f() { return 5; }
  results[44] = f() instanceof Promise && (await f()) === 5;
  results[45] = script("for (var i = 0; i < 3; i++) setTimeout(() => console.log(i));") === "3,3,3";
  results[46] = script("console.log(typeof process.env.PORT)", { PORT: "3000" }) === "string";

  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "audit-"));
  fs.writeFileSync(path.join(folder, "db.js"), "globalThis.loads = (globalThis.loads || 0) + 1; module.exports = {};");
  for (const name of ["a", "b"]) fs.writeFileSync(path.join(folder, `${name}.js`), "module.exports = require('./db');");
  results[47] = require(path.join(folder, "a.js")) === require(path.join(folder, "b.js")) && globalThis.loads === 1;
  fs.rmSync(folder, { recursive: true });

  const slow = new Writable({ highWaterMark: 1, write(_chunk, _enc, done) { setTimeout(done, 5); } });
  const wasFull = slow.write("xx") === false;
  results[48] = wasFull && (await Promise.race([new Promise((r) => slow.once("drain", () => r(true))), wait(2000)])) === true;

  const started = performance.now();
  let ranAfter;
  setTimeout(() => { ranAfter = performance.now() - started; }, 100);
  while (performance.now() - started < 300);
  await wait(50);
  results[52] = ranAfter >= 300;
  results[54] = script("setTimeout(() => console.log('A'), 0); Promise.resolve().then(() => console.log('B')); process.nextTick(() => console.log('C'));") === "C,B,A";

  const app = express();
  let handlerRan = false;
  app.post("/without", (req, res) => res.json({ body: req.body ?? null }));
  app.use(express.json());
  app.post("/with", (req, res) => res.json({ body: req.body }));
  app.use((err, _req, res, _next) => { handlerRan = true; res.status(418).end(); });
  app.get("/users/:id", (req, res) => res.send(`id=${req.params.id}`));
  app.get("/users/me", (_req, res) => res.send("me route"));
  app.get("/fails", (_req, _res, next) => next(new Error("x")));
  app.set("env", "test");
  const server = app.listen(0);
  const url = `http://127.0.0.1:${server.address().port}`;
  const post = (p) => fetch(url + p, { method: "POST", headers: { "content-type": "application/json" }, body: '{"a":1}' }).then((r) => r.json());
  results[49] = (await post("/with")).body.a === 1 && (await post("/without")).body === null;
  results[50] = (await (await fetch(url + "/users/me")).text()) === "id=me";
  const failed = await fetch(url + "/fails");
  results[51] = failed.status === 500 && !handlerRan;
  server.close();
  console.log(JSON.stringify(results));
}
main();
