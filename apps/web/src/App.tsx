import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router";
import { AppShell } from "./components/AppShell";
import { Library } from "./pages/Library";
import { DataLicensing, Evaluation, Models } from "./pages/Placeholders";
import { Replay } from "./pages/Replay";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 30_000 } },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route element={<AppShell />}>
            <Route index element={<Library />} />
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
