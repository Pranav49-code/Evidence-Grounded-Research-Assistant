"use client";

import * as React from "react";
import { createPortal } from "react-dom";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bell, Menu, Moon, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/components/auth/auth-provider";

const PAGE_TITLES: Record<string, string> = {
  "/dashboard": "Dashboard",
  "/documents": "Document Library",
  "/research": "Research Workspace",
  "/settings": "Settings",
};

function getTitle(pathname: string): string {
  for (const [prefix, label] of Object.entries(PAGE_TITLES)) {
    if (pathname === prefix || pathname.startsWith(prefix + "/")) return label;
  }
  return "Research Assistant";
}

export function TopBar({
  theme,
  onToggleTheme,
  onOpenNavigation,
}: {
  theme: "light" | "dark";
  onToggleTheme: () => void;
  onOpenNavigation: () => void;
}) {
  const title = getTitle(usePathname());
  const { user } = useAuth();
  const initial = (user?.name?.trim()?.[0] ?? "R").toUpperCase();
  const [notificationsOpen, setNotificationsOpen] = React.useState(false);
  const [dropdownPos, setDropdownPos] = React.useState<{ top: number; right: number } | null>(null);
  const bellContainerRef = React.useRef<HTMLDivElement>(null);
  const dropdownRef = React.useRef<HTMLDivElement>(null);

  const updateDropdownPosition = React.useCallback(() => {
    const rect = bellContainerRef.current?.getBoundingClientRect();
    if (!rect) return;
    setDropdownPos({
      top: rect.bottom + 8,
      right: Math.max(8, window.innerWidth - rect.right),
    });
  }, []);

  React.useEffect(() => {
    if (!notificationsOpen) return;
    updateDropdownPosition();
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setNotificationsOpen(false);
      }
    };
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as Node;
      if (
        bellContainerRef.current &&
        !bellContainerRef.current.contains(target) &&
        (!dropdownRef.current || !dropdownRef.current.contains(target))
      ) {
        setNotificationsOpen(false);
      }
    };
    window.addEventListener("resize", updateDropdownPosition);
    window.addEventListener("scroll", updateDropdownPosition, true);
    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handleClickOutside);
    return () => {
      window.removeEventListener("resize", updateDropdownPosition);
      window.removeEventListener("scroll", updateDropdownPosition, true);
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, [notificationsOpen, updateDropdownPosition]);

  return (
    <header className="flex h-[4.25rem] shrink-0 items-center gap-3 border-b border-border/80 bg-background/90 px-4 backdrop-blur-sm sm:px-6">
      <Button variant="ghost" size="icon" className="md:hidden" aria-label="Open navigation" onClick={onOpenNavigation}>
        <Menu className="h-[18px] w-[18px]" />
      </Button>
      <h1 className="min-w-0 flex-1 truncate text-sm font-semibold tracking-tight text-foreground">{title}</h1>
      <div className="flex items-center gap-1">
        <Button variant="ghost" size="icon" aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`} title={`Switch to ${theme === "dark" ? "light" : "dark"} theme`} onClick={onToggleTheme}>
          {theme === "dark" ? <Sun className="h-[17px] w-[17px]" /> : <Moon className="h-[17px] w-[17px]" />}
        </Button>
        <div ref={bellContainerRef} className="relative">
          <Button
            variant="ghost"
            size="icon"
            aria-label="Notifications"
            aria-expanded={notificationsOpen}
            aria-haspopup="dialog"
            title="Notifications"
            onClick={() => setNotificationsOpen((prev) => !prev)}
          >
            <Bell className="h-[17px] w-[17px]" />
          </Button>
          {notificationsOpen &&
            dropdownPos &&
            typeof document !== "undefined" &&
            createPortal(
              <div
                ref={dropdownRef}
                role="dialog"
                aria-label="Notifications"
                style={{ top: dropdownPos.top, right: dropdownPos.right }}
                className="fixed z-50 w-80 max-w-[calc(100vw-1rem)] rounded-xl border border-border bg-card p-4 text-card-foreground shadow-lg"
              >
                <div className="flex items-center gap-2 border-b border-border pb-3">
                  <Bell className="h-4 w-4 text-primary" aria-hidden="true" />
                  <h2 className="text-sm font-semibold text-foreground">Notifications</h2>
                </div>
                <div className="py-6 text-center">
                  <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-muted text-muted-foreground">
                    <Bell className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <p className="text-sm font-medium text-foreground">
                    New updates will be announced here.
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Stay tuned for important ResearchAI updates and announcements.
                  </p>
                </div>
              </div>,
              document.body
            )}
        </div>
        <Link
          href="/settings#profile"
          aria-label="Open profile settings"
          title="Profile settings"
          className="ml-1 flex h-8 w-8 items-center justify-center overflow-hidden rounded-full border border-border bg-card text-xs font-semibold text-foreground transition-colors hover:border-primary/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {user?.profile_photo_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={user.profile_photo_url}
              alt={`${user.name} profile`}
              className="h-full w-full object-cover"
            />
          ) : (
            initial
          )}
        </Link>
      </div>
    </header>
  );
}
