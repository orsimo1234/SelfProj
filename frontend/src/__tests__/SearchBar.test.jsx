import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import SearchBar from "../components/SearchBar";
import { I18nProvider } from "../i18n/I18nContext";

describe("SearchBar", () => {
  it("debounces search requests, renders results, triggers callbacks, and closes on Escape", async () => {
    const user = userEvent.setup();
    const onSelectStop = vi.fn();
    const onSelectRoute = vi.fn();

    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        stops: [
          {
            stop_id: "S_HOLON_MALL",
            stop_code: "20201",
            stop_name: "קניון חולון",
            stop_name_en: "Holon Mall",
            stop_lat: 32.0112,
            stop_lon: 34.7795,
          },
        ],
        routes: [
          {
            route_id: "R189",
            route_short_name: "189",
            route_long_name: "קניון חולון - תל אביב כרמלית",
            route_long_name_en: "Holon Mall - TLV Carmelit",
            route_color: "2563EB",
          },
        ],
      }),
    });

    render(
      <I18nProvider initialLang="en">
        <SearchBar onSelectStop={onSelectStop} onSelectRoute={onSelectRoute} />
      </I18nProvider>
    );

    const input = screen.getByRole("searchbox");
    await user.type(input, "Holon");

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalled();
    });
    expect(String(fetchMock.mock.calls[0][0])).toContain("/api/search?q=Holon");

    await screen.findByText("Holon Mall");
    const routeBtn = await screen.findByText("189");

    await user.click(routeBtn);
    expect(onSelectRoute).toHaveBeenCalledWith(expect.objectContaining({ route_id: "R189" }));

    await user.click(input);
    const stopBtn = await screen.findByText("Holon Mall");
    await user.click(stopBtn);
    expect(onSelectStop).toHaveBeenCalledWith(expect.objectContaining({ stop_id: "S_HOLON_MALL" }));

    await user.click(input);
    expect(await screen.findByRole("listbox")).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });
});
