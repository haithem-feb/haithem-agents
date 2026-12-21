import test from "node:test";
import assert from "node:assert/strict";
import { ping } from "../src/core.js";

test("ping returns pong", () => {
  assert.equal(ping("ping-test"), "pong");
});

test("ping rejects empty payload", () => {
  assert.throws(() => ping(""), TypeError);
});

test("ping rejects non-string payload", () => {
  assert.throws(() => ping(42), TypeError);
});