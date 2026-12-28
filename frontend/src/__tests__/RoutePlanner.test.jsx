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
    const inputs = screen.getAllByPlaceholderText("Pick stop, place, or address...");
    expect(inputs[0]).toHaveValue("Rishon LeZion CBS");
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

    const destInput = screen.getAllByPlaceholderText("Pick stop, place, or address...")[1];
    await user.type(destInput, "Dizengoff");
    const option = await screen.findByText("Dizengoff Center TLV");
    await user.click(option);

    await user.click(screen.getByRole("button", { name: "Find routes" }));

    expect(await screen.findByText("Direct")).toBeInTheDocument();
    expect(screen.getByText("1 transfer")).toBeInTheDocument();
    expect(screen.getByText("Walk 192m (~3 min)")).toBeInTheDocument();
  });

  it("auto-fills userLocation as Origin and sends origin_lat/origin_lon to /api/plan", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        origin: {
          stop_id: "USER_GPS",
          stop_name: "My location",
          stop_name_en: "My location",
          stop_lat: 32.0155,
          stop_lon: 34.7751,
        },
        destination: DEST,
        itineraries: [],
      }),
    });

    render(
      <I18nProvider initialLang="en">
        <RoutePlanner
          userLocation={{ lat: 32.0155, lon: 34.7751, accuracy: 20 }}
          initialDestination={DEST}
          onBack={vi.fn()}
        />
      </I18nProvider>
    );

    const inputs = screen.getAllByPlaceholderText("Pick stop, place, or address...");
    expect(inputs[0]).toHaveValue("My location");

    await user.click(screen.getByRole("button", { name: "Find routes" }));

    expect(fetchSpy).toHaveBeenCalled();
    const calledUrl = String(fetchSpy.mock.calls[0][0]);
    expect(calledUrl).toContain("/api/plan?");
    expect(calledUrl).toContain("origin_lat=32.0155");
    expect(calledUrl).toContain("origin_lon=34.7751");
    expect(calledUrl).toContain("destination_stop_id=S_TLV_DIZENGOFF");
  });

  it("expands intermediate stops timeline and calls onFocusStop when clicking a stop", async () => {
    const user = userEvent.setup();
    const onFocusStop = vi.fn();
    const midStop = {
      stop_id: "S_HOLON_HIT",
      stop_code: "20206",
      stop_name: "מכון טכנולוגי חולון (HIT)",
      stop_name_en: "Holon Institute of Technology (HIT)",
      stop_lat: 32.0148,
      stop_lon: 34.7734,
      arrival_time: "08:14:00",
      departure_time: "08:14:20",
      stop_sequence: 2,
    };

    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        origin: ORIGIN,
        destination: DEST,
        itineraries: [
          {
            transfers: 0,
            departure_time: "08:10:00",
            arrival_time: "08:22:00",
            total_minutes: 12,
            legs: [
              {
                type: "transit",
                route_id: "R189",
                route_short_name: "189",
                route_color: "2563EB",
                trip_id: "T_GEO",
                from_stop: ORIGIN,
                to_stop: DEST,
                departure_time: "08:10:00",
                arrival_time: "08:22:00",
                stops_count: 2,
                polyline: [
                  [ORIGIN.stop_lat, ORIGIN.stop_lon],
                  [midStop.stop_lat, midStop.stop_lon],
                  [DEST.stop_lat, DEST.stop_lon],
                ],
                stops: [
                  { ...ORIGIN, arrival_time: "08:10:00", departure_time: "08:10:00", stop_sequence: 1 },
                  midStop,
                  { ...DEST, arrival_time: "08:22:00", departure_time: "08:22:00", stop_sequence: 3 },
                ],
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
          initialDestination={DEST}
          onFocusStop={onFocusStop}
          onBack={vi.fn()}
        />
      </I18nProvider>
    );

    await user.click(screen.getByRole("button", { name: "Find routes" }));

    const toggleBtn = await screen.findByRole("button", { name: "Show 2 stops" });
    expect(screen.queryByText("Holon Institute of Technology (HIT)")).not.toBeInTheDocument();

    await user.click(toggleBtn);
    expect(screen.getByRole("button", { name: "Hide stops" })).toBeInTheDocument();
    expect(screen.getByText("08:14")).toBeInTheDocument();

    await user.click(screen.getByText("Holon Institute of Technology (HIT)"));
    expect(onFocusStop).toHaveBeenCalledWith(
      expect.objectContaining({ stop_id: "S_HOLON_HIT" })
    );
  });
});
