import { useEffect, useRef, useState } from 'react';
import { Helmet } from 'react-helmet-async';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';
import { fallbackSettings } from '../data/fallbackPortfolioData';

export default function About() {
  usePageTheme('about');
  const containerRef = useRef(null);
  const [settings, setSettings] = useState(fallbackSettings);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/site-settings')
      .then((res) => setSettings(res.data.settings || fallbackSettings))
      .catch(() => setSettings(fallbackSettings))
      .finally(() => setLoading(false));
  }, []);

  useReveal(containerRef, [loading]);

  const about = settings.about || fallbackSettings.about;
  const social = settings.social || fallbackSettings.social;
  const bio = about.bio?.length ? about.bio : fallbackSettings.about.bio;
  const education = about.education?.length ? about.education : fallbackSettings.about.education;
  const leadership = about.leadership?.length ? about.leadership : fallbackSettings.about.leadership || [];
  const awards = settings.awards?.length ? settings.awards : fallbackSettings.awards || [];

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh' }}>
      <Helmet>
        <title>About - Brian Portfolio</title>
        <meta name="description" content="About Brian Lupao" />
      </Helmet>
      
      <div className="about-hero rv">
        <div className="agh-eye">Background</div>
        <h1 className="agh-h1">Researcher, Developer,<br/>& Technologist</h1>
        <p className="agh-sub mt-2">{about.researchInterests}</p>
      </div>

      <div className="about-wrap rv">
        <aside>
          <div className="av">BL</div>
          <div className="av-info">
            {about.institution || 'Africa University'}<br/>
            {about.location || 'Mutare, Zimbabwe'}<br/>
            {about.email || 'lupaob@africau.edu'}
          </div>
          <div className="av-links">
            {social.github && <a href={social.github} target="_blank" rel="noreferrer" className="av-link"><span>GH</span> GitHub</a>}
            {social.linkedin && <a href={social.linkedin} target="_blank" rel="noreferrer" className="av-link"><span>IN</span> LinkedIn</a>}
            {social.scholar && <a href={social.scholar} target="_blank" rel="noreferrer" className="av-link"><span>SC</span> Scholar</a>}
            {social.cvUrl && <a href={social.cvUrl} target="_blank" rel="noreferrer" className="av-link"><span>CV</span> View CV</a>}
          </div>
        </aside>

        <main className="about-text">
          <h3>The Intersection of Software & Research</h3>
          {bio.map((paragraph, index) => <p key={index}>{paragraph}</p>)}

          <h3>Research Interests</h3>
          <p>{about.researchInterests}</p>

          {leadership.length > 0 && (
            <div className="leadership-section mt-8 border-t border-[var(--border)] pt-6">
              <h3 className="mb-4">Leadership & Recognition</h3>
              <div className="leadership-grid">
                {leadership.map((item) => (
                  <article key={item.title + '-' + item.organization} className="leadership-card">
                    <div className="leadership-meta">{item.period}</div>
                    <h4>{item.title}</h4>
                    <p className="leadership-org">{item.organization}</p>
                    <p>{item.description}</p>
                    <div className="leadership-tags">
                      {(item.tags || []).map((tag) => <span key={tag}>{tag}</span>)}
                    </div>
                    {item.sourceUrl && <a href={item.sourceUrl} target="_blank" rel="noreferrer">Verified source -&gt;</a>}
                  </article>
                ))}
              </div>
            </div>
          )}

          {awards.length > 0 && (
            <div className="leadership-section mt-8 border-t border-[var(--border)] pt-6">
              <h3 className="mb-4">Awards & Support</h3>
              <div className="award-proof-list">
                {awards.slice(0, 5).map((award) => (
                  <article key={award.title + '-' + award.year} className="award-proof-card">
                    <span>{award.year}</span>
                    <div>
                      <h4>{award.title}</h4>
                      <p>{award.org}</p>
                      {award.description && <small>{award.description}</small>}
                    </div>
                    {award.sourceUrl && <a href={award.sourceUrl} target="_blank" rel="noreferrer">Source</a>}
                  </article>
                ))}
              </div>
            </div>
          )}

          <div className="mt-8 border-t border-[var(--border)] pt-6">
            <h3 className="mb-4">Education</h3>
            {education.map((item, index) => (
              <div key={`${item.degree}-${item.years}`} className={`edu-row ${index === education.length - 1 ? 'border-none' : ''}`}>
                <div className="flex items-center justify-between gap-4">
                  <div className="edu-deg">{item.degree}</div>
                  <div className="edu-yr">{item.years}</div>
                </div>
                <div className="edu-school">{item.school}</div>
              </div>
            ))}
          </div>
        </main>
      </div>
    </div>
  );
}