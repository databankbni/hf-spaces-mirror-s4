import { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';
import { fallbackProjects } from '../data/fallbackPortfolioData';

function ProjectLink({ href, children, ...props }) {
  const target = href || '#';
  const isExternal = /^https?:///.test(target);
  return isExternal ? (
    <a href={target} target="_blank" rel="noreferrer" {...props}>
      {children}
    </a>
  ) : (
    <Link to={target} {...props}>
      {children}
    </Link>
  );
}

export default function Projects() {
  usePageTheme('projects');
  const containerRef = useRef(null);
  const [projects, setProjects] = useState(fallbackProjects);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/projects')
      .then(res => setProjects(res.data.projects?.length ? res.data.projects : fallbackProjects))
      .catch(() => setProjects(fallbackProjects))
      .finally(() => setLoading(false));
  }, []);

  useReveal(containerRef, [loading]);

  if (loading) {
    return <div className="page-enter flex min-h-screen items-center justify-center"><p className="text-[13px] text-white/50">Loading projects...</p></div>;
  }

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh' }}>
      <div className="proj-hero rv">
        <div className="pgh-eye">Selected Work</div>
        <h1 className="pgh-h1">Projects &<br/>Experiments</h1>
        <p className="pgh-sub">A portfolio of production systems, research platforms, and institutional tools built across health, education, governance, finance, AI, and student services.</p>
      </div>

      <div className="proj-grid mt-12 rv">
        {projects.map((p) => (
          <ProjectLink href={p.liveDemo || p.link || '#'} key={p._id} className="pcard group">
            <div className="pc-top">
              <div className="pci">{p.icon || 'BL'}</div>
              <div className="pca">-&gt;</div>
            </div>
            <span className="pcard-lbl">{p.label || 'Project'}</span>
            <h3>{p.title}</h3>
            <p>{p.description}</p>
            <div className="flex flex-wrap gap-1">
              {(p.tags || []).map(t => (
                <span key={t} className="ptag">{t}</span>
              ))}
            </div>
          </ProjectLink>
        ))}
      </div>
    </div>
  );
}
