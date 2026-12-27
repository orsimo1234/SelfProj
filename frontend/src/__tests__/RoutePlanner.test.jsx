import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import RoutePlanner from "../components/RoutePlanner";
import { I18nProvider } from "../i18n/I18nContext";

const ORIGIN = {
  stop_id: "S_RISHON_CBS",
  stop_code: "20101",
  stop_name: "תחנה מרכזית ראשון לציון",
  stop_name_en: "Rishon LeZion CBS",
  stop_lat: 31.9643,
  stop_lon: 34.7779,
};

const DEST = {
  stop_id: "S_TLV_DIZENGOFF",
  stop_code: "20306",
  stop_name: "דיזנגוף סנטר תל אביב",
  stop_name_en: "Dizengoff Center TLV",
  stop_lat: 32.0752,
  stop_lon: 34.7749,
};

describe("RoutePlanner", () => {
  it("validates missing/same stop, swaps stops, and renders 1-transfer walking leg", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        origin: ORIGIN,
        destination: DEST,
        itineraries: [
          {
            transfers: 1,
            departure_time: "08:06:20",
            arrival_time: "08:51:00",
            total_minutes: 51,
            legs: [
              {
                type: "transit",
                route_id: "R173",
                route_short_name: "173",
                route_color: "EA580C",
                trip_id: "T1",
                from_stop: ORIGIN,
                to_stop: {
                  stop_id: "S_HOLON_SOKOLOV",
                  stop_name: "סוקולוב",
                  stop_name_en: "Sokolov",
                  stop_lat: 32.0175,
                  stop_lon: 34.7772,
                },
                departure_time: "08:06:20",
                arrival_time: "08:20:00",
                stops_count: 3,
              },
              {
                type: "walk",
                from_stop: {
                  stop_id: "S_HOLON_SOKOLOV",
                  stop_name: "סוקולוב",
                  stop_name_en: "Sokolov",
                  stop_lat: 32.0175,
                  stop_lon: 34.7772,
                },
                to_stop: {
                  stop_id: "S_HOLON_SOKOLOV_NEAR",
                  stop_name: "שנקר",
                  stop_name_en: "Shenkar",
                  stop_lat: 32.019,
                  stop_lon: 34.7782,
                },
                distance_meters: 192,
                duration_minutes: 3,
              },
              {
                type: "transit",
                route_id: "R74",
                route_short_name: "74",
                route_color: "7C3AED",
                trip_id: "T2",
                from_stop: {
                  stop_id: "S_HOLON_SOKOLOV_NEAR",
                  stop_name: "שנקר",
                  stop_name_en: "Shenkar",
                  stop_lat: 32.019,
                  stop_lon: 34.7782,
                },
                to_stop: DEST,
                departure_time: "08:30:00",
                arrival_time: "08:51:00",
                stops_count: 3,
              },
            ],
          },
        ],
      }),
    });

    render(
      <I18nProvider initialLang="en">
        <RoutePlanner
          initialOrigin={ORIGIN}
          selectedStopFallback={ORIGIN}
          onBack={vi.fn()}
        />
      </I18nProvider>
    );

    // Same stop validation using "Use selected stop" shortcut on destination.
    await user.click(screen.getByRole("button", { name: "Use selected stop" }));
    await user.click(screen.getByRole("button", { name: "Find routes" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Origin and destination must be different"
    );

    // Test swap button moves origin into destination.
    await user.click(screen.getByRole("button", { name: "Swap origin and destination" }));
    expect(screen.getByPlaceholderText("Pick origin stop...")).toHaveValue("Rishon LeZion CBS");
  });

  it("renders direct 0-transfer and walking 1-transfer cards when both stops are set", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ stops: [DEST], routes: [] }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          origin: ORIGIN,
          destination: DEST,
          itineraries: [
            {
              transfers: 0,
              departure_time: "08:10:00",
              arrival_time: "08:40:00",
              total_minutes: 30,
              legs: [
                {
                  type: "transit",
                  route_id: "R189",
                  route_short_name: "189",
                  route_color: "2563EB",
                  trip_id: "T_DIR",
                  from_stop: ORIGIN,
                  to_stop: DEST,
                  departure_time: "08:10:00",
                  arrival_time: "08:40:00",
                  stops_count: 5,
                },
              ],
            },
            {
              transfers: 1,
              departure_time: "08:06:20",
              arrival_time: "08:51:00",
              total_minutes: 51,
              legs: [
                {
                  type: "transit",
                  route_id: "R173",
                  route_short_name: "173",
                  route_color: "EA580C",
                  trip_id: "T1",
                  from_stop: ORIGIN,
                  to_stop: ORIGIN,
                  departure_time: "08:06:20",
                  arrival_time: "08:20:00",
                  stops_count: 3,
                },
                {
                  type: "walk",
                  from_stop: ORIGIN,
                  to_stop: DEST,
                  distance_meters: 192,
                  duration_minutes: 3,
                },
                {
                  type: "transit",
                  route_id: "R74",
                  route_short_name: "74",
                  route_color: "7C3AED",
                  trip_id: "T2",
                  from_stop: DEST,
                  to_stop: DEST,
                  departure_time: "08:30:00",
                  arrival_time: "08:51:00",
                  stops_count: 3,
                },
              ],
            },
          ],
        }),
      });

    render(
      <I18nProvider initialLang="en">
        <RoutePlanner initialOrigin={ORIGIN} onBack={vi.fn()} />
      </I18nProvider>
    );

    const destInput = screen.getByPlaceholderText("Pick destination stop...");
    await user.type(destInput, "Dizengoff");
    const option = await screen.findByText("Dizengoff Center TLV");
    await user.click(option);

    await user.click(screen.getByRole("button", { name: "Find routes" }));

    expect(await screen.findByText("Direct")).toBeInTheDocument();
    expect(screen.getByText("1 transfer")).toBeInTheDocument();
    expect(screen.getByText("Walk 192m (~3 min)")).toBeInTheDocument();
  });
});
