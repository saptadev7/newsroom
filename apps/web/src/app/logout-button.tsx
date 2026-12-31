"use client";

import { useRouter } from "next/navigation";

export function LogoutButton() {
  const router = useRouter();
  return (
    <button
      onClick={async () => {
        await fetch("/api/logout", { method: "POST" });
        router.replace("/login");
        router.refresh();
      }}
      className="text-xs text-neutral-500 underline-offset-4 hover:text-neutral-300 hover:underline"
    >
      sign out
    </button>
  );
}
