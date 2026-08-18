"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { fallbackPortfolio } from "./data";
import { apiRequest } from "./apiClient";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "";

function Arrow({ diagonal = false }) {
  return <span aria-hidden="true">{diagonal ? "↗" : "→"}</span>;
}

function Brand({ initials = "GW" }) {
  return (
    <a className="brand" href="#top" aria-label="Back to the top">
      <span className="brand-mark" aria-hidden="true"><i /><i /><i /></span>
      <span>{initials}<span className="brand-dot">.</span></span>
    </a>
  );
}

function SectionHeading({ kicker, title, aside }) {
  return (
    <div className="section-heading reveal">
      <div>
        <p className="eyebrow"><span>{kicker}</span></p>
        <h2>{title}</h2>
      </div>
      {aside && <p className="section-aside">{aside}</p>}
    </div>
  );
}

function Metric({ value, label }) {
  return <div className="metric"><strong>{value}</strong><span>{label}</span></div>;
}

function ProjectCard({ project, large }) {
  return (
    <article className={`project-card reveal ${large ? "project-large" : ""}`}>
      <div className="project-top">
        <span className="project-index">{project.index}</span>
        <span className="project-category">{project.category}</span>
      </div>
      <div className="project-visual" aria-hidden="true">
        <div className="scan-line" />
        <div className="visual-grid" />
        <div className="visual-core"><span>{project.index}</span></div>
        <div className="visual-orbit orbit-a" />
        <div className="visual-orbit orbit-b" />
      </div>
      <div className="project-copy">
        <h3>{project.title}</h3>
        <p>{project.description}</p>
        <div className="project-outcome"><span>Measured outcome</span><strong>{project.outcome}</strong></div>
        <div className="project-footer">
          <div className="tag-list">{project.technologies.map((tech) => <span key={tech}>{tech}</span>)}</div>
          <div className="project-actions">
            <a href={`/projects/${project.slug}`}>Case study <Arrow /></a>
            <a href={`/projects/${project.slug}/demo`} aria-label={`Open ${project.title} dashboard demo`}>Demo <Arrow diagonal /></a>
          </div>
        </div>
      </div>
    </article>
  );
}

export default function Portfolio() {
  const [data, setData] = useState(fallbackPortfolio);
  const [menuOpen, setMenuOpen] = useState(false);
  const [activeProject, setActiveProject] = useState("all");
  const [contactForm, setContactForm] = useState({ name: "", email: "", message: "", website: "" });
  const [contactStatus, setContactStatus] = useState("idle");
  const [contactNotice, setContactNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_BASE}/api/v1/portfolio`, { signal: controller.signal })
      .then((response) => response.ok ? response.json() : Promise.reject(new Error("Portfolio API unavailable")))
      .then(setData)
      .catch(() => {});
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => entry.isIntersecting && entry.target.classList.add("is-visible"));
    }, { threshold: 0.12 });
    document.querySelectorAll(".reveal").forEach((element) => observer.observe(element));
    return () => observer.disconnect();
  }, [data]);

  const projects = useMemo(() => activeProject === "featured" ? data.projects.filter((project) => project.featured) : data.projects, [activeProject, data.projects]);
  const initials = data.profile.name === "Your Name" ? "GW" : data.profile.name.split(" ").map((part) => part[0]).slice(0, 2).join("");

  async function submitContact(event) {
    event.preventDefault();
    setContactStatus("sending");
    setContactNotice("");
    try {
      await apiRequest("/api/v1/contact", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(contactForm),
      });
      setContactForm({ name: "", email: "", message: "", website: "" });
      setContactStatus("sent");
      setContactNotice("Message sent — thank you, I'll get back to you soon.");
    } catch (error) {
      setContactStatus("idle");
      setContactNotice(error.message || "Could not send your message. Try email instead.");
    }
  }

  return (
    <main id="top">
      <header className="site-header">
        <div className="nav-shell">
          <Brand initials={initials} />
          <nav className={menuOpen ? "nav-links nav-open" : "nav-links"} aria-label="Primary navigation">
            {["About", "Experience", "Work", "Skills"].map((item) => <a key={item} href={`#${item.toLowerCase()}`} onClick={() => setMenuOpen(false)}>{item}</a>)}
            <Link href="/blog" onClick={() => setMenuOpen(false)}>Writing</Link>
          </nav>
          <a className="nav-cta" href={`mailto:${data.profile.email}`}>Let&apos;s talk <Arrow diagonal /></a>
          <button className="menu-button" type="button" onClick={() => setMenuOpen(!menuOpen)} aria-expanded={menuOpen} aria-label="Toggle navigation"><span /><span /></button>
        </div>
      </header>

      <section className="hero section-shell">
        <div className="hero-ambient" aria-hidden="true"><i /><i /><i /></div>
        <div className="hero-copy reveal is-visible">
          <div className="availability"><span className="pulse" />{data.profile.availability}</div>
          <p className="hero-role">{data.profile.role}</p>
          <h1>{data.profile.headline}</h1>
          <p className="hero-summary">{data.profile.summary}</p>
          <div className="hero-actions">
            <a className="button button-primary" href="#work">Explore my work <Arrow /></a>
            <a className="text-link" href={`${API_BASE}/api/v1/resume.pdf`} download>Download résumé <Arrow diagonal /></a>
          </div>
          <div className="hero-meta">
            <span>{data.profile.location}</span>
            <div>{data.socials.map((social) => <a key={social.label} href={social.url} target="_blank" rel="noreferrer">{social.label} <Arrow diagonal /></a>)}</div>
          </div>
        </div>

        <div className="system-card reveal is-visible">
          <div className="system-card-head"><span>PROFILE / 001</span><span className="live-label"><i /> LIVE</span></div>
          <div className="portrait-system">
            <div className="portrait-rings"><i /><i /><i /></div>
            <div className="portrait-core"><span>{initials}</span><small>ML × SWE</small></div>
            <span className="node node-a">DATA</span><span className="node node-b">MODEL</span><span className="node node-c">SHIP</span>
          </div>
          <div className="system-status">
            <div><span>Current focus</span><strong>Production ML systems</strong></div>
            <div><span>Approach</span><strong>Reliable · measurable · human</strong></div>
          </div>
          <div className="system-log"><span>&gt; portfolio.load()</span><span className="typing">ready_</span></div>
        </div>

        <div className="hero-metrics reveal is-visible">
          <Metric value={data.profile.years_engineering} label="Years engineering" />
          <Metric value={data.profile.projects_shipped} label="Projects shipped" />
          <Metric value={data.profile.technologies} label="Technologies used" />
          <p>Software engineering discipline.<br />Machine learning curiosity.</p>
        </div>
      </section>

      <section id="about" className="about-section section-shell">
        <SectionHeading kicker="01 / About" title="Building intelligence on a solid engineering foundation." aside="I’m early in my industrial ML journey, but not new to turning complex requirements into dependable software." />
        <div className="about-grid">
          <div className="about-statement reveal"><span className="quote-mark">“</span><p>{data.profile.short_bio}</p></div>
          <div className="principles">
            {data.principles.map((principle) => <article className="principle reveal" key={principle.number}><span>{principle.number}</span><div><h3>{principle.title}</h3><p>{principle.text}</p></div></article>)}
          </div>
        </div>
      </section>

      <section id="experience" className="experience-section section-shell">
        <SectionHeading kicker="02 / Experience" title="A software engineer’s path into machine learning." aside="Transferable experience, stated honestly: strong engineering fundamentals paired with hands-on ML project work." />
        <div className="timeline">
          {data.experiences.map((experience, index) => (
            <article className="timeline-row reveal" key={`${experience.role}-${experience.period}`}>
              <div className="timeline-period"><span>{String(index + 1).padStart(2, "0")}</span><p>{experience.period}</p></div>
              <div className="timeline-main"><p className="timeline-company">{experience.company} · {experience.location}</p><h3>{experience.role}</h3><p>{experience.summary}</p><ul>{experience.achievements.map((item) => <li key={item}>{item}</li>)}</ul></div>
              <div className="timeline-tech">{experience.technologies.map((tech) => <span key={tech}>{tech}</span>)}</div>
            </article>
          ))}
        </div>
      </section>

      <section id="work" className="work-section section-shell">
        <SectionHeading kicker="03 / Selected work" title="Projects that turn models into products." aside="Each project is framed around a real decision, a reproducible approach, and a result that can be measured." />
        <div className="project-filter reveal" role="group" aria-label="Filter projects">
          <button className={activeProject === "all" ? "active" : ""} onClick={() => setActiveProject("all")} type="button">All projects <span>{data.projects.length}</span></button>
          <button className={activeProject === "featured" ? "active" : ""} onClick={() => setActiveProject("featured")} type="button">Featured <span>{data.projects.filter((project) => project.featured).length}</span></button>
        </div>
        <div className="project-grid">{projects.map((project, index) => <ProjectCard key={project.slug} project={project} large={index === 0} />)}</div>
      </section>

      <section id="skills" className="skills-section section-shell">
        <SectionHeading kicker="04 / Capabilities" title="From notebook to production." aside="A practical toolkit for designing, building, deploying, and improving intelligent systems." />
        <div className="skills-grid">
          {data.skill_groups.map((group, index) => <article className="skill-card reveal" key={group.title}><div className="skill-card-head"><span>0{index + 1}</span><i /></div><h3>{group.title}</h3><p>{group.caption}</p><div className="skill-cloud">{group.skills.map((skill) => <span key={skill}>{skill}</span>)}</div></article>)}
        </div>
      </section>

      <section className="education-section section-shell">
        <SectionHeading kicker="05 / Education" title="A habit of continuous learning." />
        <div className="education-list">
          {data.education.map((item) => <article className="education-row reveal" key={item.qualification}><span>{item.period}</span><div><h3>{item.qualification}</h3><p>{item.institution}</p></div><p>{item.detail}</p></article>)}
        </div>
      </section>

      <section id="contact" className="contact-section section-shell">
        <div className="contact-panel reveal">
          <div className="contact-orbit" aria-hidden="true"><i /><i /><span /></div>
          <p className="eyebrow"><span>06 / Connect</span></p>
          <h2>Have a meaningful problem?<br /><em>Let’s build the intelligent part.</em></h2>
          <p>I’m looking for ML engineering opportunities where robust software, thoughtful experimentation, and useful products meet.</p>
          <a className="button button-light" href={`mailto:${data.profile.email}`}>{data.profile.email} <Arrow diagonal /></a>
        </div>
        <form className="contact-form" onSubmit={submitContact}>
          <label className="comment-honeypot" aria-hidden="true">Website<input tabIndex="-1" autoComplete="off" value={contactForm.website} onChange={(event) => setContactForm({ ...contactForm, website: event.target.value })} /></label>
          <div>
            <label>Name<input required maxLength={120} value={contactForm.name} onChange={(event) => setContactForm({ ...contactForm, name: event.target.value })} /></label>
            <label>Email<input required type="email" maxLength={200} value={contactForm.email} onChange={(event) => setContactForm({ ...contactForm, email: event.target.value })} /></label>
          </div>
          <label>Message<textarea required minLength={2} maxLength={3000} rows="4" value={contactForm.message} onChange={(event) => setContactForm({ ...contactForm, message: event.target.value })} /></label>
          <button type="submit" disabled={contactStatus === "sending"}>{contactStatus === "sending" ? "Sending…" : "Send message"} <Arrow diagonal /></button>
          {contactNotice && <p className="contact-notice" role="status">{contactNotice}</p>}
        </form>
      </section>

      <footer className="site-footer section-shell">
        <Brand initials={initials} />
        <p>Wekesa Godwin © 2026</p>
        <div><Link href="/blog">Writing</Link>{data.socials.map((social) => <a key={social.label} href={social.url} target="_blank" rel="noreferrer">{social.label}</a>)}<a href="#top">Back to top ↑</a></div>
      </footer>
    </main>
  );
}
