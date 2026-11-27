import { FileText, CheckCircle2, Loader2, AlertTriangle } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { DocumentLibraryItem } from "@/types";

interface OverviewMetric {
  label: string;
  value: string;
  caption: string;
  icon: React.ElementType;
  color: string;
  bg: string;
}

const OVERVIEW_PLACEHOLDERS: OverviewMetric[] = [
  {
    label: "Total Documents",
    value: "—",
    caption: "Live totals unavailable",
    icon: FileText,
    color: "text-primary",
    bg: "bg-primary/10",
  },
  {
    label: "Ready Documents",
    value: "—",
    caption: "Live totals unavailable",
    icon: CheckCircle2,
    color: "text-emerald-700 dark:text-emerald-400",
    bg: "bg-emerald-500/10",
  },
  {
    label: "Processing Documents",
    value: "—",
    caption: "Live totals unavailable",
    icon: Loader2,
    color: "text-amber-700 dark:text-amber-400",
    bg: "bg-amber-500/10",
  },
  {
    label: "Failed Documents",
    value: "—",
    caption: "Live totals unavailable",
    icon: AlertTriangle,
    color: "text-destructive",
    bg: "bg-destructive/10",
  },
];

export function DocumentOverview({ documents, loading }: { documents: DocumentLibraryItem[]; loading: boolean }) {
  const metrics = OVERVIEW_PLACEHOLDERS.map((metric, index) => ({
    ...metric,
    value: loading ? "—" : String([
      documents.length,
      documents.filter((document) => document.status === "ready").length,
      documents.filter((document) => document.status === "ingesting").length,
      documents.filter((document) => document.status === "failed_cleanup_required").length,
    ][index]),
    caption: loading ? "Loading registry…" : "From document registry",
  }));
  return (
    <section aria-labelledby="documents-overview-heading">
      <div className="mb-3 flex items-center gap-2">
        <h3 id="documents-overview-heading" className="text-sm font-semibold text-foreground">
          Overview
        </h3>
        <Badge variant="outline" className="text-[10px]">
          Live registry
        </Badge>
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {metrics.map((metric) => {
          const Icon = metric.icon;
          return (
            <Card key={metric.label} className="dashboard-stat-card">
              <CardContent className="p-4 sm:p-5">
                <div className="flex items-center gap-3 sm:gap-4">
                  <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg ${metric.bg}`}>
                    <Icon className={`h-5 w-5 ${metric.color}`} aria-hidden="true" />
                  </div>
                  <div className="min-w-0">
                    <p className="truncate text-xs font-medium text-muted-foreground">
                      {metric.label}
                    </p>
                    <p className="text-xl font-semibold leading-tight text-foreground">
                      {metric.value}
                    </p>
                  </div>
                </div>
                <p className="mt-3 text-[11px] text-muted-foreground/75">
                  {metric.caption}
                </p>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </section>
  );
}
