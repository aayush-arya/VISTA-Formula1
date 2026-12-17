import { useQuery } from "@tanstack/react-query";
import { api } from "./client";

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
