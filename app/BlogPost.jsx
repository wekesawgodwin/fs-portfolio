"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { apiRequest, assetUrl, getVisitorId } from "./apiClient";
import { fallbackComments, fallbackPosts } from "./blogData";
import DiscussionSection from "./DiscussionSection";

function formatDate(value) {
  return new Intl.DateTimeFormat(undefined, { day: "numeric", month: "long", year: "numeric" }).format(new Date(value));
}

export default function BlogPost({ slug }) {
  const fallback = fallbackPosts.find((item) => item.slug === slug) || fallbackPosts[0];
  const [post, setPost] = useState(fallback);
  const initialComments = slug === fallbackPosts[0].slug ? fallbackComments : [];
  const [connected, setConnected] = useState(false);
  const [liked, setLiked] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    apiRequest(`/api/v1/blog/posts/${encodeURIComponent(slug)}`, { signal: controller.signal })
      .then((postData) => { setPost(postData); setConnected(true); })
      .catch(() => {});
    return () => controller.abort();
  }, [slug]);

  const articleId = useMemo(() => `article-${post.id}`, [post.id]);

  async function likePost() {
    if (!connected) { setLiked((value) => !value); setPost((current) => ({ ...current, like_count: Math.max(0, (current.like_count || 0) + (liked ? -1 : 1)) })); return; }
    try {
      const data = await apiRequest(`/api/v1/blog/posts/${encodeURIComponent(slug)}/like`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ visitor_id: getVisitorId() }) });
      setLiked(data.liked); setPost((current) => ({ ...current, like_count: data.like_count }));
    } catch (error) { setNotice(error.message); }
  }

  return (
    <main className="article-shell">
      <header className="article-nav"><Link className="blog-brand" href="/"><span>GW.</span><small>Field Notes</small></Link><Link href="/blog">← All writing</Link></header>
      <article id={articleId}>
        <header className="article-header"><div className="blog-tags">{(post.tags || []).map((tag) => <span key={tag}>{tag}</span>)}</div><h1>{post.title}</h1><p>{post.excerpt}</p><div className="article-byline"><div className="author-mark">GW</div><div><strong>Portfolio author</strong><span>{formatDate(post.published_at || post.updated_at)} · {post.reading_minutes || 1} min read</span></div><button type="button" onClick={likePost} className={liked ? "liked" : ""}>♥ {post.like_count || 0}</button></div></header>
        {post.featured_image && <figure className="article-cover"><img src={assetUrl(post.featured_image)} alt={post.title} /></figure>}
        <div className="article-layout"><aside><span>IN THIS NOTE</span><a href="#article-body">Article</a><a href="#discussion">Discussion</a><button type="button" onClick={likePost}>{liked ? "Liked" : "Like this note"} · {post.like_count || 0}</button></aside><div id="article-body" className="article-content" dangerouslySetInnerHTML={{ __html: post.content_html }} /></div>
      </article>
      {notice && <p role="status">{notice}</p>}
      <DiscussionSection apiBasePath={`/api/v1/blog/posts/${encodeURIComponent(slug)}`} initialComments={initialComments} initiallyConnected={false} />
      <footer className="article-footer"><Link href="/blog">Read more field notes <span>→</span></Link><Link href="/">Return to portfolio</Link></footer>
    </main>
  );
}
