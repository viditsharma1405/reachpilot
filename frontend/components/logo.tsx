import Link from "next/link";

import { cn } from "@/lib/utils";

export function Logo({ dark, className }: { dark?: boolean; className?: string }) {
  return (
    <Link href="/" className={cn("flex items-center gap-2", className)}>
      <svg viewBox="0 0 28 28" className="size-7" aria-hidden>
        <rect width="28" height="28" rx="7" className="fill-indigo-500" />
        <path d="M8 19.5 14 7l6 12.5-6-3.2-6 3.2Z" fill="white" />
      </svg>
      <span className={cn("text-[15px] font-semibold tracking-tight", dark ? "text-white" : "text-foreground")}>ReachPilot</span>
    </Link>
  );
}
