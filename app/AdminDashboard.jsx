"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import RichTextEditor from "./RichTextEditor";
import AdminProfileEditor from "./AdminProfileEditor";
import AdminExperienceEditor from "./AdminExperienceEditor";
import AdminProjectsEditor from "./AdminProjectsEditor";
import AdminSkillsEducationEditor from "./AdminSkillsEducationEditor";
import AdminInboxPanel from "./AdminInboxPanel";
import { adminHeaders, apiRequest } from "./apiClient";

const emptyPost = { id: null, title: "", slug: "", excerpt: "", content_html: "<p></p>", featured_image: "", tags: [], status: "draft" };

function formatDate(value) {
  return value ? new Intl.DateTimeFormat(undefined, { day: "2-digit", month: "short", year: "numeric" }).format(new Date(value)) : "Not published";
}

export default function AdminDashboard() {
  const [token] = useState(() => typeof window === "undefined" ? "" : window.localStorage.getItem("portfolio_admin_token") || "");
  const [tab, setTab] = useState("overview");
  const [stats, setStats] = useState({ posts: 0, published: 0, comments: 0, likes: 0, views: 0, pending_comments: 0 });
  const [posts, setPosts] = useState([]);
  const [comments, setComments] = useState([]);
  const [unreadMessages, setUnreadMessages] = useState(0);
  const [editing, setEditing] = useState(null);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (credential) => {
    try {
      const headers = adminHeaders(credential);
      const [statsData, postData, commentData, inboxData] = await Promise.all([
        apiRequest("/api/v1/admin/stats", { headers }),
        apiRequest("/api/v1/admin/posts", { headers }),
        apiRequest("/api/v1/admin/comments", { headers }),
        apiRequest("/api/v1/admin/inbox", { headers }),
      ]);
      setStats(statsData); setPosts(postData.items || []); setComments(commentData.items || []); setUnreadMessages(inboxData.unread || 0);
    } catch (error) {
      if (error.status === 401 || error.status === 403) { window.localStorage.removeItem("portfolio_admin_token"); window.location.replace("/admin/login"); return; }
      setNotice(error.message);
    }
  }, []);

  useEffect(() => {
    if (!token) { window.location.replace("/admin/login"); return; }
    const timer = window.setTimeout(() => load(token), 0);
    return () => window.clearTimeout(timer);
  }, [load, token]);

  const recentPosts = useMemo(() => posts.slice(0, 5), [posts]);

  function logout() {
    window.localStorage.removeItem("portfolio_admin_token");
    window.location.assign("/admin/login");
  }

  function openEditor(post = emptyPost) {
    setEditing({ ...emptyPost, ...post, tags: [...(post.tags || [])] });
    setTab("editor");
    setNotice("");
  }

  async function savePost(event) {
    event.preventDefault();
    setBusy(true); setNotice("");
    try {
      const path = editing.id ? `/api/v1/admin/posts/${editing.id}` : "/api/v1/admin/posts";
      const method = editing.id ? "PUT" : "POST";
      const saved = await apiRequest(path, { method, headers: adminHeaders(token, { "Content-Type": "application/json" }), body: JSON.stringify(editing) });
      await load(token); setEditing(saved); setNotice(`“${saved.title}” saved as ${saved.status}.`);
    } catch (error) { setNotice(error.message); }
    finally { setBusy(false); }
  }

  async function removePost(post) {
    if (!window.confirm(`Delete “${post.title}” and all of its comments?`)) return;
    try {
      await apiRequest(`/api/v1/admin/posts/${post.id}`, { method: "DELETE", headers: adminHeaders(token) });
      await load(token); if (editing?.id === post.id) setEditing(null); setNotice("Post deleted.");
    } catch (error) { setNotice(error.message); }
  }

  async function moderate(comment, status) {
    try {
      await apiRequest(`/api/v1/admin/comments/${comment.id}`, { method: "PATCH", headers: adminHeaders(token, { "Content-Type": "application/json" }), body: JSON.stringify({ status }) });
      await load(token); setNotice(`Comment marked ${status}.`);
    } catch (error) { setNotice(error.message); }
  }

  async function removeComment(comment) {
    if (!window.confirm("Permanently delete this comment and its replies?")) return;
    try { await apiRequest(`/api/v1/admin/comments/${comment.id}`, { method: "DELETE", headers: adminHeaders(token) }); await load(token); setNotice("Comment deleted."); }
    catch (error) { setNotice(error.message); }
  }

  const notify = (message) => setNotice(message);

  return <main className="admin-shell"><aside className="admin-sidebar"><Link className="admin-brand" href="/"><span>GW.</span><small>CONTROL ROOM</small></Link><nav>{[["overview", "◫", "Overview"], ["posts", "⌁", "Posts"], ["editor", "+", editing?.id ? "Edit post" : "New post"], ["comments", "◌", "Comments"], ["profile", "☺", "Profile & about"], ["experience", "▤", "Experience"], ["projects", "▦", "Projects"], ["skills", "◆", "Skills & education"], ["inbox", "✉", "Inbox"]].map(([key, icon, label]) => <button key={key} type="button" className={tab === key ? "active" : ""} onClick={() => { if (key === "editor" && !editing) openEditor(); else setTab(key); }}><span>{icon}</span>{label}{key === "comments" && stats.pending_comments > 0 && <i>{stats.pending_comments}</i>}{key === "inbox" && unreadMessages > 0 && <i>{unreadMessages}</i>}</button>)}</nav><div className="sidebar-foot"><Link href="/blog" target="_blank">View public blog ↗</Link><button type="button" onClick={logout}>Sign out</button></div></aside><section className="admin-workspace"><header className="admin-topbar"><div><p>EDITORIAL SYSTEM / ONLINE</p><span>Portfolio CMS</span></div><div><button type="button" onClick={() => openEditor()}>New article <span>＋</span></button><span className="admin-avatar">GW</span></div></header>{notice && <div className="admin-notice" role="status">{notice}<button type="button" onClick={() => setNotice("")}>×</button></div>}
    {tab === "overview" && <section className="admin-view"><div className="admin-view-heading"><div><p>OVERVIEW / TODAY</p><h1>Good ideas deserve<br /><em>a clear signal.</em></h1></div><button type="button" onClick={() => openEditor()}>Write a new article <span>→</span></button></div><div className="admin-metrics">{[["Published", stats.published, "Live field notes"], ["Readers", stats.views, "Total article views"], ["Appreciation", stats.likes, "Post likes"], ["Conversation", stats.comments, "Reader comments"]].map(([label, value, caption], index) => <article key={label}><span>0{index + 1} / {label}</span><strong>{Number(value).toLocaleString()}</strong><p>{caption}</p><i /></article>)}</div><div className="overview-grid"><section className="recent-table"><div className="panel-heading"><div><p>RECENT CONTENT</p><h2>Latest field notes</h2></div><button type="button" onClick={() => setTab("posts")}>View all</button></div>{recentPosts.map((post) => <article key={post.id}><div><span className={`status-dot ${post.status}`} /> <strong>{post.title}</strong><small>{formatDate(post.updated_at)}</small></div><div><span>{post.views || 0} views</span><button type="button" onClick={() => openEditor(post)}>Edit →</button></div></article>)}</section><aside className="editorial-pulse"><p>EDITORIAL PULSE</p><div className="pulse-orbit"><i /><i /><span>{stats.posts}<small>NOTES</small></span></div><blockquote>“Write what you wish you had found when the problem was still unfamiliar.”</blockquote></aside></div></section>}
    {tab === "posts" && <section className="admin-view"><div className="list-heading"><div><p>CONTENT LIBRARY / {posts.length.toString().padStart(2, "0")}</p><h1>All field notes.</h1></div><button type="button" onClick={() => openEditor()}>New article ＋</button></div><div className="admin-list">{posts.map((post) => <article key={post.id}><div className="post-list-index">{String(post.id).padStart(2, "0")}</div><div className="post-list-main"><div className="blog-tags">{(post.tags || []).slice(0, 3).map((tag) => <span key={tag}>{tag}</span>)}</div><h2>{post.title}</h2><p>{post.excerpt}</p><small>Updated {formatDate(post.updated_at)} · {post.reading_minutes} min read</small></div><div className="post-list-stats"><span>{post.views || 0}<small>views</small></span><span>{post.like_count || 0}<small>likes</small></span><span>{post.comment_count || 0}<small>comments</small></span></div><div className="post-list-actions"><span className={`post-status ${post.status}`}>{post.status}</span><button type="button" onClick={() => openEditor(post)}>Edit</button><button className="danger" type="button" onClick={() => removePost(post)}>Delete</button></div></article>)}</div></section>}
    {tab === "comments" && <section className="admin-view"><div className="list-heading"><div><p>COMMUNITY / {comments.length.toString().padStart(2, "0")}</p><h1>Reader conversation.</h1></div></div><div className="moderation-list">{comments.length ? comments.map((comment) => <article key={comment.id}><div className="comment-avatar">{comment.name.slice(0, 2).toUpperCase()}</div><div><div className="moderation-head"><strong>{comment.name}</strong><span>{comment.email}</span><i className={comment.status}>{comment.status}</i></div><p>{comment.body}</p><small>On {comment.target_type === "project" ? "project" : "post"} “{comment.target}” · {formatDate(comment.created_at)} · ♥ {comment.like_count}</small><div className="moderation-actions">{comment.status !== "approved" && <button type="button" onClick={() => moderate(comment, "approved")}>Approve</button>}{comment.status !== "hidden" && <button type="button" onClick={() => moderate(comment, "hidden")}>Hide</button>}<button className="danger" type="button" onClick={() => removeComment(comment)}>Delete</button></div></div></article>) : <div className="admin-empty">No comments yet.</div>}</div></section>}
    {tab === "editor" && editing && <section className="admin-view editor-view"><form onSubmit={savePost}><div className="editor-heading"><div><p>{editing.id ? `EDIT ARTICLE / ${String(editing.id).padStart(3, "0")}` : "NEW ARTICLE / DRAFT"}</p><input className="title-input" required value={editing.title} onChange={(event) => setEditing({ ...editing, title: event.target.value })} placeholder="Give the idea a clear title" /></div><div><select value={editing.status} onChange={(event) => setEditing({ ...editing, status: event.target.value })}><option value="draft">Save as draft</option><option value="published">Publish now</option></select><button disabled={busy} type="submit">{busy ? "Saving…" : editing.status === "published" ? "Publish" : "Save draft"}<span>→</span></button></div></div><div className="editor-meta-grid"><label>URL slug<input value={editing.slug} onChange={(event) => setEditing({ ...editing, slug: event.target.value })} placeholder="generated-from-the-title" /></label><label>Tags<input value={(editing.tags || []).join(", ")} onChange={(event) => setEditing({ ...editing, tags: event.target.value.split(",").map((item) => item.trim()).filter(Boolean) })} placeholder="ML Engineering, Evaluation" /></label><label>Featured image URL<input value={editing.featured_image || ""} onChange={(event) => setEditing({ ...editing, featured_image: event.target.value })} placeholder="Upload within the editor or paste a URL" /></label></div><label className="excerpt-label">Short excerpt<textarea required minLength="10" maxLength="500" rows="3" value={editing.excerpt} onChange={(event) => setEditing({ ...editing, excerpt: event.target.value })} placeholder="A crisp promise of what the reader will learn." /><span>{editing.excerpt.length}/500</span></label><RichTextEditor value={editing.content_html} onChange={(content_html) => setEditing((current) => ({ ...current, content_html }))} token={token} /></form></section>}
    {tab === "profile" && <AdminProfileEditor token={token} onNotice={notify} />}
    {tab === "experience" && <AdminExperienceEditor token={token} onNotice={notify} />}
    {tab === "projects" && <AdminProjectsEditor token={token} onNotice={notify} />}
    {tab === "skills" && <AdminSkillsEducationEditor token={token} onNotice={notify} />}
    {tab === "inbox" && <AdminInboxPanel token={token} onNotice={notify} />}
  </section></main>;
}
