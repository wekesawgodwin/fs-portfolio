"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { apiRequest } from "./apiClient";

export default function AdminLogin() {
  const [form, setForm] = useState({ email: "", password: "" });
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (window.localStorage.getItem("portfolio_admin_token")) window.location.replace("/admin");
  }, []);

  async function submit(event) {
    event.preventDefault();
    setLoading(true);
    setNotice("");
    try {
      const data = await apiRequest("/api/v1/admin/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(form) });
      window.localStorage.setItem("portfolio_admin_token", data.access_token);
      window.location.assign("/admin");
    } catch (error) {
      setNotice(error.message || "Unable to sign in. Confirm that the API is running.");
    } finally {
      setLoading(false);
    }
  }

  return <main className="admin-login-shell"><section className="admin-login-story"><Link className="blog-brand light" href="/"><span>GW.</span><small>CONTROL ROOM</small></Link><div><p className="admin-signal"><i /> PRIVATE EDITORIAL SYSTEM</p><h1>Shape the signal.<br /><em>Publish with intent.</em></h1><p>Write richly formatted field notes, manage the conversation, and understand what readers respond to—all in one warm, focused workspace.</p></div><div className="login-system"><span>POSTGRES / CONNECTED</span><span>MEDIA / PERSISTENT</span><span>EDITOR / READY</span></div></section><section className="admin-login-panel"><div className="login-card"><p className="admin-overline">ADMIN ACCESS / 001</p><h2>Welcome back.</h2><p>Use the credentials defined in your backend environment.</p><form onSubmit={submit}><label>Email address<input autoFocus required type="email" autoComplete="username" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} placeholder="admin@example.com" /></label><label>Password<input required type="password" autoComplete="current-password" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} placeholder="••••••••••••" /></label><button disabled={loading} type="submit">{loading ? "Authenticating…" : "Enter the control room"}<span>→</span></button>{notice && <p className="login-notice" role="alert">{notice}</p>}</form><div className="login-help"><span>Local setup?</span><code>docker compose up --build</code></div><Link className="back-link" href="/blog">← Return to the public blog</Link></div></section></main>;
}
