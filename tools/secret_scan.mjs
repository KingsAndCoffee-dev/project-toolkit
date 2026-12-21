#!/usr/bin/env node
// Stops a build when a key, .env or secret is about to be shipped.
// Usage: node path/to/secret_scan.mjs <folder>...
import { readdirSync, readFileSync } from "node:fs";
import { extname, join } from "node:path";

const FORBIDDEN_NAMES = [/client_secret.*\.json$/i, /^\.env(?!\.example)(\..*)?$/i, /\.(key|pem|p12|pfx)$/i];
const TEXT_TYPES = new Set([".css", ".html", ".js", ".json", ".txt", ".map"]);
const SECRETS = [
  /GOCSPX-[A-Za-z0-9_-]{20,}/,
  /gh[pousr]_[A-Za-z0-9]{36}/,
  /github_pat_[A-Za-z0-9_]{50,}/,
  /sk-(?:proj-|ant-)[A-Za-z0-9_-]{32,}/,
  /-----BEGIN [A-Z ]*PRIVATE KEY-----\s*(?:\\n)?[A-Za-z0-9+/]{40}/,
  /["']client_secret["']\s*:\s*["'][A-Za-z0-9_-]{16,}["']/,
];

function walk(folder, problems) {
  for (const entry of readdirSync(folder, { withFileTypes: true })) {
    const path = join(folder, entry.name);
    if (FORBIDDEN_NAMES.some((name) => name.test(entry.name))) {
      problems.push(`${path}: this file must never be shipped`);
    } else if (entry.isDirectory()) {
      walk(path, problems);
    } else if (entry.isFile() && TEXT_TYPES.has(extname(entry.name))) {
      // The match is never printed.
      if (SECRETS.some((secret) => secret.test(readFileSync(path, "utf8")))) problems.push(`${path}: looks like it holds a secret`);
    }
  }
}

if (process.argv.some(a => a === "-h" || a === "--help")) {
  console.log("Usage: node secret_scan.mjs <folder>...");
  process.exit(0);
}
const folders = process.argv.slice(2);
const problems = folders.length ? [] : ["no folder was given to check"];
for (const folder of folders) {
  try {
    walk(folder, problems);
  } catch (error) {
    problems.push(`${folder}: could not be checked (${error.code ?? "error"})`);
  }
}
if (problems.length) {
  console.error(`Secret scan failed:\n  ${problems.join("\n  ")}`);
  process.exit(1);
}
console.log(`Secret scan passed: ${folders.join(", ")}`);
