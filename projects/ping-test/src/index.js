import { ping } from "./core.js";

const start = performance.now();
const result = ping("ping-test");
const elapsed = (performance.now() - start).toFixed(3);

console.log(`pong <- ${result}`);
console.log(`latency: ${elapsed}ms`);

if (result !== "pong") {
  console.error("unexpected response");
  process.exit(1);
}