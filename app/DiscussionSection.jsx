"use client";

// Shared comment/reply/like thread, used by both BlogPost.jsx (blog posts)
// and ProjectCaseStudy.jsx (projects). apiBasePath is the resource root --
// `${apiBasePath}/comments` is used for both listing and posting, matching
// the backend's /api/v1/blog/posts/{slug} and /api/v1/projects/{slug}
// comment endpoints. Liking a comment is resource-agnostic (keyed only by
// comment id) so it always hits the same backend route.

import { useEffect, useState } from "react";
import { apiRequest, getVisitorId } from "./apiClient";

function formatDate(value) {
  return new Intl.DateTimeFormat(undefined, { day: "numeric", month: "long", year: "numeric" }).format(new Date(value));
}

function Comment({ comment, canInteract, onReply, onLike }) {
  return (
    <article className="comment-item">
      <div className="comment-avatar">{comment.name.slice(0, 2).toUpperCase()}</div>
      <div className="comment-main">
        <div className="comment-head"><strong>{comment.name}</strong><span>{formatDate(comment.created_at)}</span></div>
        <p>{comment.body}</p>
        <div className="comment-actions">
          <button type="button" onClick={() => onLike(comment)} className={comment.liked ? "liked" : ""}>♥ {comment.like_count || 0}</button>
          <button type="button" onClick={() => onReply(comment)} disabled={!canInteract}>Reply</button>
        </div>
        {comment.replies?.length > 0 && (
          <div className="comment-replies">
            {comment.replies.map((reply) => <Comment key={reply.id} comment={reply} canInteract={canInteract} onReply={onReply} onLike={onLike} />)}
          </div>
        )}
      </div>
    </article>
  );
}

export default function DiscussionSection({
  apiBasePath,
  initialComments = [],
  initiallyConnected = false,
  heading = "Continue the conversation.",
  subtext = "Share a question, a counterpoint, or something you learned while building a similar system.",
}) {
  const [comments, setComments] = useState(initialComments);
  const [connected, setConnected] = useState(initiallyConnected);
  const [replyTo, setReplyTo] = useState(null);
  const [form, setForm] = useState({ name: "", email: "", body: "", website: "" });
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    apiRequest(`${apiBasePath}/comments`, { signal: controller.signal })
      .then((data) => { setComments(data.items || []); setConnected(true); })
      .catch(() => {});
    return () => controller.abort();
  }, [apiBasePath]);

  async function likeComment(comment) {
    if (!connected) return;
    try {
      const data = await apiRequest(`/api/v1/blog/comments/${comment.id}/like`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ visitor_id: getVisitorId() }),
      });
      const patch = (items) => items.map((item) => (item.id === comment.id ? { ...item, liked: data.liked, like_count: data.like_count } : { ...item, replies: patch(item.replies || []) }));
      setComments(patch);
    } catch (error) { setNotice(error.message); }
  }

  async function submitComment(event) {
    event.preventDefault();
    if (!connected) { setNotice("Connect the local or Railway API to publish comments."); return; }
    try {
      const data = await apiRequest(`${apiBasePath}/comments`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...form, parent_id: replyTo?.id || null }),
      });
      setComments(data.items || comments);
      setForm({ name: "", email: "", body: "", website: "" });
      setReplyTo(null);
      setNotice("Comment published.");
    } catch (error) { setNotice(error.message); }
  }

  return (
    <section id="discussion" className="discussion-section">
      <div className="discussion-heading"><div><p>DISCUSSION / {comments.length.toString().padStart(2, "0")}</p><h2>{heading}</h2></div><p>{subtext}</p></div>
      {!connected && <p className="discussion-offline">You are viewing preview content. Comments and persistent likes activate when the FastAPI backend is connected.</p>}
      <form className="comment-form" onSubmit={submitComment}>
        {replyTo && <div className="replying-to">Replying to <strong>{replyTo.name}</strong><button type="button" onClick={() => setReplyTo(null)}>Cancel</button></div>}
        <div>
          <label>Name<input required maxLength={120} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
          <label>Email <span>not published</span><input required type="email" maxLength={200} value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
        </div>
        <label className="comment-honeypot" aria-hidden="true">Website<input tabIndex="-1" autoComplete="off" value={form.website} onChange={(event) => setForm({ ...form, website: event.target.value })} /></label>
        <label>Comment<textarea required minLength={2} maxLength={3000} rows="5" value={form.body} onChange={(event) => setForm({ ...form, body: event.target.value })} /></label>
        <button type="submit">Post comment <span>→</span></button>
        {notice && <p role="status">{notice}</p>}
      </form>
      <div className="comment-list">
        {comments.length ? comments.map((comment) => <Comment key={comment.id} comment={comment} canInteract={connected} onReply={setReplyTo} onLike={likeComment} />) : <div className="no-comments"><span>◌</span><p>No comments yet. Start the conversation.</p></div>}
      </div>
    </section>
  );
}
