import "server-only";

/** Where the FastAPI service listens. Server side only: the browser talks to /api/hl. */
export const API_URL = (process.env.HOOKLAB_API_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
