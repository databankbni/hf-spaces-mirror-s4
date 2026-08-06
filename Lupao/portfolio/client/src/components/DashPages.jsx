import { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../api/axios';

const sections = ['heroSlides', 'stats', 'about', 'now', 'contact', 'social'];

export default function DashPages() {
  const [settings, setSettings] = useState(null);
  const [active, setActive] = useState('about');
  const [draft, setDraft] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.get('/site-settings')
      .then(({ data }) => {
        setSettings(data.settings || {});
        setDraft(JSON.stringify((data.settings || {}).about || {}, null, 2));
      })
      .catch((err) => toast.error(err.response?.data?.message || 'Failed to load page content'))
      .finally(() => setLoading(false));
  }, []);

  const selectSection = (section) => {
    setActive(section);
    setDraft(JSON.stringify(settings?.[section] ?? {}, null, 2));
  };

  const save = async () => {
    try {
      setSaving(true);
      const parsed = JSON.parse(draft);
      const { data } = await api.put('/site-settings', { [active]: parsed });
      setSettings(data.settings);
      toast.success('Page content saved');
    } catch (err) {
      toast.error(err instanceof SyntaxError ? 'JSON is not valid' : err.response?.data?.message || 'Failed to save');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="dashboard-panel">Loading page content...</div>;

  return (
    <section className="dashboard-panel">
      <div className="dashboard-panel-head">
        <div>
          <p>Page CMS</p>
          <h2>Edit public page content</h2>
        </div>
        <button type="button" onClick={save} disabled={saving}>{saving ? 'Saving...' : 'Save section'}</button>
      </div>
      <div className="dashboard-chip-row">
        {sections.map((section) => (
          <button key={section} type="button" className={active === section ? 'is-active' : ''} onClick={() => selectSection(section)}>{section}</button>
        ))}
      </div>
      <textarea className="dashboard-json-editor" value={draft} onChange={(event) => setDraft(event.target.value)} spellCheck="false" />
      <p className="dashboard-help-text">This edits the content used by Home, About, Now, Contact and profile surfaces. In demo mode it updates runtime content; with Mongo enabled it persists to the database.</p>
    </section>
  );
}
