"use client";

import * as React from "react";
import {
  AlertCircle,
  FileText,
  Search,
  TrendingUp,
  Clock,
  ArrowRight,
  BookOpen,
  Sparkles,
  BarChart2,
  Library,
  RefreshCw,
  Settings,
  MessageSquare,
} from "lucide-react";
import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { apiClient, ApiError } from "@/lib/api";
import { formatRelativeTime } from "@/lib/utils";
import type { ApiConversationSummary, ApiDashboardStats, ApiDocument } from "@/types";

const STAT_CARDS: {
  key: keyof ApiDashboardStats;
  label: string;
  icon: React.ElementType;
  color: string;
  bg: string;
}[] = [
  {
    key: "total_documents",
    label: "Total Documents",
    icon: FileText,
    color: "text-primary",
    bg: "bg-primary/10",
  },
  {
    key: "research_queries",
    label: "Research Queries",
    icon: Search,
    color: "text-slate-600 dark:text-slate-300",
    bg: "bg-slate-100 dark:bg-slate-800",
  },
  {
    key: "verified_answers",
    label: "Verified Answers",
    icon: TrendingUp,
    color: "text-primary",
    bg: "bg-primary/10",
  },
  {
    key: "abstained_answers",
    label: "Abstained Answers",
    icon: BarChart2,
    color: "text-amber-700 dark:text-amber-300",
    bg: "bg-amber-100/70 dark:bg-amber-900/25",
  },
];

type RecentActivityEntry =
  | {
      id: string;
      type: "upload";
      documentId: string;
      title: string;
      description: string;
      timestamp: string | null;
      sortTime: number;
    }
  | {
      id: string;
      type: "conversation";
      conversationId: string;
      title: string;
      description: string;
      timestamp: string | null;
      sortTime: number;
    };

function parseTimestampMs(value?: string | null): number {
  if (!value) return 0;
  const ms = Date.parse(value);
  return Number.isNaN(ms) ? 0 : ms;
}

function formatDocumentStatus(status?: string | null): string {
  if (status === "ready") return "Successfully indexed";
  if (status === "ingesting") return "Indexing in progress";
  if (status === "failed_cleanup_required") return "Indexing failed";
  return status ? status.replace(/_/g, " ") : "Uploaded";
}

function formatActivityTime(timestamp: string | null): string {
  if (!timestamp) return "Recently";
  const ms = Date.parse(timestamp);
  if (Number.isNaN(ms)) return "Recently";
  return formatRelativeTime(timestamp);
}

function buildRecentActivity(
  documents: ApiDocument[],
  conversations: ApiConversationSummary[]
): RecentActivityEntry[] {
  const uploadItems: RecentActivityEntry[] = documents.map((doc) => {
    const timestamp = doc.created_at || doc.updated_at || null;
    const filename = doc.original_filename || doc.filename || "Untitled document.pdf";
    return {
      id: `upload-${doc.document_id}`,
      type: "upload",
      documentId: doc.document_id,
      title: `Uploaded ${filename}`,
      description: `Document uploaded · ${formatDocumentStatus(doc.status)}`,
      timestamp,
      sortTime: parseTimestampMs(timestamp),
    };
  });

  const conversationItems: RecentActivityEntry[] = conversations.map((conv) => {
    const timestamp = conv.updated_at || conv.created_at || null;
    const count = typeof conv.message_count === "number" ? conv.message_count : 0;
    return {
      id: `conv-${conv.id}`,
      type: "conversation",
      conversationId: conv.id,
      title: conv.title || "Untitled conversation",
      description: `Research conversation · ${count} ${count === 1 ? "message" : "messages"}`,
      timestamp,
      sortTime: parseTimestampMs(timestamp),
    };
  });

  return [...uploadItems, ...conversationItems]
    .sort((a, b) => b.sortTime - a.sortTime)
    .slice(0, 5);
}

// ─── Stat card ────────────────────────────────────────────────────────────────

function StatCard({
  label,
  value,
  loading,
  icon: Icon,
  color,
  bg,
}: {
  label: string;
  value: number;
  loading: boolean;
  icon: React.ElementType;
  color: string;
  bg: string;
}) {
  return (
    <Card className="dashboard-stat-card">
      <CardContent className="p-5">
        <div className="flex items-center gap-4">
          <div className={`flex h-10 w-10 items-center justify-center rounded-lg ${bg}`}>
            <Icon className={`h-5 w-5 ${color}`} />
          </div>
          <div>
            <p className="text-xs font-medium text-muted-foreground">{label}</p>
            {loading ? (
              <div className="mt-1 h-6 w-10 animate-pulse rounded bg-muted" aria-label={`Loading ${label}`} />
            ) : (
              <p className="text-xl font-semibold text-foreground leading-tight">
                {value}
              </p>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

// ─── Activity item ────────────────────────────────────────────────────────────

function ActivityItem({
  item,
}: {
  item: RecentActivityEntry;
}) {
  const href =
    item.type === "upload"
      ? `/documents?document=${encodeURIComponent(item.documentId)}`
      : `/research?conversation=${encodeURIComponent(item.conversationId)}`;
  const Icon = item.type === "upload" ? FileText : MessageSquare;

  return (
    <Link
      href={href}
      className="group -mx-2 flex items-start gap-3 rounded-md px-2 py-3 transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
    >
      <div
        className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full ${
          item.type === "conversation"
            ? "bg-primary/10 text-primary"
            : "bg-secondary text-secondary-foreground"
        }`}
      >
        <Icon className="h-3.5 w-3.5" aria-hidden="true" />
      </div>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-foreground transition-colors group-hover:text-primary">
          {item.title}
        </p>
        <p className="truncate text-xs text-muted-foreground">{item.description}</p>
      </div>
      <span className="shrink-0 text-xs text-muted-foreground">
        {formatActivityTime(item.timestamp)}
      </span>
    </Link>
  );
}

// ─── Main dashboard page ──────────────────────────────────────────────────────

export function DashboardPage() {
  const [stats, setStats] = React.useState<ApiDashboardStats>({
    total_documents: 0,
    research_queries: 0,
    verified_answers: 0,
    abstained_answers: 0,
  });
  const [statsLoading, setStatsLoading] = React.useState(true);
  const [statsError, setStatsError] = React.useState("");
  const [recentActivity, setRecentActivity] = React.useState<RecentActivityEntry[]>([]);
  const [activityLoading, setActivityLoading] = React.useState(true);
  const [activityError, setActivityError] = React.useState("");
  const [reloadKey, setReloadKey] = React.useState(0);

  React.useEffect(() => {
    const controller = new AbortController();
    setStatsLoading(true);
    setStatsError("");
    setActivityLoading(true);
    setActivityError("");

    apiClient
      .getDashboardStats({ signal: controller.signal })
      .then((data) => {
        setStats(data);
      })
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) {
          setStatsError(
            reason instanceof ApiError
              ? reason.message
              : "Unable to load dashboard statistics."
          );
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setStatsLoading(false);
      });

    Promise.allSettled([
      apiClient.getDocuments({ signal: controller.signal }),
      apiClient.getConversations({ signal: controller.signal }),
    ])
      .then(([docsResult, convsResult]) => {
        if (controller.signal.aborted) return;
        const docs = docsResult.status === "fulfilled" ? docsResult.value : [];
        const convs = convsResult.status === "fulfilled" ? convsResult.value : [];

        if (docsResult.status === "rejected" && convsResult.status === "rejected") {
          const reason = docsResult.reason;
          setActivityError(
            reason instanceof ApiError
              ? reason.message
              : "Unable to load recent activity."
          );
          setRecentActivity([]);
        } else {
          setRecentActivity(buildRecentActivity(docs, convs));
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setActivityLoading(false);
      });

    return () => controller.abort();
  }, [reloadKey]);

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 py-7 sm:px-6 lg:px-9">
      {/* Project hero */}
      <section className="hero-atmosphere relative isolate overflow-hidden rounded-xl border border-border/80 bg-card px-5 py-7 shadow-card sm:px-8 sm:py-9 lg:px-10" aria-labelledby="dashboard-hero-title">
        <div aria-hidden="true" className="pointer-events-none absolute -right-12 -top-16 -z-10 h-64 w-64 rounded-full border border-primary/10 sm:right-5 sm:top-1/2 sm:-translate-y-1/2">
          <div className="absolute inset-6 rounded-full border border-primary/10" />
          <div className="absolute inset-12 rounded-full border border-primary/10" />
          <div className="absolute right-9 top-10 h-2.5 w-2.5 rounded-full bg-primary/45 shadow-[0_0_0_6px_hsl(var(--primary)/0.08)]" />
        </div>
        <div className="max-w-3xl">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/[0.06] px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-primary">
            <Library className="h-3.5 w-3.5" aria-hidden="true" /> Evidence-led research
          </div>
          <h2 id="dashboard-hero-title" className="max-w-3xl text-[2.15rem] font-semibold leading-[1.08] tracking-[-0.045em] text-foreground sm:text-5xl lg:text-[3.4rem]">
            Evidence-Grounded <span className="text-primary">AI Research Assistant</span>
          </h2>
          <p className="mt-4 text-lg font-medium tracking-tight text-foreground/80 sm:mt-5 sm:text-xl">
            Research with evidence. Answers you can verify.
          </p>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground sm:text-base sm:leading-7">
            Upload research papers, ask questions, and explore AI-generated answers backed by verifiable evidence.
          </p>
        </div>
      </section>

      {/* Quick-action entry points */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <Card className="dashboard-entry-card group border-primary/25 transition-colors hover:border-primary/45 hover:bg-primary/[0.025]">
          <CardHeader className="pb-2">
            <div className="flex items-center gap-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-md bg-primary/10">
                <Sparkles className="h-4 w-4 text-primary" />
              </div>
              <CardTitle>Research Workspace</CardTitle>
            </div>
            <CardDescription className="text-sm">
              Ask evidence-grounded questions across your document library. Every answer is cited.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild size="sm" className="gap-1.5">
              <Link href="/research">
                Start researching
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </Button>
          </CardContent>
        </Card>

        <Card className="dashboard-entry-card group transition-colors hover:border-secondary-foreground/20 hover:bg-secondary/35">
          <CardHeader className="pb-2">
            <div className="flex items-center gap-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-md bg-secondary">
                <BookOpen className="h-4 w-4 text-secondary-foreground" />
              </div>
              <CardTitle>Document Library</CardTitle>
            </div>
            <CardDescription className="text-sm">
              View, manage, and browse your ingested research documents and papers.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild size="sm" className="gap-1.5">
              <Link href="/documents">
                Browse documents
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </Button>
          </CardContent>
        </Card>

        <Card className="dashboard-entry-card group transition-colors hover:border-secondary-foreground/20 hover:bg-secondary/35">
          <CardHeader className="pb-2">
            <div className="flex items-center gap-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-md bg-secondary">
                <Settings className="h-4 w-4 text-secondary-foreground" />
              </div>
              <CardTitle>Settings</CardTitle>
            </div>
            <CardDescription className="text-sm">
              Review workspace preferences and appearance.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild size="sm" className="gap-1.5">
              <Link href="/settings">
                Open settings
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </Button>
          </CardContent>
        </Card>
      </div>

      {/* Stats row */}
      <div>
        <div className="mb-3 flex items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-foreground">Overview</h3>
          {statsError && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-7 gap-1.5 text-xs text-destructive hover:text-destructive"
              onClick={() => setReloadKey((k) => k + 1)}
            >
              <RefreshCw className="h-3 w-3" aria-hidden="true" />
              Retry
            </Button>
          )}
        </div>
        {statsError ? (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-card p-4 text-sm text-destructive"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{statsError}</span>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {STAT_CARDS.map((s) => (
              <StatCard
                key={s.key}
                label={s.label}
                value={stats[s.key]}
                loading={statsLoading}
                icon={s.icon}
                color={s.color}
                bg={s.bg}
              />
            ))}
          </div>
        )}
      </div>

      {/* Recent activity */}
      <div>
        <div className="mb-3 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Clock className="h-4 w-4 text-muted-foreground" />
            <h3 className="text-sm font-semibold text-foreground">Recent Activity</h3>
          </div>
          {activityError && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-7 gap-1.5 text-xs text-destructive hover:text-destructive"
              onClick={() => setReloadKey((k) => k + 1)}
            >
              <RefreshCw className="h-3 w-3" aria-hidden="true" />
              Retry
            </Button>
          )}
        </div>
        {activityError ? (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-card p-4 text-sm text-destructive"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{activityError}</span>
          </div>
        ) : (
          <Card>
            <CardContent className="px-6 py-0 divide-y divide-border">
              {activityLoading ? (
                Array.from({ length: 3 }).map((_, idx) => (
                  <div key={idx} className="flex items-start gap-3 py-3">
                    <div className="mt-0.5 h-7 w-7 shrink-0 animate-pulse rounded-full bg-muted" />
                    <div className="flex-1 space-y-2">
                      <div className="h-4 w-3/5 animate-pulse rounded bg-muted" />
                      <div className="h-3 w-2/5 animate-pulse rounded bg-muted" />
                    </div>
                    <div className="h-3 w-16 shrink-0 animate-pulse rounded bg-muted" />
                  </div>
                ))
              ) : recentActivity.length === 0 ? (
                <div className="py-8 text-center">
                  <p className="text-sm font-medium text-foreground">
                    No recent activity yet.
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Upload a research paper or start a conversation to see your activity here.
                  </p>
                </div>
              ) : (
                recentActivity.map((item) => (
                  <ActivityItem key={item.id} item={item} />
                ))
              )}
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
