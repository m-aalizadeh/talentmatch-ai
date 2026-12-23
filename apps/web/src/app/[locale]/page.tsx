import { useTranslations } from "next-intl";
import { ThemeSwitcher } from "@/components/providers/theme-switcher";

export default function Home() {
  const t = useTranslations("HomePage");

  return (
    <main className="flex min-h-screen items-center justify-center bg-background p-8 text-foreground">
      <div className="w-full max-w-lg space-y-8 rounded-2xl border border-border bg-card p-8 shadow-sm">
        <div>
          <h1 className="text-2xl font-bold">{t("title")}</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            {t("description")}
          </p>
        </div>
        <div className="space-y-3">
          <h2 className="text-sm font-medium">{t("theme")}</h2>
          <ThemeSwitcher />
        </div>
        <div className="rounded-xl bg-secondary p-4 text-secondary-foreground">
          {t("ready")}
        </div>
      </div>
    </main>
  );
}
