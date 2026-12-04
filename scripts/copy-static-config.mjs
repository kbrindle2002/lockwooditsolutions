import { validateStaticConfig } from './static-config.mjs';
import { copyFile, mkdir, readFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const projectRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const source = resolve(projectRoot, "staticwebapp.config.json");
const destination = resolve(projectRoot, "out", "staticwebapp.config.json");

validateStaticConfig(JSON.parse(await readFile(source, 'utf8')));
await mkdir(dirname(destination), { recursive: true });
await copyFile(source, destination);
console.log("Copied staticwebapp.config.json to out/.");
