"use client";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { apiAsset } from "@/lib/api";
import type { User } from "@/lib/types";
import { cn } from "@/lib/utils";

/** The person's profile picture, or the first letter of their email. */
export function UserAvatar({ user, name, className, fallbackClassName }: {
  user: User;
  name?: string;
  className?: string;
  fallbackClassName?: string;
}) {
  const initial = (name || user.email).trim().slice(0, 1).toUpperCase();
  return (
    <Avatar className={className}>
      {user.avatar_url && <AvatarImage src={apiAsset(user.avatar_url)} alt="Ảnh đại diện" className="object-cover" />}
      <AvatarFallback className={cn("bg-accent font-semibold text-accent-foreground", fallbackClassName)}>{initial}</AvatarFallback>
    </Avatar>
  );
}
