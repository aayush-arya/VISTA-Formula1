import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { type ComponentProps } from "react";
import { afterEach, beforeEach, vi } from "vitest";
import { api } from "../api/client";
import { t } from "../i18n";
import { VideoPanel } from "./VideoPanel";

vi.mock("../api/client", () => ({ api: { GET: vi.fn() } }));
const GET = vi.mocked(api.GET) as unknown as ReturnType<typeof vi.fn>;

// A hand-written clip record, not real footage. jsdom has no media pipeline, so the tests give
// the element a settable clock and spy on play and pause.
const CLIP = {
  id: "monza-10-12",
  title: "Monza, laps 10-12",
  start_lap: 10,
  end_lap: 12,
  duration_s: 0,
  has_video: true,
  lap_starts_s: [0, 90, 181.5] as number[] | null,
};

const clock = new WeakMap<HTMLMediaElement, number>();
const play = vi.fn(() => Promise.resolve());
const pause = vi.fn();
const queue: FrameRequestCallback[] = [];
const tick = () =>
  act(() => {
    for (const cb of queue.splice(0)) cb(0);
  });

beforeEach(() => {
  queue.length = 0;
  play.mockClear();
  pause.mockClear();
  Object.defineProperty(HTMLMediaElement.prototype, "currentTime", {
    configurable: true,
    get(this: HTMLMediaElement) {
      return clock.get(this) ?? 0;
    },
    set(this: HTMLMediaElement, v: number) {
      clock.set(this, v);
    },
  });
  Object.defineProperty(HTMLMediaElement.prototype, "duration", {
    configurable: true,
    get: () => 180,
  });
  HTMLMediaElement.prototype.play = play;
  HTMLMediaElement.prototype.pause = pause;
  vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => queue.push(cb));
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
  // The perception stage has not run: the overlay endpoint answers 404.
  GET.mockResolvedValue({ data: undefined, error: {}, response: { status: 404 } });
});
afterEach(() => vi.unstubAllGlobals());

type Props = ComponentProps<typeof VideoPanel>;
const panel = (over: Partial<Props> = {}) => (
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <VideoPanel
      clip={CLIP}
      lap={10}
      totalLaps={53}
      onLapChange={() => undefined}
      focus={undefined}
      playing={false}
      onTogglePlay={() => undefined}
      {...over}
    />
  </QueryClientProvider>
);
const video = () => screen.getByLabelText(t("video.mediaLabel", { title: CLIP.title }));

test("a clip with footage plays it in a muted video element, not the placeholder", async () => {
  render(panel());
  const el = video() as HTMLVideoElement;
  expect(el).toHaveAttribute("src", "/api/video/monza-10-12/stream");
  expect(el.muted).toBe(true);
  expect(screen.getByText(t("video.sourceLocal"))).toBeInTheDocument();
  expect(await screen.findByText(t("video.noOverlay"))).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument(); // a missing overlay is not an error
  expect(screen.queryByText(t("video.source"))).not.toBeInTheDocument();
});

test("changing the lap seeks the video to that lap's annotated start", async () => {
  const { rerender } = render(panel());
  rerender(panel({ lap: 11 }));
  await waitFor(() => expect((video() as HTMLVideoElement).currentTime).toBe(90));
  rerender(panel({ lap: 12 }));
  await waitFor(() => expect((video() as HTMLVideoElement).currentTime).toBe(181.5));
});

test("while playing, the page lap follows the video clock", async () => {
  const onLapChange = vi.fn();
  render(panel({ playing: true, onLapChange }));
  fireEvent.loadedMetadata(video()); // the media duration becomes known, which starts playback
  await waitFor(() => expect(play).toHaveBeenCalled());
  clock.set(video() as HTMLVideoElement, 100);
  await tick();
  await waitFor(() => expect(onLapChange).toHaveBeenCalledWith(11));
});

test("pausing the page pauses the video", async () => {
  const { rerender } = render(panel({ playing: true }));
  fireEvent.loadedMetadata(video());
  await waitFor(() => expect(play).toHaveBeenCalled());
  rerender(panel({ playing: false }));
  expect(pause).toHaveBeenCalled();
});

test("a video that cannot be played shows a retryable error, not a blank stage", async () => {
  render(panel());
  fireEvent.error(video());
  expect(await screen.findByText(t("video.error"))).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: t("state.retry") }));
  expect(await screen.findByLabelText(t("video.mediaLabel", { title: CLIP.title }))).toBeTruthy();
});

test("without lap annotations the panel says the video and laps are not linked", async () => {
  render(panel({ clip: { ...CLIP, lap_starts_s: null } }));
  expect(await screen.findByText(t("video.noSync"))).toBeInTheDocument();
});

test("pressing play on a finished clip restarts it instead of pausing straight away", async () => {
  const onTogglePlay = vi.fn();
  const { rerender } = render(panel({ playing: true, onTogglePlay }));
  fireEvent.loadedMetadata(video());
  await waitFor(() => expect(play).toHaveBeenCalled());
  clock.set(video() as HTMLVideoElement, 180); // the mocked media is 180 s: it plays to its end
  await tick();
  await waitFor(() => expect(onTogglePlay).toHaveBeenCalledTimes(1)); // paused at the end
  rerender(panel({ playing: false, onTogglePlay }));
  onTogglePlay.mockClear();
  play.mockClear();
  rerender(panel({ playing: true, onTogglePlay }));
  await waitFor(() => expect((video() as HTMLVideoElement).currentTime).toBe(0));
  await waitFor(() => expect(play).toHaveBeenCalled());
  expect(onTogglePlay).not.toHaveBeenCalled();
});
