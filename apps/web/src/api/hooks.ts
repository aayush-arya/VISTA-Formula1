import { useQuery } from "@tanstack/react-query";
import { api } from "./client";
import type { components } from "./schema";

function unwrap<T>(res: { data?: T; error?: unknown; response: Response }): T {
  if (res.data === undefined) {
    throw new Error(`Request failed (HTTP ${res.response.status})`);
  }
  return res.data;
}

export const useHealth = () =>
  useQuery({ queryKey: ["health"], queryFn: async () => unwrap(await api.GET("/health")) });

export const useRaces = () =>
  useQuery({ queryKey: ["races"], queryFn: async () => unwrap(await api.GET("/races")) });

export const useRaceState = (raceId: string, lap: number) =>
  useQuery({
    queryKey: ["state", raceId, lap],
    queryFn: async () =>
      unwrap(
        await api.GET("/races/{race_id}/state", {
          params: { path: { race_id: raceId }, query: { lap } },
        }),
      ),
    placeholderData: (previous) => previous,
  });

export const useOverlay = (clipId: string | undefined) =>
  useQuery({
    queryKey: ["overlay", clipId],
    enabled: clipId !== undefined,
    queryFn: async () =>
      unwrap(
        await api.GET("/video/{clip_id}/overlay", {
          params: { path: { clip_id: clipId ?? "" } },
        }),
      ),
  });

export const useDataSources = () =>
  useQuery({
    queryKey: ["data-sources"],
    queryFn: async () => unwrap(await api.GET("/data/sources")),
  });

export const useModels = () =>
  useQuery({ queryKey: ["models"], queryFn: async () => unwrap(await api.GET("/models")) });

export const useEvalRuns = () =>
  useQuery({ queryKey: ["eval-runs"], queryFn: async () => unwrap(await api.GET("/eval/runs")) });

export const useCopilotInfo = () =>
  useQuery({
    queryKey: ["copilot-info"],
    queryFn: async () => unwrap(await api.GET("/copilot/info")),
    staleTime: 60_000,
  });

type DegradationRequest = components["schemas"]["DegradationRequest"];
type SafetyCarRequest = components["schemas"]["SafetyCarRequest"];

/** The server's own reason for a refusal when it gave one, else the HTTP status. */
function requestFailure(error: unknown, status: number): Error {
  const detail =
    typeof error === "object" &&
    error !== null &&
    "detail" in error &&
    typeof error.detail === "string"
      ? error.detail
      : undefined;
  return new Error(detail ?? `Request failed (HTTP ${status})`);
}

/** The development tyre-pace baseline. Failures carry the server's own reason when it gave one. */
export const useDegradation = (req: DegradationRequest | undefined) =>
  useQuery({
    queryKey: ["degradation", req],
    enabled: req !== undefined,
    retry: false, // an unknown driver or lap will not fix itself
    placeholderData: (previous) => previous,
    queryFn: async () => {
      if (req === undefined) throw new Error("no request");
      const res = await api.POST("/predict/degradation", { body: req });
      if (res.data !== undefined) return res.data;
      throw requestFailure(res.error, res.response.status);
    },
  });

/** The rough safety-car prior. A refusal (for example no usable model) carries its reason. */
export const useSafetyCar = (req: SafetyCarRequest | undefined) =>
  useQuery({
    queryKey: ["safety-car", req],
    enabled: req !== undefined,
    retry: false,
    placeholderData: (previous) => previous,
    queryFn: async () => {
      if (req === undefined) throw new Error("no request");
      const res = await api.POST("/predict/safety-car", { body: req });
      if (res.data !== undefined) return res.data;
      throw requestFailure(res.error, res.response.status);
    },
  });
