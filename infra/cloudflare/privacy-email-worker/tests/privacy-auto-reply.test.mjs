import assert from "node:assert/strict";
import test from "node:test";

import {
  buildPrivacyAutoReply,
  processPrivacyEmail,
  shouldAutoReply,
} from "../src/privacy-auto-reply.mjs";

function inbound(overrides = {}) {
  return {
    canBeForwarded: true,
    from: "privacy-requester@example.test",
    headers: new Headers({
      "message-id": "<synthetic-request@example.test>",
      subject: "Synthetic privacy request",
    }),
    to: "privacy@replygauge.app",
    ...overrides,
  };
}

test("builds branded multipart content without copying the inbound subject", () => {
  const content = buildPrivacyAutoReply(inbound(), new Date("2026-08-22T12:00:00.000Z"));

  assert.equal(content.subject, "We received your ReplyGauge privacy request");
  assert.match(content.html, /Your request is in the right place/u);
  assert.match(content.html, /A human reviews the request/u);
  assert.match(content.html, /automatic privacy acknowledgement, not marketing/u);
  assert.match(content.text, /does not mean the request has been completed/u);
  assert.match(content.raw, /Content-Type: multipart\/alternative/u);
  assert.match(content.raw, /In-Reply-To: <synthetic-request@example\.test>/u);
  assert.doesNotMatch(content.raw, /Synthetic privacy request/u);
});

test("rejects malformed envelope values instead of creating injectable headers", () => {
  assert.throws(
    () =>
      buildPrivacyAutoReply(inbound({ from: "sender@example.test\r\nBcc: other@example.test" })),
    /valid envelope addresses/u,
  );
  assert.throws(
    () => buildPrivacyAutoReply(inbound({ to: "other@replygauge.app" })),
    /valid envelope addresses/u,
  );
});

test("omits malformed threading headers", () => {
  const content = buildPrivacyAutoReply(
    inbound({ headers: new Headers({ "message-id": "<first><second>" }) }),
    new Date("2026-08-22T12:00:00.000Z"),
  );

  assert.doesNotMatch(content.raw, /In-Reply-To:/u);
  assert.doesNotMatch(content.raw, /References:/u);
});

test("suppresses replies to automated senders and mailing lists", () => {
  assert.equal(shouldAutoReply(inbound()), true);
  assert.equal(shouldAutoReply(inbound({ from: "no-reply@example.test" })), false);
  assert.equal(
    shouldAutoReply(inbound({ headers: new Headers({ "auto-submitted": "auto-generated" }) })),
    false,
  );
  assert.equal(
    shouldAutoReply(inbound({ headers: new Headers({ "list-id": "synthetic.example.test" }) })),
    false,
  );
  assert.equal(
    shouldAutoReply(
      inbound({ headers: new Headers({ "x-auto-response-suppress": "OOF, AutoReply" }) }),
    ),
    false,
  );
});

test("forwards before sending one acknowledgement and never reads the raw message", async () => {
  const actions = [];
  const message = inbound({
    async forward(destination, headers) {
      actions.push(["forward", destination, headers.get("X-ReplyGauge-Route")]);
    },
    async reply(reply) {
      actions.push(["reply", reply.from, reply.to]);
    },
    setReject(reason) {
      actions.push(["reject", reason]);
    },
  });
  Object.defineProperty(message, "raw", {
    get() {
      throw new Error("raw message content must not be read");
    },
  });

  const result = await processPrivacyEmail(
    message,
    { PRIVACY_FORWARD_TO: "private-inbox@example.test" },
    (from, to, raw) => ({ from, raw, to }),
  );

  assert.deepEqual(result, { forwarded: true, replied: true });
  assert.deepEqual(actions, [
    ["forward", "private-inbox@example.test", "privacy"],
    ["reply", "privacy@replygauge.app", "privacy-requester@example.test"],
  ]);
});

test("keeps a successful forward when the DMARC-gated reply is rejected", async () => {
  let forwarded = false;
  const message = inbound({
    async forward() {
      forwarded = true;
    },
    async reply() {
      throw new Error("synthetic DMARC failure");
    },
    setReject() {
      assert.fail("a reply failure must not reject an already-forwarded message");
    },
  });

  const result = await processPrivacyEmail(
    message,
    { PRIVACY_FORWARD_TO: "private-inbox@example.test" },
    (from, to, raw) => ({ from, raw, to }),
  );

  assert.equal(forwarded, true);
  assert.deepEqual(result, { forwarded: true, replied: false });
});

test("rejects safely when forwarding is not configured", async () => {
  const actions = [];
  const message = inbound({
    async forward() {
      assert.fail("forward must not run without a verified destination");
    },
    async reply() {
      assert.fail("reply must not run when forwarding cannot happen");
    },
    setReject(reason) {
      actions.push(reason);
    },
  });

  const result = await processPrivacyEmail(message, {}, () => assert.fail("not called"));

  assert.deepEqual(result, { forwarded: false, replied: false });
  assert.deepEqual(actions, ["Privacy inbox routing is temporarily unavailable"]);
});
