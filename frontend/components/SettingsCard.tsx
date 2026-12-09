// Card layout shared by the account settings sections: a header with a title and a hint,
// content, and an optional footer strip for actions.

import type { ReactNode } from "react";

import { Card, CardAction, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

export function SettingsCard({
  title,
  description,
  action,
  footer,
  children,
  className,
  danger,
  testId,
}: {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  footer?: ReactNode;
  children?: ReactNode;
  className?: string;
  danger?: boolean;
  testId?: string;
}) {
  return (
    <Card className={cn("gap-0 py-0", danger && "ring-danger/30", className)} data-testid={testId}>
      <CardHeader className={cn("py-5 [--card-spacing:--spacing(6)]", children && "border-b")}>
        <CardTitle className={cn("text-lg", danger && "text-danger")}>{title}</CardTitle>
        {description && <CardDescription>{description}</CardDescription>}
        {action && <CardAction>{action}</CardAction>}
      </CardHeader>
      {children}
      {footer && <div className="flex flex-wrap items-center justify-between gap-3 border-t bg-muted/40 px-6 py-4">{footer}</div>}
    </Card>
  );
}

/** One setting: label and hint on the left, the control on the right. */
export function SettingRow({
  title,
  hint,
  children,
  htmlFor,
  className,
}: {
  title: ReactNode;
  hint?: ReactNode;
  children: ReactNode;
  htmlFor?: string;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-b px-6 py-4 last:border-b-0", className)}>
      <div className="min-w-0 flex-1 basis-60">
        {htmlFor ? (
          <label htmlFor={htmlFor} className="block cursor-pointer text-sm font-medium">
            {title}
          </label>
        ) : (
          <p className="text-sm font-medium">{title}</p>
        )}
        {hint && <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">{hint}</p>}
      </div>
      <div className="shrink-0">{children}</div>
    </div>
  );
}
