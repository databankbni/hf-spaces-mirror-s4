import { useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../api/axios';

const emptyExperience = { title: '', company: '', dateRange: '', description: '', tagsText: '', order: '', currentlyWorking: false };
const splitList = (value) => value.split(',').map((item) => item.trim()).filter(Boolean);

function toForm(experience) {
  if (!experience) return emptyExperience;
  return { ...emptyExperience, ...experience, tagsText: Array.isArray(experience.tags) ? experience.tags.join(', ') : '', order: experience.order ?? '', currentlyWorking: Boolean(experience.currentlyWorking) };
}

function toPayload(form) {
  return { title: form.title.trim(), company: form.company.trim(), dateRange: form.dateRange.trim(), description: form.description.trim(), tags: splitList(form.tagsText), order: form.order === '' ? 0 : Number(form.order), currentlyWorking: Boolean(form.currentlyWorking) };
}

export default function DashExperiences() {
  const [experiences, setExperiences] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(emptyExperience);

  const sortedExperiences = useMemo(() => [...experiences].sort((a, b) => Number(a.order || 99) - Number(b.order || 99)), [experiences]);

  const fetchExperiences = async () => {
    setLoading(true);
    try { const res = await api.get('/experience'); setExperiences(res.data.experiences || []); }
    catch (err) { toast.error(err.response?.data?.message || 'Failed to fetch experiences'); }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchExperiences(); }, []);

  const startNew = () => { setEditing(null); setForm(emptyExperience); };
  const startEdit = (experience) => { setEditing(experience); setForm(toForm(experience)); };
  const updateField = (field, value) => setForm((current) => ({ ...current, [field]: value }));

  const handleSubmit = async (event) => {
    event.preventDefault();
    const payload = toPayload(form);
    if (!payload.title || !payload.company || !payload.description) { toast.error('Title, organization, and description are required'); return; }
    setSaving(true);
    try {
      if (editing) { await api.put('/experience/' + editing._id, payload); toast.success('Experience updated'); }
      else { await api.post('/experience', payload); toast.success('Experience created'); }
      startNew(); await fetchExperiences();
    } catch (err) { toast.error(err.response?.data?.message || err.response?.data?.error || 'Failed to save experience'); }
    finally { setSaving(false); }
  };

  const deleteExperience = async (experience) => {
    if (!window.confirm('Delete "' + experience.title + '"?')) return;
    try { await api.delete('/experience/' + experience._id); toast.success('Experience deleted'); if (editing?._id === experience._id) startNew(); await fetchExperiences(); }
    catch (err) { toast.error(err.response?.data?.message || 'Failed to delete experience'); }
  };

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_380px]">
      <section className="min-w-0">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--accent)' }}>CMS</p>
            <h1 className="font-serif text-4xl italic leading-none">Experience</h1>
            <p className="mt-2 text-sm" style={{ color: 'var(--text2)' }}>{experiences.length} timeline entries</p>
          </div>
          <button type="button" onClick={startNew} className="rounded-md px-4 py-2 text-sm font-semibold transition-all hover:-translate-y-px" style={{ background: 'var(--accent)', color: 'var(--bg)' }}>Add Experience</button>
        </div>
        <div className="overflow-hidden rounded-xl" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
          {loading ? <div className="p-6 text-sm" style={{ color: 'var(--text2)' }}>Loading experience...</div> : sortedExperiences.length === 0 ? <div className="p-6 text-sm" style={{ color: 'var(--text2)' }}>No experiences found. Create the first one from the editor.</div> : (
            <div className="divide-y" style={{ borderColor: 'var(--border)' }}>
              {sortedExperiences.map((experience, index) => (
                <article key={experience._id || experience.title || index} className="grid gap-3 p-4 sm:grid-cols-[1fr_auto]" style={{ borderBottom: '1px solid var(--border)' }}>
                  <div className="min-w-0">
                    <div className="mb-2 flex flex-wrap items-center gap-2">
                      <span className="rounded-full px-2 py-0.5 text-[10px] uppercase tracking-[.12em]" style={{ color: 'var(--accent)', background: 'var(--glow2)', border: '1px solid var(--border-a)' }}>{experience.dateRange || 'Timeline'}</span>
                      {experience.currentlyWorking && <span className="rounded-full px-2 py-0.5 text-[10px]" style={{ color: 'var(--green)', border: '1px solid var(--border)' }}>Current</span>}
                    </div>
                    <h2 className="truncate text-base font-semibold">{experience.title}</h2>
                    <p className="mt-1 text-sm" style={{ color: 'var(--accent)' }}>{experience.company || 'Organization not set'}</p>
                    <p className="mt-1 line-clamp-2 text-sm" style={{ color: 'var(--text2)' }}>{experience.description || 'No description yet.'}</p>
                    {Array.isArray(experience.tags) && experience.tags.length > 0 && <div className="mt-2 flex flex-wrap gap-1.5">{experience.tags.map((tag) => <span key={tag} className="htag">{tag}</span>)}</div>}
                  </div>
                  <div className="flex items-start gap-2 sm:justify-end">
                    <button type="button" onClick={() => startEdit(experience)} className="rounded-md border px-3 py-1.5 text-sm" style={{ borderColor: 'var(--border2)', color: 'var(--text)' }}>Edit</button>
                    <button type="button" onClick={() => deleteExperience(experience)} className="rounded-md border px-3 py-1.5 text-sm" style={{ borderColor: 'rgba(248,113,113,.35)', color: 'var(--red)' }}>Delete</button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      </section>
      <aside className="lg:sticky lg:top-[78px] lg:self-start">
        <form onSubmit={handleSubmit} className="rounded-xl p-4" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
          <div className="mb-4"><p className="text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--text3)' }}>{editing ? 'Editing' : 'Composer'}</p><h2 className="font-serif text-2xl italic">{editing ? 'Update role' : 'Create role'}</h2></div>
          <label className="field-label">Role / title</label><input className="input-field mb-3" value={form.title} onChange={(e) => updateField('title', e.target.value)} placeholder="MSc Researcher & Systems Developer" />
          <label className="field-label">Organization</label><input className="input-field mb-3" value={form.company} onChange={(e) => updateField('company', e.target.value)} placeholder="Africa University" />
          <div className="grid grid-cols-2 gap-3"><div><label className="field-label">Period</label><input className="input-field mb-3" value={form.dateRange} onChange={(e) => updateField('dateRange', e.target.value)} placeholder="2024 - Present" /></div><div><label className="field-label">Order</label><input type="number" className="input-field mb-3" value={form.order} onChange={(e) => updateField('order', e.target.value)} placeholder="1" /></div></div>
          <label className="field-label">Tags</label><input className="input-field mb-3" value={form.tagsText} onChange={(e) => updateField('tagsText', e.target.value)} placeholder="Research, Full-stack, Lead" />
          <label className="field-label">Description</label><textarea className="input-field mb-3 min-h-[150px] resize-y" value={form.description} onChange={(e) => updateField('description', e.target.value)} placeholder="Describe the role and impact" />
          <label className="mb-4 flex items-center gap-2 text-sm" style={{ color: 'var(--text2)' }}><input type="checkbox" checked={form.currentlyWorking} onChange={(e) => updateField('currentlyWorking', e.target.checked)} />Current role</label>
          <div className="flex gap-2"><button disabled={saving} className="flex-1 rounded-md px-4 py-2 text-sm font-semibold disabled:opacity-60" style={{ background: 'var(--accent)', color: 'var(--bg)' }}>{saving ? 'Saving...' : editing ? 'Save changes' : 'Create experience'}</button>{editing && <button type="button" onClick={startNew} className="rounded-md border px-4 py-2 text-sm" style={{ borderColor: 'var(--border2)', color: 'var(--text2)' }}>Cancel</button>}</div>
        </form>
      </aside>
    </div>
  );
}
