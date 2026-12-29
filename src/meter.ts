import type { SessionEntry } from "@earendil-works/pi-coding-agent";
import { promptTokens } from "./usage.ts";

const count = (n: number | undefined) => n === undefined ? "?" : n.toLocaleString("en-US");

/** Snapshot the branch once, independent of the editable projection and request retries. */
export function resourceMeter(branch: readonly SessionEntry[], now: number) {
	let start: number | undefined;
	let turns = 0;
	let input: number | undefined = 0;
	let cached: number | undefined = 0;
	let output: number | undefined = 0;
	let cost: number | undefined = 0;
	for (const entry of branch) {
		if (entry.type !== "message" && entry.type !== "compaction") continue;
		let usage;
		if (entry.type === "message") {
			const at = Date.parse(entry.timestamp);
			const timestamp = Number.isFinite(at) ? at : entry.message.timestamp;
			if (Number.isFinite(timestamp)) start = Math.min(start ?? timestamp, timestamp);
			if (entry.message.role !== "assistant") continue;
			if (!["error", "aborted"].includes(entry.message.stopReason)) turns++;
			usage = entry.message.usage;
		} else {
			usage = entry.usage;
		}
		const complete = usage && [usage.input, usage.cacheRead, usage.cacheWrite].every(Number.isFinite);
		const legacy = usage && usage.input === undefined && usage.cacheRead === undefined && usage.cacheWrite === undefined &&
			Number.isFinite(usage.totalTokens) && Number.isFinite(usage.output);
		input = input !== undefined && (complete || legacy) ? input + promptTokens(usage) : undefined;
		cached = cached !== undefined && usage && Number.isFinite(usage.cacheRead) ? cached + usage.cacheRead : undefined;
		output = output !== undefined && usage && Number.isFinite(usage.output) ? output + usage.output : undefined;
		// Pi also emits zero when pricing is unavailable.
		const charge = usage?.cost?.total;
		cost = cost !== undefined && charge && charge > 0 && Number.isFinite(charge) ? cost + charge : undefined;
	}
	const elapsed = start === undefined ? "?" : `${(Math.max(0, now - start) / 60_000).toFixed(1)}m`;
	const price = cost ? ` | $${cost.toFixed(2)}` : "";
	const totals = `in ${count(input)} (cached ${count(cached)}) out ${count(output)}${price} | elapsed ${elapsed}`;
	return (estimate: number, window?: number) =>
		`[CLM] turn ${turns} | context ~${count(estimate)}${window ? `/${count(window)}` : ""} | ${totals}`;
}
