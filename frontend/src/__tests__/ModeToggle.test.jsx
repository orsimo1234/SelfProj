import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import ModeToggle from "../components/ModeToggle";
import { I18nProvider } from "../i18n/I18nContext";

describe("ModeToggle", () => {
  it("toggles between Static and Live and hides fallback badge when live succeeds", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();

    render(
      <I18nProvider initialLang="en">
        <ModeToggle mode="live" activeDataSource="live" onChange={onChange} />
      </I18nProvider>
    );

    expect(screen.getByRole("radio", { name: "Live" })).toHaveAttribute("aria-checked", "true");
    expect(screen.queryByText("Fallback")).not.toBeInTheDocument();

    await user.click(screen.getByRole("radio", { name: "Static" }));
    expect(onChange).toHaveBeenCalledWith("static");
  });

  it("displays fallback badge when mode is live and activeDataSource is fallback", () => {
    render(
      <I18nProvider initialLang="en">
        <ModeToggle mode="live" activeDataSource="fallback" onChange={vi.fn()} />
      </I18nProvider>
    );

    expect(screen.getByText("Fallback")).toBeInTheDocument();
  });
});
