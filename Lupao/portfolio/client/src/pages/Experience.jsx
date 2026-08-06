import { useEffect, useRef, useState } from 'react';
import { Helmet } from 'react-helmet-async';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';
import { fallbackSettings } from '../data/fallbackPortfolioData';

export default function Experience() {
  usePageTheme('experience');
  const containerRef = useRef(null);
  const [experiences, setExperiences] = useState(fallbackSettings.experience || []);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/site-settings')
      .then((res) => setExperiences(res.data.settings?.experience?.length ? res.data.settings.experience : fallbackSettings.experience))
      .catch(() => setExperiences(fallbackSettings.experience || []))
      .finally(() => setLoading(false));
  }, []);

  useReveal(containerRef, [loading]);

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh' }}>
      <Helmet>
        <title>Experience - Brian Portfolio</title>
      </Helmet>
      
      <div className="about-hero rv">
        <div className="agh-eye">Career & Leadership</div>
        <h1 className="agh-h1">Experience</h1>
        <p className="agh-sub mt-2">A timeline of professional work, research roles, and leadership across software and academic contexts.</p>
      </div>

      <div className="exp-wrap mt-8 rv">
        <div className="tl">
          {experiences.map((exp, index) => (
            <div key={`${exp.title}-${exp.dateRange || index}`} className="tl-item">
              <div className="tl-date">{exp.dateRange}</div>
              <h3 className="tl-title">{exp.title}</h3>
              <div className="tl-co">{exp.company}</div>
              <p className="tl-desc">{exp.description}</p>
              <div className="tl-tags">
                {(exp.tags || []).map((tag) => <span key={tag} className="atag">{tag}</span>)}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}