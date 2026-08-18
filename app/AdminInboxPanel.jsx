"use client";

import { useCallback, useEffect, useState } from "react";
import { adminHeaders, apiRequest } from "./apiClient";

function formatDate(value) {
  return value ? new Intl.DateTimeFormat(undefined, { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }).format(new Date(value)) : "";
}

export default function AdminInboxPanel({ token, onNotice }) {
  const [items, setItems] = useState([]);

  const load = useCallback(async () => {
    try {
      const data = await apiRequest("/api/v1/admin/inbox", { headers: adminHeaders(token) });
      setItems(data.items || []);
    } catch (error) { onNotice(error.message); }
  }, [token, onNotice]);

  useEffect(() => {
    const timer = window.setTimeout(load, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function toggleRead(message) {
    try {
      await apiRequest(`/api/v1/admin/inbox/${message.id}`, {
        method: "PATCH",
        headers: adminHeaders(token, { "Content-Type": "application/json" }),
        body: JSON.stringify({ status: message.status === "unread" ? "read" : "unread" }),
      });
      await load();
    } catch (error) { onNotice(error.message); }
  }

  async function remove(message) {
    if (!window.confirm(`Delete the message from ${message.name}?`)) return;
    try {
      await apiRequest(`/api/v1/admin/inbox/${message.id}`, { method: "DELETE", headers: adminHeaders(token) });
      await load();
      onNotice("Message deleted.");
    } catch (error) { onNotice(error.message); }
  }

  return (
    <section className="admin-view">
      <div className="list-heading"><div><p>INBOX / {items.length.toString().padStart(2, "0")}</p><h1>Visitor messages.</h1></div></div>
      <div className="moderation-list">
        {items.length ? items.map((message) => (
          <article key={message.id}>
            <div className="comment-avatar">{message.name.slice(0, 2).toUpperCase()}</div>
            <div>
              <div className="moderation-head">
                <strong>{message.name}</strong>
                <span>{message.email}</span>
                <i className={message.status === "unread" ? "pending" : "approved"}>{message.status}</i>
              </div>
              <p>{message.message}</p>
              <small>{formatDate(message.created_at)}</small>
              <div className="moderation-actions">
                <button type="button" onClick={() => toggleRead(message)}>{message.status === "unread" ? "Mark read" : "Mark unread"}</button>
                <a href={`mailto:${message.email}`}>Reply by email</a>
                <button className="danger" type="button" onClick={() => remove(message)}>Delete</button>
              </div>
            </div>
          </article>
        )) : <div className="admin-empty">No messages yet.</div>}
      </div>
    </section>
  );
}
