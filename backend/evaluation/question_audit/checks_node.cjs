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

// The original questions, O37 to O48. O45 is about Express 4, so it is not run.
async function originalChecks() {
  const never = new Promise(() => {});
  results.O37 = (await Promise.all([Promise.reject("first"), never]).catch((reason) => reason)) === "first";
  results.O38 = 1 == "1" && !(1 === "1");
  const counter = () => { let n = 0; return () => ++n; };
  const [one, two] = [counter(), counter()];
  results.O39 = one() === 1 && one() === 2 && two() === 1;

  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "audit-"));
  const file = path.join(folder, "big");
  fs.writeFileSync(file, Buffer.alloc(5_000_000));
  let largest = 0;
  for await (const chunk of fs.createReadStream(file)) largest = Math.max(largest, chunk.length);
  results.O40 = largest < 100_000 && fs.readFileSync(file).length === 5_000_000;

  const fails = (code) => { try { execFileSync(process.execPath, ["-e", code], { stdio: "pipe" }); return false; } catch (error) { return error.status !== 0; } };
  const emit = "const e = new (require('events'))();";
  results.O41 = fails(`${emit} e.emit('error', new Error('x'))`) && !fails(`${emit} e.on('error', () => {}); e.emit('error', new Error('x'))`);

  const { pipeline, Readable } = require("node:stream");
  const broken = () => new Readable({ read() { this.destroy(new Error("x")); } });
  const sink = () => new Writable({ write(_c, _e, done) { done(); } });
  const [piped, managed] = [sink(), sink()];
  broken().on("error", () => {}).pipe(piped);
  const error = await new Promise((resolve) => pipeline(broken(), managed, resolve));
  await wait(20);
  results.O42 = error.message === "x" && managed.destroyed && !piped.destroyed;
  fs.rmSync(folder, { recursive: true });

  const app = express();
  app.set("env", "test");
  app.get("/next", (_req, _res, next) => next(), (_req, res) => res.send("second"));
  app.get("/stuck", () => {}, (_req, res) => res.send("second"));
  app.get("/fails", () => { throw new Error("x"); });
  app.use((_req, res, _next) => res.status(404).send("three parameters"));
  app.use((_err, _req, res, _next) => res.status(418).send("four parameters"));
  const server = app.listen(0);
  const url = `http://127.0.0.1:${server.address().port}`;
  const stuck = await fetch(url + "/stuck", { signal: AbortSignal.timeout(300) }).catch((problem) => problem.name);
  results.O43 = (await (await fetch(url + "/next")).text()) === "second" && stuck === "TimeoutError";
  results.O44 = (await (await fetch(url + "/fails")).text()) === "four parameters";
  server.closeAllConnections();
  server.close();

  results.O46 = script("setTimeout(() => console.log('timer'), 0); Promise.resolve().then(() => console.log('promise'));") === "promise,timer";

  // With one pool thread a lookup has to wait for the hashing, so it uses the pool.
  const pool = "const t=performance.now();let h;require('crypto').pbkdf2('a','b',4e5,64,'sha512',()=>{h=performance.now()-t});require('dns').lookup('localhost',()=>{console.log(h===undefined?'before':'after')});";
  results.O47 = script(pool, { UV_THREADPOOL_SIZE: "1" }) === "after";

  const { Worker } = require("node:worker_threads");
  const busy = "const s=Date.now();while(Date.now()-s<300);";
  const lateness = async (start) => {
    const from = performance.now();
    const timer = wait(10).then(() => performance.now() - from);
    const work = start();
    const late = await timer;
    await work;
    return late;
  };
  const inWorker = await lateness(() => new Promise((done) => new Worker(busy, { eval: true }).on("exit", done)));
  const inPromise = await lateness(() => Promise.resolve().then(() => { const s = Date.now(); while (Date.now() - s < 300); }));
  results.O48 = inWorker < 200 && inPromise > 290;
}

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
  await originalChecks();
  console.log(JSON.stringify(results));
}
main();
