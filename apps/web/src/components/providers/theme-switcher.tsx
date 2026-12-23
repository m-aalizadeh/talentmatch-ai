"use client";

import { useTheme } from "./theme-provider";

const themes = [
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
  { value: "system", label: "System" },
] as const;

export function ThemeSwitcher() {
  const { theme, setTheme } = useTheme();

  return (
    <div
      className="inline-flex items-center gap-1 rounded-lg border border-border bg-card p-1"
      aria-label="Theme selection"
    >
      {themes.map((item) => (
        <button
          key={item.value}
          type="button"
          onClick={() => setTheme(item.value)}
          aria-pressed={theme === item.value}
          className={`rounded-md px-3 py-1.5 text-sm transition-colors ${
            theme === item.value
              ? "bg-primary text-primary-foreground"
              : "text-muted-foreground hover:bg-muted"
          }`}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}
