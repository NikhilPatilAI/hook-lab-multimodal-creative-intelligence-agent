import { describe, expect, it } from "vitest";

import { matchLabel, percentileBand } from "./examples";

describe("examples", () => {
  it("names the library band a percentile falls in, rounded towards modesty", () => {
    expect(percentileBand(91)).toBe("Top 10% of the library");
    expect(percentileBand(99.9)).toBe("Top 10% of the library");
    expect(percentileBand(65)).toBe("Top 40% of the library");
    expect(percentileBand(60)).toBe("Top 40% of the library");
  });

  it("says how an example matched", () => {
    expect(matchLabel("both")).toBe("Same words and meaning");
    expect(matchLabel("meaning")).toBe("Similar meaning");
    expect(matchLabel("words")).toBe("Shared words");
  });
});
