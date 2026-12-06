"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { Logo } from "@/components/logo";
import { Alert, Button, Input, Label } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const { login, register, user } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (user) router.replace(mode === "register" ? "/onboarding" : params.get("next") || "/dashboard");
  }, [user, router, mode, params]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (mode === "register" && form.password.length < 8) return setError("Password must be at least 8 characters.");
    if (mode === "register" && !(/[a-z]/i.test(form.password) && /\d/.test(form.password)))
      return setError("Use at least one letter and one number in your password.");
    setBusy(true);
    try {
      if (mode === "login") await login(form.email, form.password);
      else await register(form.full_name, form.email, form.password);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="flex flex-col px-6 py-8 sm:px-12">
        <Logo />
        <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center">
          <h1 className="text-2xl font-semibold tracking-tight">{mode === "login" ? "Welcome back" : "Create your account"}</h1>
          <p className="mt-1.5 text-sm text-muted-foreground">
            {mode === "login" ? "Log in to continue your outreach." : "Takes a minute. Your resume stays private to your account."}
          </p>
          {params.get("expired") && <Alert tone="amber" className="mt-5">Your session expired. Please log in again.</Alert>}
          <form onSubmit={submit} className="mt-7 space-y-4">
            {mode === "register" && (
              <div>
                <Label htmlFor="name">Full name</Label>
                <Input id="name" required autoComplete="name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
              </div>
            )}
            <div>
              <Label htmlFor="email">Email</Label>
              <Input id="email" type="email" required autoComplete="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </div>
            <div>
              <Label htmlFor="password">Password</Label>
              <Input id="password" type="password" required minLength={mode === "register" ? 8 : 1} maxLength={72}
                autoComplete={mode === "login" ? "current-password" : "new-password"} value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })} />
              {mode === "register" && <p className="mt-1 text-[12px] text-muted-foreground">At least 8 characters, with a letter and a number.</p>}
            </div>
            {error && <Alert tone="red">{error}</Alert>}
            <Button type="submit" className="w-full" loading={busy}>{mode === "login" ? "Log in" : "Create account"}</Button>
          </form>
          <p className="mt-6 text-center text-[13px] text-muted-foreground">
            {mode === "login" ? <>New here? <Link className="font-medium text-primary hover:underline" href="/register">Create an account</Link></>
              : <>Already have an account? <Link className="font-medium text-primary hover:underline" href="/login">Log in</Link></>}
          </p>
        </div>
      </div>
      <div className="relative hidden overflow-hidden bg-sidebar lg:block">
        <div className="absolute inset-0 bg-[radial-gradient(70%_50%_at_70%_20%,rgba(99,102,241,0.35),transparent)]" />
        <div className="relative flex h-full flex-col justify-end p-12 text-white">
          <blockquote className="max-w-md text-[22px] font-medium leading-snug">
            “The best cold emails are short, specific and true. ReachPilot only writes what it can back up.”
          </blockquote>
          <div className="mt-6 grid max-w-md grid-cols-3 gap-4 text-[12.5px] text-slate-300">
            <div><div className="text-2xl font-semibold text-white">57</div>Indian startups, hand-researched</div>
            <div><div className="text-2xl font-semibold text-white">132</div>founders with cited sources</div>
            <div><div className="text-2xl font-semibold text-white">0</div>invented email addresses</div>
          </div>
        </div>
      </div>
    </div>
  );
}
