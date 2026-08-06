import React from "react";
import { Helmet } from "react-helmet-async";

const awards = [
  {
    title: "Excellence in Software Engineering Award",
    organization: "Tech Innovators Society",
    year: "2023",
    description: "Awarded for outstanding contributions to scalable backend architectures."
  },
  {
    title: "Hackathon Winner: AI for Good",
    organization: "Global AI Initiative",
    year: "2022",
    description: "First place out of 50+ teams for developing an AI tool predicting local weather anomalies to assist farmers."
  }
];

export default function Awards() {
  return (
    <>
      <Helmet>
        <title>Awards & Grants – Brian Lupao Portfolio</title>
        <meta name="description" content="Awards and grants received by Brian Lupao." />
      </Helmet>
      <section className="section-content">
        <h1 className="section-title">Awards & Grants</h1>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: '1.5rem' }}>
          {awards.map((award, i) => (
            <div key={i} className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <h2 style={{ color: 'var(--color-gold-light)', fontSize: '1.25rem', margin: 0 }}>{award.title}</h2>
                <span style={{ backgroundColor: 'var(--color-surface-hover)', padding: '0.2rem 0.6rem', borderRadius: '4px', fontSize: '0.8rem', color: 'var(--color-gold)' }}>
                  {award.year}
                </span>
              </div>
              <p style={{ color: 'var(--color-jade)', fontWeight: '500', margin: 0 }}>{award.organization}</p>
              <p style={{ color: 'var(--color-frost)', margin: 0, marginTop: '0.5rem', lineHeight: '1.5' }}>{award.description}</p>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
