import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import en from "../i18n/en.json";
import he from "../i18n/he.json";
import { I18nProvider, useI18n } from "../i18n/I18nContext";

function Probe() {
  const { lang, dir, toggleLang, t } = useI18n();
  return (
    <div>
      <span data-testid="meta">{`${lang}:${dir}`}</span>
      <span data-testid="label">{t("sourceStatic")}</span>
      <button type="button" onClick={toggleLang}>
        toggle
      </button>
    </div>
  );
}

describe("I18nContext & dictionaries", () => {
  it("defaults to Hebrew RTL and toggles immediately to English LTR", async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>
    );

    expect(document.documentElement.lang).toBe("he");
    expect(document.documentElement.dir).toBe("rtl");
    expect(screen.getByTestId("meta")).toHaveTextContent("he:rtl");
    expect(screen.getByTestId("label")).toHaveTextContent("לוח זמנים סטטי");

    await user.click(screen.getByRole("button", { name: "toggle" }));

    expect(document.documentElement.lang).toBe("en");
    expect(document.documentElement.dir).toBe("ltr");
    expect(screen.getByTestId("meta")).toHaveTextContent("en:ltr");
    expect(screen.getByTestId("label")).toHaveTextContent("Static Schedule");
  });

  it("maintains exact key parity between he.json and en.json", () => {
    const heKeys = Object.keys(he).sort();
    const enKeys = Object.keys(en).sort();
    expect(heKeys).toEqual(enKeys);
  });
});
