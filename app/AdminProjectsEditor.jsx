"use client";

import { useCallback, useEffect, useState } from "react";
import { adminHeaders, apiRequest } from "./apiClient";

export default function AdminProjectsEditor({ token, onNotice }) {
  const [items, setItems] = useState([]);
  const [editing, setEditing] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const data = await apiRequest("/api/v1/admin/projects", { headers: adminHeaders(token) });
      setItems(data.items || []);
    } catch (error) { onNotice(error.message); }
  }, [token, onNotice]);

  useEffect(() => {
    const timer = window.setTimeout(load, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  function openEditor(item) {
    setEditing({ ...item, technologies: [...(item.technologies || [])] });
  }

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    try {
      await apiRequest(`/api/v1/admin/projects/${editing.slug}`, {
        method: "PUT",
        headers: adminHeaders(token, { "Content-Type": "application/json" }),
        body: JSON.stringify(editing),
      });
      await load();
      setEditing(null);
      onNotice("Project saved.");
    } catch (error) { onNotice(error.message); }
    finally { setBusy(false); }
  }

  async function togglePublished(item) {
    try {
      await apiRequest(`/api/v1/admin/projects/${item.slug}`, {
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
      await apiRequest("/api/v1/admin/projects/reorder", {
        method: "POST",
        headers: adminHeaders(token, { "Content-Type": "application/json" }),
        body: JSON.stringify({ slugs: next.map((item) => item.slug) }),
      });
    } catch (error) { onNotice(error.message); await load(); }
  }

  return (
    <section className="admin-view">
      <div className="list-heading"><div><p>SITE CONTENT / PROJECTS</p><h1>Selected work.</h1></div></div>
      <p className="content-list-editor-hint">Editing here covers the project summary card and its publish state. The full case-study write-up stays managed in code.</p>

      <div className="admin-list content-record-list">
        {items.map((item, index) => (
          <article key={item.slug}>
            <div className="post-list-main">
              <h2>{item.title} <small>{item.published ? "" : "· unpublished"}</small></h2>
              <p>{item.category}</p>
            </div>
            <div className="post-list-actions">
              <button type="button" onClick={() => move(index, -1)} disabled={index === 0} aria-label="Move up">↑</button>
              <button type="button" onClick={() => move(index, 1)} disabled={index === items.length - 1} aria-label="Move down">↓</button>
              <button type="button" onClick={() => togglePublished(item)}>{item.published ? "Unpublish" : "Publish"}</button>
              <button type="button" onClick={() => openEditor(item)}>Edit</button>
            </div>
          </article>
        ))}
        {items.length === 0 && <div className="admin-empty">No projects found.</div>}
      </div>

      {editing && (
        <form className="content-form" onSubmit={save}>
          <div className="editor-meta-grid content-form-grid">
            <label>Title<input required value={editing.title} onChange={(event) => setEditing({ ...editing, title: event.target.value })} /></label>
            <label>Category<input required value={editing.category} onChange={(event) => setEditing({ ...editing, category: event.target.value })} /></label>
            <label>Outcome<input required value={editing.outcome} onChange={(event) => setEditing({ ...editing, outcome: event.target.value })} /></label>
            <label>Repository URL<input value={editing.repository_url} onChange={(event) => setEditing({ ...editing, repository_url: event.target.value })} /></label>
            <label>Technologies<input value={editing.technologies.join(", ")} onChange={(event) => setEditing({ ...editing, technologies: event.target.value.split(",").map((v) => v.trim()).filter(Boolean) })} placeholder="Comma-separated" /></label>
            <label className="publish-toggle-label"><input type="checkbox" checked={editing.featured} onChange={(event) => setEditing({ ...editing, featured: event.target.checked })} /> Featured</label>
            <label className="publish-toggle-label"><input type="checkbox" checked={editing.published} onChange={(event) => setEditing({ ...editing, published: event.target.checked })} /> Published</label>
          </div>
          <label className="excerpt-label">Description<textarea rows={4} required value={editing.description} onChange={(event) => setEditing({ ...editing, description: event.target.value })} /></label>
          <div className="content-form-actions">
            <button type="button" onClick={() => setEditing(null)}>Cancel</button>
            <button type="submit" disabled={busy}>{busy ? "Saving…" : "Save project"}</button>
          </div>
        </form>
      )}
    </section>
  );
}
