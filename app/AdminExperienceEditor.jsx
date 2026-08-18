"use client";

import { useCallback, useEffect, useState } from "react";
import { adminHeaders, apiRequest } from "./apiClient";

const EMPTY = { id: null, period: "", role: "", company: "", location: "", summary: "", achievements: [], technologies: [], published: true };

export default function AdminExperienceEditor({ token, onNotice }) {
  const [items, setItems] = useState([]);
  const [editing, setEditing] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const data = await apiRequest("/api/v1/admin/experiences", { headers: adminHeaders(token) });
      setItems(data.items || []);
    } catch (error) { onNotice(error.message); }
  }, [token, onNotice]);

  useEffect(() => {
    const timer = window.setTimeout(load, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  function openEditor(item = EMPTY) {
    setEditing({ ...EMPTY, ...item, achievements: [...(item.achievements || [])], technologies: [...(item.technologies || [])] });
  }

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    try {
      const path = editing.id ? `/api/v1/admin/experiences/${editing.id}` : "/api/v1/admin/experiences";
      const method = editing.id ? "PUT" : "POST";
      await apiRequest(path, { method, headers: adminHeaders(token, { "Content-Type": "application/json" }), body: JSON.stringify(editing) });
      await load();
      setEditing(null);
      onNotice("Experience saved.");
    } catch (error) { onNotice(error.message); }
    finally { setBusy(false); }
  }

  async function remove(item) {
    if (!window.confirm(`Delete the "${item.role}" entry?`)) return;
    try {
      await apiRequest(`/api/v1/admin/experiences/${item.id}`, { method: "DELETE", headers: adminHeaders(token) });
      await load();
      onNotice("Experience deleted.");
    } catch (error) { onNotice(error.message); }
  }

  async function togglePublished(item) {
    try {
      await apiRequest(`/api/v1/admin/experiences/${item.id}`, {
        method: "PUT",
        headers: adminHeaders(token, { "Content-Type": "application/json" }),
        body: JSON.stringify({ ...item, published: !item.published }),
      });
      await load();
    } catch (error) { onNotice(error.message); }
  }

  async function move(index, delta) {
    const target = index + delta;
    if (target < 0 || target >= items.length) return;
    const next = [...items];
    [next[index], next[target]] = [next[target], next[index]];
    setItems(next);
    try {
      await apiRequest("/api/v1/admin/experiences/reorder", {
        method: "POST",
        headers: adminHeaders(token, { "Content-Type": "application/json" }),
        body: JSON.stringify({ ids: next.map((item) => item.id) }),
      });
    } catch (error) { onNotice(error.message); await load(); }
  }

  return (
    <section className="admin-view">
      <div className="list-heading"><div><p>SITE CONTENT / EXPERIENCE</p><h1>Work history.</h1></div><button type="button" onClick={() => openEditor()}>New entry ＋</button></div>

      <div className="admin-list content-record-list">
        {items.map((item, index) => (
          <article key={item.id}>
            <div className="post-list-main">
              <h2>{item.role} <small>{item.published ? "" : "· unpublished"}</small></h2>
              <p>{item.company} · {item.location} · {item.period}</p>
            </div>
            <div className="post-list-actions">
              <button type="button" onClick={() => move(index, -1)} disabled={index === 0} aria-label="Move up">↑</button>
              <button type="button" onClick={() => move(index, 1)} disabled={index === items.length - 1} aria-label="Move down">↓</button>
              <button type="button" onClick={() => togglePublished(item)}>{item.published ? "Unpublish" : "Publish"}</button>
              <button type="button" onClick={() => openEditor(item)}>Edit</button>
              <button className="danger" type="button" onClick={() => remove(item)}>Delete</button>
            </div>
          </article>
        ))}
        {items.length === 0 && <div className="admin-empty">No experience entries yet.</div>}
      </div>

      {editing && (
        <form className="content-form" onSubmit={save}>
          <div className="editor-meta-grid content-form-grid">
            <label>Period<input required value={editing.period} onChange={(event) => setEditing({ ...editing, period: event.target.value })} placeholder="2023 — Present" /></label>
            <label>Role<input required value={editing.role} onChange={(event) => setEditing({ ...editing, role: event.target.value })} /></label>
            <label>Company<input required value={editing.company} onChange={(event) => setEditing({ ...editing, company: event.target.value })} /></label>
            <label>Location<input required value={editing.location} onChange={(event) => setEditing({ ...editing, location: event.target.value })} /></label>
            <label>Technologies<input value={editing.technologies.join(", ")} onChange={(event) => setEditing({ ...editing, technologies: event.target.value.split(",").map((v) => v.trim()).filter(Boolean) })} placeholder="Comma-separated" /></label>
            <label className="publish-toggle-label"><input type="checkbox" checked={editing.published} onChange={(event) => setEditing({ ...editing, published: event.target.checked })} /> Published</label>
          </div>
          <label className="excerpt-label">Summary<textarea rows={3} required value={editing.summary} onChange={(event) => setEditing({ ...editing, summary: event.target.value })} /></label>
          <label className="excerpt-label">Achievements (one per line)<textarea rows={4} value={editing.achievements.join("\n")} onChange={(event) => setEditing({ ...editing, achievements: event.target.value.split("\n").map((v) => v.trim()).filter(Boolean) })} /></label>
          <div className="content-form-actions">
            <button type="button" onClick={() => setEditing(null)}>Cancel</button>
            <button type="submit" disabled={busy}>{busy ? "Saving…" : "Save entry"}</button>
          </div>
        </form>
      )}
    </section>
  );
}
