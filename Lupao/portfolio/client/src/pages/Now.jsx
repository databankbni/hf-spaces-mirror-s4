import { useState, useEffect, useRef } from 'react';
import { Helmet } from 'react-helmet-async';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';
import { fallbackSettings } from '../data/fallbackPortfolioData';

export default function Now() {
  usePageTheme('now');
  const containerRef = useRef(null);
  const [nowData, setNowData] = useState(fallbackSettings.now);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/site-settings')
      .then(res => setNowData(res.data.settings?.now || fallbackSettings.now))
      .catch(() => setNowData(fallbackSettings.now))
      .finally(() => setLoading(false));
  }, []);

  useReveal(containerRef, [loading]);

  if (loading) {
    return <div className="page-enter flex min-h-screen items-center justify-center"><p className="text-[13px] text-white/50">Loading...</p></div>;
  }

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh' }}>
      <Helmet>
        <title>Now – Brian Portfolio</title>
      </Helmet>
      
      <div className="about-hero rv">
        <div className="agh-eye">Current Focus</div>
        <h1 className="agh-h1">What I'm doing now</h1>
        <p className="agh-sub mt-2">A snapshot of what I am focused on at the moment, inspired by the /now page movement.</p>
      </div>

      <div className="now-wrap mt-8 rv">
        <div className="now-sec">
          <div className="now-sec-lbl">Building & Creating</div>
          {nowData.building && nowData.building.length > 0 ? (
            nowData.building.map((item, idx) => (
              <div key={idx} className="nwe">
                <div className="nw-ico">{item.icon}</div>
                <div>
                  <div className="nw-t">{item.title}</div>
                  <div className="nw-s">{item.description}</div>
                </div>
              </div>
            ))
          ) : (
            <div className="nwe">
              <div className="nw-ico">💻</div>
              <div>
                <div className="nw-t">No active projects</div>
                <div className="nw-s">Check back soon!</div>
              </div>
            </div>
          )}
        </div>

        <div className="now-sec mt-10">
          <div className="now-sec-lbl">Research & Studies</div>
          <div className="nwe">
            <div className="nw-ico">📚</div>
            <div>
              <div className="nw-t">MSc Information Systems <span className="badge badge-g">In Progress</span></div>
              <div className="nw-s">Currently researching ethical AI integration in Southern African academic institutions.</div>
            </div>
          </div>
        </div>

        <div className="now-sec mt-10">
          <div className="now-sec-lbl">Life</div>
          <div className="nwe">
            <div className="nw-ico">🌍</div>
            <div>
              <div className="nw-t">Living in Mutare, Zimbabwe</div>
              <div className="nw-s">Enjoying the Eastern Highlands and balancing work with academic responsibilities.</div>
            </div>
          </div>
        </div>

        <p className="mt-12 text-[11.5px] italic text-[var(--text3)]">
          Last updated: June 2026.
        </p>
      </div>
    </div>
  );
}
