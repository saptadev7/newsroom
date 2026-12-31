"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

export default function LoginPage() {
  const router = useRouter();
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const response = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    });
    setBusy(false);
    if (response.ok) {
      router.replace("/");
      router.refresh();
      return;
    }
    setError("Wrong password.");
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-sm flex-col justify-center px-6">
      <h1 className="mb-1 text-2xl font-semibold tracking-tight">Newsroom</h1>
      <p className="mb-8 text-sm text-neutral-400">Editorial console</p>
      <form onSubmit={submit} className="space-y-3">
        <label className="block text-xs uppercase tracking-wider text-neutral-500">
          Password
        </label>
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoFocus
          autoComplete="current-password"
          className="w-full rounded-lg border border-line bg-panel px-4 py-3 text-base outline-none focus:border-neutral-500"
        />
        <button
          type="submit"
          disabled={busy || password.length === 0}
          className="w-full rounded-lg bg-white px-4 py-3 text-sm font-semibold text-ink disabled:opacity-40"
        >
          {busy ? "Checking…" : "Enter"}
        </button>
        {error ? <p className="text-sm text-accent">{error}</p> : null}
      </form>
    </main>
  );
}
