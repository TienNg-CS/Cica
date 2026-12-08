import type { ReactNode } from "react";

import { Card, CardContent } from "@/components/ui/card";

/** Narrow centred card used by the password pages. */
export function AuthCard({ title, description, children }: { title: string; description?: ReactNode; children: ReactNode }) {
  return (
    <div className="flex justify-center py-6 sm:py-12">
      <Card className="w-full max-w-md">
        <CardContent className="grid gap-5">
          <div className="grid gap-1.5">
            <h1 className="text-xl font-bold tracking-tight">{title}</h1>
            {description && <p className="text-sm text-muted-foreground">{description}</p>}
          </div>
          {children}
        </CardContent>
      </Card>
    </div>
  );
}
