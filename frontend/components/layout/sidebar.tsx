"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Library,
  Search,
  Settings,
  PanelLeftClose,
  PanelLeftOpen,
  FlaskConical,
  LogOut,
  X,
} from "lucide-react";
import { useAuth } from "@/components/auth/auth-provider";
import { cn } from "@/lib/utils";

interface NavItem {
  label: string;
  href: string;
  icon: React.ElementType;
}

const primaryNav: NavItem[] = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { label: "Documents", href: "/documents", icon: Library },
  { label: "Research", href: "/research", icon: Search },
];
const secondaryNav: NavItem[] = [{ label: "Settings", href: "/settings", icon: Settings }];

function NavLink({ item, collapsed, onNavigate }: { item: NavItem; collapsed: boolean; onNavigate?: () => void }) {
  const pathname = usePathname();
  const isActive = pathname === item.href || pathname.startsWith(item.href + "/");
  const Icon = item.icon;

  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      className={cn(
        "group relative flex min-h-10 items-center gap-3 rounded-md px-3 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400",
        isActive
          ? "bg-sidebar-accent text-sidebar-accent-foreground shadow-sm"
          : "text-sidebar-foreground/70 hover:bg-sidebar-accent/70 hover:text-sidebar-foreground"
      )}
      aria-current={isActive ? "page" : undefined}
      title={collapsed ? item.label : undefined}
    >
      <Icon className={cn("h-[18px] w-[18px] shrink-0", isActive ? "text-teal-500" : "opacity-75 group-hover:opacity-100")} aria-hidden="true" />
      {!collapsed && <span className="truncate">{item.label}</span>}
      {!collapsed && <span aria-hidden="true" className={cn("absolute bottom-0 left-3 h-0.5 rounded-full bg-teal-400 transition-[width,opacity] duration-200", isActive ? "w-6 opacity-100" : "w-0 opacity-0 group-hover:w-6 group-hover:opacity-100")} />}
    </Link>
  );
}

interface SidebarProps {
  collapsed: boolean;
  mobileOpen: boolean;
  onToggle: () => void;
  onMobileClose: () => void;
}

export function Sidebar({ collapsed, mobileOpen, onToggle, onMobileClose }: SidebarProps) {
  const { user, logout } = useAuth();
  const [loggingOut, setLoggingOut] = React.useState(false);
  const isCollapsed = collapsed && !mobileOpen;
  React.useEffect(() => {
    if (!mobileOpen) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") onMobileClose();
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [mobileOpen, onMobileClose]);

  return (
    <>
      {mobileOpen && (
        <button
          className="fixed inset-0 z-40 bg-slate-950/45 backdrop-blur-[1px] md:hidden"
          aria-label="Close navigation menu"
          onClick={onMobileClose}
        />
      )}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex h-[100dvh] w-[17rem] flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground shadow-xl transition-[width,transform] duration-200 ease-out md:relative md:z-auto md:translate-x-0 md:shadow-none",
          isCollapsed ? "md:w-[4.25rem]" : "md:w-[17rem]",
          mobileOpen ? "translate-x-0" : "-translate-x-full",
          "md:flex",
        )}
        aria-label="Primary navigation"
        aria-modal={mobileOpen ? "true" : undefined}
        role={mobileOpen ? "dialog" : undefined}
      >
        <div className={cn("flex h-[4.25rem] shrink-0 items-center border-b border-sidebar-border px-4", isCollapsed ? "justify-center" : "justify-between")}>
          <Link href="/dashboard" onClick={onMobileClose} className="flex min-w-0 items-center gap-3 rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-teal-500 text-slate-950 shadow-sm">
              <FlaskConical className="h-[18px] w-[18px]" aria-hidden="true" />
            </span>
            {!isCollapsed && <span className="min-w-0"><span className="block truncate text-sm font-semibold tracking-tight">ResearchAI</span><span className="block truncate text-[11px] text-sidebar-foreground/55">Evidence-grounded workspace</span></span>}
          </Link>
          <button onClick={onMobileClose} className="rounded-md p-2 text-sidebar-foreground/60 hover:bg-sidebar-accent md:hidden" aria-label="Close navigation">
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex flex-1 flex-col gap-1 overflow-y-auto px-3 py-5" aria-label="Main">
          <p className={cn("mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-sidebar-foreground/40", isCollapsed && "sr-only")}>Workspace</p>
          {primaryNav.map((item) => <NavLink key={item.href} item={item} collapsed={isCollapsed} onNavigate={onMobileClose} />)}
        </nav>

        <div className="border-t border-sidebar-border px-3 py-3">
          {user && !isCollapsed && (
            <div className="mb-2 rounded-md bg-sidebar-accent/40 px-3 py-2">
              <p className="truncate text-xs font-medium text-sidebar-foreground">{user.name}</p>
              <p className="truncate text-[11px] text-sidebar-foreground/60">{user.email}</p>
            </div>
          )}
          {secondaryNav.map((item) => <NavLink key={item.href} item={item} collapsed={isCollapsed} onNavigate={onMobileClose} />)}
          <button
            onClick={async () => {
              if (loggingOut) return;
              setLoggingOut(true);
              await logout();
            }}
            disabled={loggingOut}
            className="mt-1 flex min-h-10 w-full items-center gap-3 rounded-md px-3 text-sm font-medium text-sidebar-foreground/70 transition-colors hover:bg-sidebar-accent hover:text-sidebar-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400 disabled:opacity-60"
            aria-label="Sign out"
            title={isCollapsed ? "Sign out" : undefined}
          >
            <LogOut className="h-[18px] w-[18px] shrink-0 opacity-75" aria-hidden="true" />
            {!isCollapsed && <span>{loggingOut ? "Signing out..." : "Sign out"}</span>}
          </button>
          <button
            onClick={onToggle}
            className="mt-1 hidden min-h-10 w-full items-center gap-3 rounded-md px-3 text-sm font-medium text-sidebar-foreground/65 transition-colors hover:bg-sidebar-accent hover:text-sidebar-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400 md:flex"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <PanelLeftOpen className="h-[18px] w-[18px] shrink-0" /> : <><PanelLeftClose className="h-[18px] w-[18px] shrink-0" /><span>Collapse sidebar</span></>}
          </button>
        </div>
      </aside>
    </>
  );
}
