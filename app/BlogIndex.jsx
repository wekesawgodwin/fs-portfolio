"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { apiRequest, assetUrl } from "./apiClient";
import { fallbackPosts } from "./blogData";

function formatDate(value) {
  return new Intl.DateTimeFormat(undefined, { day: "2-digit", month: "short", year: "numeric" }).format(new Date(value));
}

function BlogBrand() {
  return <Link className="blog-brand" href="/"><span>GW.</span><small>Field Notes</small></Link>;
}

function PostCard({ post, featured = false }) {
  return (
    <article className={`blog-card ${featured ? "blog-card-featured" : ""}`}>
      <Link className="blog-card-visual" href={`/blog/${post.slug}`} aria-label={`Read ${post.title}`}>
        {post.featured_image ? <img src={assetUrl(post.featured_image)} alt="" /> : <div className="blog-card-signal"><i /><i /><i /><span>{String(post.id).slice(-2).padStart(2, "0")}</span></div>}
      </Link>
      <div className="blog-card-copy">
        <div className="blog-card-meta"><span>{formatDate(post.published_at || post.updated_at)}</span><span>{post.reading_minutes || 1} min read</span></div>
        <div className="blog-tags">{(post.tags || []).map((tag) => <span key={tag}>{tag}</span>)}</div>
        <h2><Link href={`/blog/${post.slug}`}>{post.title}</Link></h2>
        <p>{post.excerpt}</p>
        <div className="blog-card-footer"><Link href={`/blog/${post.slug}`}>Read article <span>→</span></Link><div><span>♥ {post.like_count || 0}</span><span>◌ {post.comment_count || 0}</span></div></div>
      </div>
    </article>
  );
}

export default function BlogIndex() {
  const [posts, setPosts] = useState(fallbackPosts);
  const [query, setQuery] = useState("");
  const [activeTag, setActiveTag] = useState("All");
  const [source, setSource] = useState("preview");

  useEffect(() => {
    const controller = new AbortController();
    apiRequest("/api/v1/blog/posts?limit=50", { signal: controller.signal })
      .then((data) => { setPosts(data.items || []); setSource("database"); })
      .catch(() => {});
    return () => controller.abort();
  }, []);

  const tags = useMemo(() => ["All", ...new Set(posts.flatMap((post) => post.tags || []))], [posts]);
  const filtered = useMemo(() => posts.filter((post) => {
    const matchesTag = activeTag === "All" || post.tags?.includes(activeTag);
    const haystack = `${post.title} ${post.excerpt} ${(post.tags || []).join(" ")}`.toLowerCase();
    return matchesTag && haystack.includes(query.toLowerCase());
  }), [activeTag, posts, query]);

  return (
    <main className="blog-shell">
      <header className="blog-nav"><BlogBrand /><nav><Link href="/">Portfolio</Link><Link className="active" href="/blog">Writing</Link><Link href="/#contact">Contact</Link></nav><Link className="blog-nav-cta" href="/admin/login">Admin</Link></header>
      <section className="blog-hero">
        <div><p className="blog-kicker"><span /> NOTES ON BUILDING INTELLIGENT SYSTEMS</p><h1>Ideas from the space between <em>models</em> and <em>products.</em></h1><p>Practical essays on machine learning engineering, reliable software, honest evaluation, and the decisions behind the work.</p></div>
        <div className="blog-orbit" aria-hidden="true"><i /><i /><i /><span>WRITE<br />TEST<br />SHIP</span></div>
      </section>
      <section className="blog-controls" aria-label="Filter articles"><div className="blog-search"><span>⌕</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search field notes" aria-label="Search field notes" /></div><div className="blog-filter">{tags.map((tag) => <button key={tag} type="button" onClick={() => setActiveTag(tag)} className={activeTag === tag ? "active" : ""}>{tag}</button>)}</div></section>
      {source === "preview" && <p className="blog-preview-note">Showing the built-in editorial preview. Connect the FastAPI service to publish and manage live posts.</p>}
      <section className="blog-list" aria-live="polite">
        {filtered.length ? filtered.map((post, index) => <PostCard key={post.slug} post={post} featured={index === 0} />) : <div className="blog-empty"><span>00</span><h2>No notes match that search.</h2><button type="button" onClick={() => { setQuery(""); setActiveTag("All"); }}>Clear filters</button></div>}
      </section>
      <footer className="blog-footer"><BlogBrand /><p>Thoughtful experiments. Honest results. Useful systems.</p><div><Link href="/">Portfolio</Link><Link href="/#work">Projects</Link><Link href="/#contact">Contact</Link></div></footer>
    </main>
  );
}
