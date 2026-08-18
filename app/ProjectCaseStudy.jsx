"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { fallbackPortfolio } from "./data";
import DiscussionSection from "./DiscussionSection";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "";

function Arrow({ diagonal = false }) {
  return <span aria-hidden="true">{diagonal ? "↗" : "→"}</span>;
}

function ProjectNav({ project }) {
  return (
    <header className="project-nav">
      <Link className="project-nav-brand" href="/">GW<span>.</span></Link>
      <div className="project-nav-center"><i /> Project file / {project.index}</div>
      <div className="project-nav-actions">
        <Link href="/#work">All work</Link>
        <Link className="project-nav-demo" href={`/projects/${project.slug}/demo`}>Open demo <Arrow diagonal /></Link>
      </div>
    </header>
  );
}

function DetailHeading({ number, kicker, title }) {
  return (
    <div className="detail-heading">
      <span>{number}</span>
      <div><p>{kicker}</p><h2>{title}</h2></div>
    </div>
  );
}

export default function ProjectCaseStudy({ slug }) {
  const [projects, setProjects] = useState(fallbackPortfolio.projects);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_BASE}/api/v1/portfolio`, { signal: controller.signal })
      .then((response) => response.ok ? response.json() : Promise.reject(new Error("Portfolio API unavailable")))
      .then((data) => setProjects(data.projects))
      .catch(() => {});
    return () => controller.abort();
  }, []);

  const project = projects.find((item) => item.slug === slug) || fallbackPortfolio.projects.find((item) => item.slug === slug);

  if (!project) {
    return <main className="project-missing"><p>Project not found.</p><Link href="/#work">Return to selected work</Link></main>;
  }

  const detail = project.detail;

  return (
    <main className={`case-study theme-${detail ? project.demo.type : "default"}`}>
      <ProjectNav project={project} />

      <section className="case-hero case-shell">
        <div className="case-hero-grid" aria-hidden="true" />
        <div className="case-breadcrumb"><span>{detail.overline}</span><i />Built end to end</div>
        <h1>{detail.headline}</h1>
        <p className="case-intro">{detail.intro}</p>
        <div className="case-hero-actions">
          <Link className="case-button case-button-primary" href={`/projects/${project.slug}/demo`}>Explore dashboard <Arrow diagonal /></Link>
          <a className="case-button" href="#architecture">How it works <Arrow /></a>
        </div>
        <div className="case-meta">
          <div><span>Role</span><strong>{detail.role}</strong></div>
          <div><span>Timeline</span><strong>{detail.timeline}</strong></div>
          <div><span>Status</span><strong><i /> {detail.status}</strong></div>
          <div><span>Stack</span><strong>{project.technologies.slice(0, 3).join(" · ")}</strong></div>
        </div>
      </section>

      <section className="case-metrics case-shell">
        {detail.metrics.map((metric) => (
          <article key={metric.label}>
            <strong>{metric.value}</strong><span>{metric.label}</span><p>{metric.note}</p>
          </article>
        ))}
      </section>

      <section className="case-narrative case-shell">
        <DetailHeading number="01" kicker="Context" title="The problem and the product response" />
        <div className="narrative-grid">
          <article><span>The problem</span><h3>{detail.problem.title}</h3><p>{detail.problem.body}</p></article>
          <article><span>The solution</span><h3>{detail.solution.title}</h3><p>{detail.solution.body}</p></article>
        </div>
      </section>

      <section id="architecture" className="architecture-section">
        <div className="case-shell">
          <DetailHeading number="02" kicker="System design" title="How the project works" />
          <div className="architecture-flow">
            {detail.architecture.map((item, index) => (
              <article key={item.step}>
                <div><span>{item.step}</span>{index < detail.architecture.length - 1 && <i>→</i>}</div>
                <h3>{item.title}</h3><p>{item.text}</p>
              </article>
            ))}
          </div>
          <div className="architecture-tech">
            <span>Technology path</span>
            <div>{project.technologies.map((technology) => <b key={technology}>{technology}</b>)}</div>
          </div>
        </div>
      </section>

      <section className="case-decisions case-shell">
        <DetailHeading number="03" kicker="Engineering judgement" title="Decisions that shaped the result" />
        <div className="decision-grid">
          {detail.decisions.map((decision, index) => (
            <article key={decision.title}><span>0{index + 1}</span><h3>{decision.title}</h3><p>{decision.text}</p></article>
          ))}
        </div>
      </section>

      <section className="evaluation-section">
        <div className="case-shell">
          <DetailHeading number="04" kicker="Evidence" title="Results without inflated claims" />
          <div className="evaluation-table" role="table" aria-label={`${project.title} evaluation results`}>
            <div className="evaluation-row evaluation-head" role="row"><span>Metric</span><span>Result</span><span>Baseline / reference</span><span>Interpretation</span></div>
            {detail.evaluation.map((row) => (
              <div className="evaluation-row" role="row" key={row.metric}><strong>{row.metric}</strong><b>{row.value}</b><span>{row.baseline}</span><p>{row.reading}</p></div>
            ))}
          </div>
        </div>
      </section>

      <section className="case-challenges case-shell">
        <DetailHeading number="05" kicker="Debugging" title="What went wrong—and what changed" />
        <div className="challenge-grid">
          {detail.challenges.map((challenge) => (
            <article key={challenge.title}><div className="challenge-signal"><i /><span>Issue found</span></div><h3>{challenge.title}</h3><p>{challenge.text}</p><div><span>Resolution</span><strong>{challenge.outcome}</strong></div></article>
          ))}
        </div>
      </section>

      <section className="case-data case-shell">
        <DetailHeading number="06" kicker="Inputs and boundaries" title="Data, limitations, and the next iteration" />
        <div className="case-data-grid">
          <div className="data-card"><h3>Data profile</h3>{detail.data.map((item) => <div key={item.label}><span>{item.label}</span><strong>{item.value}</strong></div>)}</div>
          <div className="list-card"><h3>Known limitations</h3><ul>{detail.limitations.map((item) => <li key={item}>{item}</li>)}</ul></div>
          <div className="list-card next-card"><h3>Next steps</h3><ol>{detail.next_steps.map((item) => <li key={item}>{item}</li>)}</ol></div>
        </div>
      </section>

      <section className="case-cta case-shell">
        <div>
          <p>See the system in context</p>
          <h2>Open the interactive<br />{project.title} dashboard.</h2>
          <p>{detail.disclaimer}</p>
        </div>
        <Link href={`/projects/${project.slug}/demo`}><span>Launch demo</span><Arrow diagonal /></Link>
      </section>

      <DiscussionSection
        apiBasePath={`/api/v1/projects/${encodeURIComponent(project.slug)}`}
        heading="Discuss this project."
        subtext="Ask a question about the approach, point out an edge case, or share how you'd have built it."
      />

      <footer className="case-footer case-shell"><Link href="/">GW.</Link><p>{project.title} · Project case study</p><Link href="/#work">Next project →</Link></footer>
    </main>
  );
}
