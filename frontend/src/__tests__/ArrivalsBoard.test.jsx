import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import ArrivalsBoard from "../components/ArrivalsBoard";
import { I18nProvider } from "../i18n/I18nContext";

const SAMPLE_STOP = {
  stop_id: "S_HOLON_MALL",
  stop_code: "20201",
  stop_name: "קניון חולון",
  stop_name_en: "Holon Mall",
  stop_lat: 32.0112,
  stop_lon: 34.7795,
};

describe("ArrivalsBoard", () => {
  it("renders fallback badge with reason, countdowns, and triggers route selection", async () => {
    const user = userEvent.setup();
    const onSelectRouteById = vi.fn();
    const onDataSourceChange = vi.fn();

    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        stop: SAMPLE_STOP,
        data_source: "fallback",
        requested_mode: "live",
        fallback_reason: "live_api_timeout",
        arrivals: [
          {
            route_id: "R189",
            route_short_name: "189",
            route_color: "2563EB",
            trip_id: "T1",
            trip_headsign: "תל אביב - כרמלית",
            trip_headsign_en: "Tel Aviv - Carmelit",
            arrival_time: "08:20:00",
            minutes_until: 0,
            is_realtime: false,
          },
          {
            route_id: "R173",
            route_short_name: "173",
            route_color: "EA580C",
            trip_id: "T2",
            trip_headsign: "מרכז עזריאלי",
            trip_headsign_en: "Azrieli Center",
            arrival_time: "08:26:00",
            minutes_until: 6,
            is_realtime: false,
          },
        ],
      }),
    });

    render(
      <I18nProvider initialLang="en">
        <ArrivalsBoard
          stop={SAMPLE_STOP}
          dataMode="live"
          onSelectRouteById={onSelectRouteById}
          onDataSourceChange={onDataSourceChange}
        />
      </I18nProvider>
    );

    expect(
      await screen.findByText(/Live Unavailable — Showing Static Schedule \(API timeout\)/i)
    ).toBeInTheDocument();
    expect(screen.getByText("Now")).toBeInTheDocument();
    expect(screen.getByText("In 6 min")).toBeInTheDocument();
    expect(onDataSourceChange).toHaveBeenCalledWith({
      dataSource: "fallback",
      fallbackReason: "live_api_timeout",
    });

    await user.click(screen.getByText("189"));
    expect(onSelectRouteById).toHaveBeenCalledWith("R189");
  });

  it("shows ErrorBanner and recovers on Retry", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce({
        ok: false,
        status: 500,
        json: async () => ({ detail: "Server error" }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          stop: SAMPLE_STOP,
          data_source: "static",
          requested_mode: "static",
          fallback_reason: null,
          arrivals: [],
        }),
      });

    render(
      <I18nProvider initialLang="en">
        <ArrivalsBoard stop={SAMPLE_STOP} dataMode="static" />
      </I18nProvider>
    );

    expect(await screen.findByRole("alert")).toHaveTextContent("Server error");
    await user.click(screen.getByRole("button", { name: "Retry" }));

    await waitFor(() => {
      expect(screen.getByText("No upcoming arrivals for this stop")).toBeInTheDocument();
    });
  });
});
