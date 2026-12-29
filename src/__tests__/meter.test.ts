import assert from "node:assert/strict";
import { test } from "node:test";
import type { SessionEntry } from "@earendil-works/pi-coding-agent";
import { resourceMeter } from "../meter.ts";

const usage = { input: 100, cacheRead: 40, cacheWrite: 10, output: 20, cost: { total: 0.25 } };
const reply = (usage: unknown, stopReason = "stop") => ({ type: "message", message: { role: "assistant", timestamp: 0, stopReason, usage } });
const line = (...entries: unknown[]) => resourceMeter(entries as SessionEntry[], 120_000)(1234, 65536);

test("meter uses only persisted usage, including billed failures and summaries", () => {
	assert.match(line(), /turn 0 .*in 0 .*out 0 .*elapsed \?/);
	assert.equal(line(reply(usage)), "[CLM] turn 1 | context ~1,234/65,536 | in 150 (cached 40) out 20 | $0.25 | elapsed 2.0m");
	assert.match(line(reply(usage), reply(usage, "error"), { type: "compaction", usage }, { type: "custom", usage }),
		/turn 1 .*in 450 \(cached 120\) out 60 .*\$0.75/);
});

test("meter distinguishes incomplete records and unpriced usage from measured zeros", () => {
	assert.match(line(reply({ totalTokens: 170, output: 20 })), /in 150 \(cached \?\) out 20/);
	assert.match(line(reply(usage), reply(undefined)), /turn 2 .*in \? \(cached \?\) out \? \| elapsed/);
	assert.doesNotMatch(line(reply({ ...usage, cost: { total: 0 } })), /\$/);
});
