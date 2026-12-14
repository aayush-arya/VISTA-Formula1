import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router";
import { AppShell } from "./components/AppShell";
import { Home } from "./pages/Home";
import { Library } from "./pages/Library";
import { DataLicensing } from "./pages/DataLicensing";
import { Evaluation } from "./pages/Evaluation";
import { Models } from "./pages/Models";
import { Replay } from "./pages/Replay";
import { ReplayIndex } from "./pages/ReplayIndex";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 30_000 } },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route element={<AppShell />}>
            <Route index element={<Home />} />
            <Route path="library" element={<Library />} />
            <Route path="replay" element={<ReplayIndex />} />
            <Route path="races/:raceId" element={<Replay />} />
            <Route path="evaluation" element={<Evaluation />} />
            <Route path="models" element={<Models />} />
            <Route path="data" element={<DataLicensing />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
