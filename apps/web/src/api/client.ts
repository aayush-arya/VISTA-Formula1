import createClient from "openapi-fetch";
import type { paths } from "./schema";

/** Typed API client. Types come from the generated OpenAPI schema; do not duplicate them by hand. */
export const api = createClient<paths>({ baseUrl: "/api" });
