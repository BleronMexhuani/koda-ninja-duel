// Compiles everything in src/ and writes one file per contract to build/, with its interface and code.
import solc from "solc"; import fs from "node:fs"; import path from "node:path"; import { fileURLToPath } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url)), files = fs.readdirSync(path.join(here, "src")).filter(f => f.endsWith(".sol"));
const input = { language: "Solidity", sources: Object.fromEntries(files.map(f => [f, { content: fs.readFileSync(path.join(here, "src", f), "utf8") }])), settings: { optimizer: { enabled: true, runs: 200 }, evmVersion: "paris", outputSelection: { "*": { "*": ["abi", "evm.bytecode.object", "evm.methodIdentifiers"] } } } };
const out = JSON.parse(solc.compile(JSON.stringify(input))); let bad = false;
for (const e of out.errors || []) { console.log(e.formattedMessage); bad ||= e.severity === "error"; }
if (bad) process.exit(1);
fs.mkdirSync(path.join(here, "build"), { recursive: true });
for (const [f, list] of Object.entries(out.contracts)) for (const [name, c] of Object.entries(list)) { fs.writeFileSync(path.join(here, "build", name + ".json"), JSON.stringify({ name, source: f, compiler: solc.version(), abi: c.abi, bytecode: "0x" + c.evm.bytecode.object, selectors: c.evm.methodIdentifiers }, null, 1) + "\n"); console.log(name, c.evm.bytecode.object.length / 2, "bytes", c.evm.methodIdentifiers); }
