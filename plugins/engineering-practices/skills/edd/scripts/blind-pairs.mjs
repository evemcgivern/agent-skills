#!/usr/bin/env node
// Blind review pairs for /edd. No dependencies. Works in any git project.
//
//   arms   Run the project's output command on the original and the changed
//          version of one file, so both arms come from the same scenarios.
//   pairs  Pair the two arms, label each pair A and B in random order, write the
//          reviewer brief (no scores, no arm names) and a private key.
//   score  Read the reviewer's verdicts and the key, print who won and a decision.
//   selftest  Free check of all three, in a temporary git repo.
//
// Output command contract: it reads the env var OUT and writes a JSON object to
// that path, { "<scenario id>": <output>, ... }. The same command runs on both arms.

import { execFileSync, spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const die = (m) => { console.error(`blind-pairs: ${m}`); process.exit(2); };
const args = (argv) => {
  const o = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith("--")) { const k = argv[i].slice(2); const v = argv[i + 1] && !argv[i + 1].startsWith("--") ? argv[++i] : true; o[k] = v; }
    else o._.push(argv[i]);
  }
  return o;
};
const need = (o, ...ks) => ks.forEach((k) => { if (o[k] === undefined || o[k] === true) die(`missing --${k}`); });

// Small seeded generator (mulberry32) so a key can be reproduced from the same seed.
const rng = (seed) => { let a = seed >>> 0; return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32; }; };

function git(cwd, ...a) { return execFileSync("git", a, { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }); }

function arms(o) {
  need(o, "surface", "base", "cmd", "out");
  const cwd = resolve(o.cwd || ".");
  const surface = o.surface;
  const dir = resolve(o.out); mkdirSync(dir, { recursive: true });
  if (git(cwd, "status", "--porcelain", "--", surface).trim()) die(`${surface} has uncommitted changes: commit the changed version first`);
  const run = (name) => {
    const out = join(dir, `${name}.json`);
    const r = spawnSync(o.cmd, { cwd, shell: true, stdio: "inherit", env: { ...process.env, OUT: out } });
    if (r.status !== 0) die(`command failed on the ${name} arm (exit ${r.status})`);
    if (!existsSync(out)) die(`command did not write $OUT on the ${name} arm`);
  };
  run("final");
  const original = git(cwd, "show", `${o.base}:${surface}`);
  try { writeFileSync(join(cwd, surface), original); run("original"); }
  finally { git(cwd, "checkout", "--", surface); }
  if (git(cwd, "status", "--porcelain", "--", surface).trim()) die(`${surface} was not restored`);
  console.log(`arms written: ${dir}/final.json ${dir}/original.json (${surface} restored)`);
}

const pick = (v, fields) => {
  if (!fields || typeof v !== "object" || v === null) return v;
  const keep = {}; for (const f of fields) if (f in v) keep[f] = v[f]; return keep;
};
const show = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));

function pairs(o) {
  need(o, "original", "final", "out");
  const A = JSON.parse(readFileSync(o.original, "utf8")), B = JSON.parse(readFileSync(o.final, "utf8"));
  const fields = typeof o.fields === "string" ? o.fields.split(",") : null;
  const ids = Object.keys(B).filter((k) => k in A && A[k] != null && B[k] != null);
  const skipped = [...new Set([...Object.keys(A), ...Object.keys(B)])].filter((k) => !ids.includes(k));
  if (!ids.length) die("no scenario has an output in both arms");
  const seed = Number(o.seed ?? Date.now() % 2 ** 31), r = rng(seed);
  const key = {}; const parts = [];
  ids.forEach((id, i) => {
    const finalIsA = r() < 0.5, n = String(i + 1);
    key[n] = { id, A: finalIsA ? "final" : "original", B: finalIsA ? "original" : "final" };
    const a = finalIsA ? B[id] : A[id], b = finalIsA ? A[id] : B[id];
    parts.push(`## Pair ${n}\n\n### Output A\n\n${show(pick(a, fields))}\n\n### Output B\n\n${show(pick(b, fields))}\n`);
  });
  const request = typeof o.request === "string" ? (existsSync(o.request) ? readFileSync(o.request, "utf8") : o.request) : "(not given)";
  const brief = `# Blind review\n\nThe request both outputs answer:\n\n${request.trim()}\n\n` +
    `For each pair, tell us which output you would rather use at the table, and why in one or two sentences. ` +
    `Also list, for each output, two kinds of problem. A hard error is a wrong rule, fact, number or total. ` +
    `A slip is a small inconsistency in the text that does not change a rule or number (for example prose that contradicts its own data). ` +
    `Judge only what you read. Reply with one line per pair, exactly in this form:\n\n` +
    `    <pair number>: <A|B|tie>; errA: <none|short text>; errB: <none|short text>; slipA: <none|short text>; slipB: <none|short text>\n\n---\n\n${parts.join("\n")}`;
  const dir = resolve(o.out); mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, "review-pairs.md"), brief);
  writeFileSync(join(dir, "key.json"), JSON.stringify({ seed, key, skipped }, null, 2));
  console.log(`wrote ${dir}/review-pairs.md (give this to the reviewer) and ${dir}/key.json (keep private); ${ids.length} pairs, ${skipped.length} skipped`);
}

function score(o) {
  need(o, "key", "verdicts");
  const { key } = JSON.parse(readFileSync(o.key, "utf8"));
  const text = readFileSync(o.verdicts, "utf8");
  let final = 0, original = 0, ties = 0, errFinal = [], errOriginal = [], slipFinal = [], slipOriginal = [], seen = new Set();
  for (const line of text.split("\n")) {
    const m = line.match(/^\W*(\d+)\s*:\s*(A|B|tie)\b(.*)$/i);
    if (!m || !key[m[1]]) continue;
    const k = key[m[1]], pick = m[2].toUpperCase() === "TIE" ? "tie" : m[2].toUpperCase();
    seen.add(m[1]);
    if (pick === "tie") ties++; else if (k[pick] === "final") final++; else original++;
    const ea = (m[3].match(/errA\s*:\s*([^;]*)/i) || [])[1]?.trim(), eb = (m[3].match(/errB\s*:\s*([^;]*)/i) || [])[1]?.trim();
    const sa = (m[3].match(/slipA\s*:\s*([^;]*)/i) || [])[1]?.trim(), sb = (m[3].match(/slipB\s*:\s*([^;]*)/i) || [])[1]?.trim();
    const real = (e) => e && !/^(none|no|n\/a|-)?\.?$/i.test(e);
    if (real(ea)) (k.A === "final" ? errFinal : errOriginal).push(`pair ${m[1]}: ${ea}`);
    if (real(eb)) (k.B === "final" ? errFinal : errOriginal).push(`pair ${m[1]}: ${eb}`);
    if (real(sa)) (k.A === "final" ? slipFinal : slipOriginal).push(`pair ${m[1]}: ${sa}`);
    if (real(sb)) (k.B === "final" ? slipFinal : slipOriginal).push(`pair ${m[1]}: ${sb}`);
  }
  const n = Object.keys(key).length, missing = Object.keys(key).filter((x) => !seen.has(x));
  const finalScore = final + ties / 2;
  const decision = missing.length ? "UNVERIFIED (missing verdicts)" : finalScore >= n / 2 && errFinal.length === 0 ? "KEEP" : "DISCARD";
  console.log(JSON.stringify({ pairs: n, preferFinal: final, preferOriginal: original, ties, errorsInFinal: errFinal, errorsInOriginal: errOriginal, slipsInFinal: slipFinal, slipsInOriginal: slipOriginal, missing, decision }, null, 2));
}

function selftest() {
  const tmp = mkdtempSync(join(tmpdir(), "blind-pairs-"));
  const sh = (...a) => git(tmp, ...a);
  sh("init", "-q"); sh("config", "user.email", "t@t"); sh("config", "user.name", "t");
  writeFileSync(join(tmp, "prompt.txt"), "OLD"); sh("add", "."); sh("commit", "-qm", "base");
  const base = sh("rev-parse", "HEAD").trim();
  writeFileSync(join(tmp, "prompt.txt"), "NEW"); sh("commit", "-qam", "change");
  writeFileSync(join(tmp, "gen.mjs"), `import {readFileSync,writeFileSync} from "node:fs";const p=readFileSync("prompt.txt","utf8");writeFileSync(process.env.OUT,JSON.stringify({a:"out-"+p,b:{t:"out-"+p},c:null}))`);
  const bad = [];
  const ok = (c, m) => { if (!c) bad.push(m); console.log(`${c ? "PASS" : "FAIL"}  ${m}`); };
  const me = process.argv[1];
  const call = (...a) => spawnSync("node", [me, ...a], { encoding: "utf8" });
  let r = call("arms", "--cwd", tmp, "--surface", "prompt.txt", "--base", base, "--cmd", "node gen.mjs", "--out", join(tmp, "o"));
  ok(r.status === 0, "arms runs both versions");
  ok(JSON.parse(readFileSync(join(tmp, "o/final.json"))).a === "out-NEW" && JSON.parse(readFileSync(join(tmp, "o/original.json"))).a === "out-OLD", "arms: final is NEW, original is OLD");
  ok(readFileSync(join(tmp, "prompt.txt"), "utf8") === "NEW" && !sh("status", "--porcelain").includes("prompt.txt"), "arms restores the surface file");
  writeFileSync(join(tmp, "prompt.txt"), "DIRTY");
  r = call("arms", "--cwd", tmp, "--surface", "prompt.txt", "--base", base, "--cmd", "node gen.mjs", "--out", join(tmp, "o2"));
  ok(r.status === 2 && /uncommitted/.test(r.stderr), "arms refuses a dirty surface file");
  sh("checkout", "--", "prompt.txt");
  r = call("pairs", "--original", join(tmp, "o/original.json"), "--final", join(tmp, "o/final.json"), "--out", join(tmp, "p"), "--seed", "7", "--request", "Make a thing");
  ok(r.status === 0, "pairs runs");
  const brief = readFileSync(join(tmp, "p/review-pairs.md"), "utf8"), key = JSON.parse(readFileSync(join(tmp, "p/key.json"), "utf8"));
  ok(!/final|original|score|key\.json/i.test(brief.replace(/Judge only|Reply with|exactly in this form/g, "")), "brief names no arm and no score");
  ok(Object.keys(key.key).length === 2 && key.skipped.includes("c"), "pairs skips a scenario missing in an arm");
  const labels = new Set(); for (let s = 1; s <= 40; s++) { call("pairs", "--original", join(tmp, "o/original.json"), "--final", join(tmp, "o/final.json"), "--out", join(tmp, "q"), "--seed", String(s)); labels.add(JSON.parse(readFileSync(join(tmp, "q/key.json"), "utf8")).key["1"].A); }
  ok(labels.size === 2, "A and B order varies across seeds");
  const winner = (n) => (key.key[n].A === "final" ? "A" : "B"), loser = (n) => (key.key[n].A === "final" ? "B" : "A");
  const v = (lines) => { writeFileSync(join(tmp, "v.txt"), lines); return JSON.parse(call("score", "--key", join(tmp, "p/key.json"), "--verdicts", join(tmp, "v.txt")).stdout); };
  let s = v(`1: ${winner("1")}; errA: none; errB: none\n2: ${winner("2")}; errA: none; errB: none\n`);
  ok(s.decision === "KEEP" && s.preferFinal === 2, "score: final preferred in all pairs is KEEP");
  s = v(`1: ${loser("1")}; errA: none; errB: none\n2: ${loser("2")}; errA: none; errB: none\n`);
  ok(s.decision === "DISCARD" && s.preferOriginal === 2, "score: original preferred is DISCARD");
  s = v(`1: tie; errA: none; errB: none\n2: tie; errA: none; errB: none\n`);
  ok(s.decision === "KEEP", "score: all ties count half and meet the half bar");
  const finalSide = key.key["1"].A === "final" ? "errA" : "errB";
  s = v(`1: ${winner("1")}; ${finalSide}: wrong coin rate; ${finalSide === "errA" ? "errB" : "errA"}: none\n2: ${winner("2")}; errA: none; errB: none\n`);
  ok(s.decision === "DISCARD" && s.errorsInFinal.length === 1, "score: a rules error in the final arm is DISCARD");
  const slipSide = key.key["1"].A === "final" ? "slipA" : "slipB";
  s = v(`1: ${winner("1")}; errA: none; errB: none; ${slipSide}: prose says open, data says locked\n2: ${winner("2")}; errA: none; errB: none\n`);
  ok(s.decision === "KEEP" && s.slipsInFinal.length === 1, "score: a slip in the final arm is reported but does not discard");
  s = v(`1: ${winner("1")}; errA: none; errB: none\n`);
  ok(/UNVERIFIED/.test(s.decision), "score: a missing verdict is UNVERIFIED");
  console.log(`SELFTEST ${bad.length ? "FAILED" : "OK"}`);
  process.exit(bad.length ? 1 : 0);
}

const [cmd, ...rest] = process.argv.slice(2), o = args(rest);
({ arms, pairs, score, selftest }[cmd] || (() => die("usage: blind-pairs.mjs arms|pairs|score|selftest ...")))(o);
