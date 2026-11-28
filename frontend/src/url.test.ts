import { readUrlState, urlFor } from "./url";

// Selected claim and view live in the URL, so a case can be shared as a link.
test("reads claim and view from the query string", () => {
  expect(readUrlState("?udalost=59871dc3aa7b")).toEqual({ view: "claims", claimId: "59871dc3aa7b" });
  expect(readUrlState("?zobrazenie=ako-to-funguje")).toEqual({ view: "about", claimId: null });
  expect(readUrlState("?zobrazenie=metriky")).toEqual({ view: "metrics", claimId: null });
  expect(readUrlState("")).toEqual({ view: "claims", claimId: null });
});

test("ignores malformed claim ids", () => {
  expect(readUrlState("?udalost=<script>").claimId).toBeNull();
});

test("builds a shareable link and keeps other parameters out", () => {
  expect(urlFor({ view: "claims", claimId: "59871dc3aa7b" })).toBe("/?udalost=59871dc3aa7b");
  expect(urlFor({ view: "about", claimId: null })).toBe("/?zobrazenie=ako-to-funguje");
  expect(urlFor({ view: "claims", claimId: null })).toBe("/");
});
