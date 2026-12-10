import { describe, expect, it } from "vitest";
import { MAX_BYTES, checkFile, uploadError } from "./upload";

describe("checkFile", () => {
  it("accepts the video types the API accepts", () => {
    for (const name of ["a.mp4", "b.MOV", "c.webm", "d.m4v", "e.mkv"]) {
      expect(checkFile(name, 1000)).toBeNull();
    }
  });

  it("rejects other types, empty files and files over 200 MB", () => {
    expect(checkFile("notes.txt", 10)).toMatch(/MP4, MOV/);
    expect(checkFile("noext", 10)).toMatch(/MP4, MOV/);
    expect(checkFile("a.mp4", 0)).toMatch(/empty/);
    expect(checkFile("a.mp4", MAX_BYTES + 1)).toMatch(/200 MB/);
  });
});

describe("uploadError", () => {
  it("maps API status codes to a plain reason", () => {
    expect(uploadError(413, null)).toMatch(/200 MB/);
    expect(uploadError(415, null)).toMatch(/video file/);
    expect(uploadError(401, null)).toMatch(/log in/i);
    expect(uploadError(422, "Videos longer than 3 minutes are not accepted.")).toBe("Videos longer than 3 minutes are not accepted.");
    expect(uploadError(500, null)).toMatch(/try again/i);
  });
});
