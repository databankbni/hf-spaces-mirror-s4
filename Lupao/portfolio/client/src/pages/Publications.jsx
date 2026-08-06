import React from "react";
import { Helmet } from "react-helmet-async";

const publications = [
  {
    title: "Scalable Microservices Architecture in Modern Web Applications",
    journal: "Journal of Software Engineering",
    year: "2023",
    link: "#",
    abstract: "An in-depth analysis of migrating monolithic structures into microservices to improve deployment speeds and reliability."
  },
  {
    title: "AI-Driven Automation for Deployment Pipelines",
    journal: "Tech Innovators Conference",
    year: "2022",
    link: "#",
    abstract: "Evaluating the impact of Large Language Models on CI/CD pipeline automation and script generation."
  }
];

export default function Publications() {
  return (
    <>
      <Helmet>
        <title>Publications – Brian Lupao Portfolio</title>
        <meta name="description" content="Academic and technical publications by Brian Lupao." />
      </Helmet>
      <section className="section-content">
        <h1 className="section-title">Publications</h1>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          {publications.map((pub, i) => (
            <article key={i} className="card">
              <h2 style={{ color: 'var(--color-gold-light)', marginBottom: "0.5rem", fontSize: '1.25rem' }}>
                <a href={pub.link} target="_blank" rel="noreferrer" style={{ textDecoration: 'none', color: 'inherit' }}>
                  {pub.title}
                </a>
              </h2>
              <p style={{ color: 'var(--color-jade)', fontWeight: 'bold', marginBottom: "0.5rem" }}>
                {pub.journal} <span style={{ color: 'var(--color-muted)' }}>({pub.year})</span>
              </p>
              <p style={{ color: 'var(--color-frost)', lineHeight: '1.6' }}>{pub.abstract}</p>
            </article>
          ))}
        </div>
      </section>
    </>
  );
}
