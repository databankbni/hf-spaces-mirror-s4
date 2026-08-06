import { useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../api/axios';

const emptyProject = {
  title: '', slug: '', label: 'Project', icon: 'BL', description: '', techStackText: '', tagsText: '', status: 'active', featured: false, liveDemo: '', githubLink: '', order: '',
};

const slugify = (value) => value.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
const splitList = (value) => value.split(',').map((item) => item.trim()).filter(Boolean);

function toForm(project) {
  if (!project) return emptyProject;
  return { ...emptyProject, ...project, techStackText: Array.isArray(project.techStack) ? project.techStack.join(', ') : '', tagsText: Array.isArray(project.tags) ? project.tags.join(', ') : '', featured: Boolean(project.featured), order: project.order ?? '' };
}

function toPayload(form) {
  return { title: form.title.trim(), slug: slugify(form.slug || form.title), label: form.label.trim() || 'Project', icon: form.icon.trim() || 'BL', description: form.description.trim(), techStack: splitList(form.techStackText), tags: splitList(form.tagsText), status: form.status, featured: Boolean(form.featured), liveDemo: form.liveDemo.trim(), githubLink: form.githubLink.trim(), order: form.order === '' ? 0 : Number(form.order) };
}

export default function DashProjects() {
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(emptyProject);

  const activeCount = useMemo(() => projects.filter((project) => project.status !== 'draft').length, [projects]);

  const fetchProjects = async () => {
    setLoading(true);
    try { const res = await api.get('/projects'); setProjects(res.data.projects || []); }
    catch (err) { toast.error(err.response?.data?.message || 'Failed to fetch projects'); }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchProjects(); }, []);

  const startNew = () => { setEditing(null); setForm(emptyProject); };
  const startEdit = (project) => { setEditing(project); setForm(toForm(project)); };
  const updateField = (field, value) => {
    setForm((current) => {
      const next = { ...current, [field]: value };
      if (field === 'title' && (!current.slug || current.slug === slugify(current.title))) next.slug = slugify(value);
      return next;
    });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const payload = toPayload(form);
    if (!payload.title || !payload.slug || !payload.description) { toast.error('Title, slug, and description are required'); return; }
    setSaving(true);
    try {
      if (editing) { await api.put('/projects/' + editing._id, payload); toast.success('Project updated'); }
      else { await api.post('/projects', payload); toast.success('Project created'); }
      startNew(); await fetchProjects();
    } catch (err) { toast.error(err.response?.data?.message || 'Failed to save project'); }
    finally { setSaving(false); }
  };

  const deleteProject = async (project) => {
    if (!window.confirm('Delete "' + project.title + '"?')) return;
    try { await api.delete('/projects/' + project._id); toast.success('Project deleted'); if (editing?._id === project._id) startNew(); await fetchProjects(); }
    catch (err) { toast.error(err.response?.data?.message || 'Failed to delete project'); }
  };

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_380px]">
      <section className="min-w-0">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--accent)' }}>CMS</p>
            <h1 className="font-serif text-4xl italic leading-none">Projects</h1>
            <p className="mt-2 text-sm" style={{ color: 'var(--text2)' }}>{projects.length} total, {activeCount} active</p>
          </div>
          <button type="button" onClick={startNew} className="rounded-md px-4 py-2 text-sm font-semibold transition-all hover:-translate-y-px" style={{ background: 'var(--accent)', color: 'var(--bg)' }}>Add Project</button>
        </div>
        <div className="overflow-hidden rounded-xl" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
          {loading ? <div className="p-6 text-sm" style={{ color: 'var(--text2)' }}>Loading projects...</div> : projects.length === 0 ? <div className="p-6 text-sm" style={{ color: 'var(--text2)' }}>No projects found. Create the first one from the editor.</div> : (
            <div className="divide-y" style={{ borderColor: 'var(--border)' }}>
              {projects.map((project, index) => (
                <article key={project._id || project.slug || index} className="grid gap-3 p-4 sm:grid-cols-[1fr_auto]" style={{ borderBottom: '1px solid var(--border)' }}>
                  <div className="min-w-0">
                    <div className="mb-2 flex flex-wrap items-center gap-2">
                      <span className="rounded-full px-2 py-0.5 text-[10px] uppercase tracking-[.12em]" style={{ color: 'var(--accent)', background: 'var(--glow2)', border: '1px solid var(--border-a)' }}>{project.label || 'Project'}</span>
                      <span className="rounded-full px-2 py-0.5 text-[10px]" style={{ color: project.status === 'draft' ? 'var(--text3)' : 'var(--green)', border: '1px solid var(--border)' }}>{project.status || 'active'}</span>
                      {project.featured && <span className="rounded-full px-2 py-0.5 text-[10px]" style={{ color: 'var(--amber)', border: '1px solid rgba(245,158,11,.25)' }}>Featured</span>}
                    </div>
                    <h2 className="truncate text-base font-semibold">{project.title}</h2>
                    <p className="mt-1 line-clamp-2 text-sm" style={{ color: 'var(--text2)' }}>{project.description || 'No description yet.'}</p>
                    <p className="mt-2 text-[11px]" style={{ color: 'var(--text3)' }}>/{project.slug}</p>
                  </div>
                  <div className="flex items-start gap-2 sm:justify-end">
                    <button type="button" onClick={() => startEdit(project)} className="rounded-md border px-3 py-1.5 text-sm" style={{ borderColor: 'var(--border2)', color: 'var(--text)' }}>Edit</button>
                    <button type="button" onClick={() => deleteProject(project)} className="rounded-md border px-3 py-1.5 text-sm" style={{ borderColor: 'rgba(248,113,113,.35)', color: 'var(--red)' }}>Delete</button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      </section>
      <aside className="lg:sticky lg:top-[78px] lg:self-start">
        <form onSubmit={handleSubmit} className="rounded-xl p-4" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
          <div className="mb-4"><p className="text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--text3)' }}>{editing ? 'Editing' : 'Composer'}</p><h2 className="font-serif text-2xl italic">{editing ? 'Update project' : 'Create project'}</h2></div>
          <label className="field-label">Title</label><input className="input-field mb-3" value={form.title} onChange={(e) => updateField('title', e.target.value)} placeholder="Project title" />
          <label className="field-label">Slug</label><input className="input-field mb-3" value={form.slug} onChange={(e) => updateField('slug', e.target.value)} placeholder="project-url-slug" />
          <div className="grid grid-cols-2 gap-3"><div><label className="field-label">Label</label><input className="input-field mb-3" value={form.label} onChange={(e) => updateField('label', e.target.value)} placeholder="AI platform" /></div><div><label className="field-label">Status</label><select className="input-field mb-3" value={form.status} onChange={(e) => updateField('status', e.target.value)}><option value="active">Active</option><option value="completed">Completed</option><option value="published">Published</option><option value="draft">Draft</option></select></div></div>
          <label className="field-label">Description</label><textarea className="input-field mb-3 min-h-[96px] resize-y" value={form.description} onChange={(e) => updateField('description', e.target.value)} placeholder="Short project summary" />
          <label className="field-label">Tech stack</label><input className="input-field mb-3" value={form.techStackText} onChange={(e) => updateField('techStackText', e.target.value)} placeholder="React, Node.js, MongoDB" />
          <label className="field-label">Tags</label><input className="input-field mb-3" value={form.tagsText} onChange={(e) => updateField('tagsText', e.target.value)} placeholder="AI, Research, Production" />
          <div className="grid grid-cols-2 gap-3"><div><label className="field-label">Icon</label><input className="input-field mb-3" value={form.icon} onChange={(e) => updateField('icon', e.target.value)} placeholder="AU" /></div><div><label className="field-label">Order</label><input type="number" className="input-field mb-3" value={form.order} onChange={(e) => updateField('order', e.target.value)} placeholder="1" /></div></div>
          <label className="field-label">Live URL</label><input className="input-field mb-3" value={form.liveDemo} onChange={(e) => updateField('liveDemo', e.target.value)} placeholder="https://..." />
          <label className="field-label">GitHub URL</label><input className="input-field mb-3" value={form.githubLink} onChange={(e) => updateField('githubLink', e.target.value)} placeholder="https://github.com/..." />
          <label className="mb-4 flex items-center gap-2 text-sm" style={{ color: 'var(--text2)' }}><input type="checkbox" checked={form.featured} onChange={(e) => updateField('featured', e.target.checked)} />Featured project</label>
          <div className="flex gap-2"><button disabled={saving} className="flex-1 rounded-md px-4 py-2 text-sm font-semibold disabled:opacity-60" style={{ background: 'var(--accent)', color: 'var(--bg)' }}>{saving ? 'Saving...' : editing ? 'Save changes' : 'Create project'}</button>{editing && <button type="button" onClick={startNew} className="rounded-md border px-4 py-2 text-sm" style={{ borderColor: 'var(--border2)', color: 'var(--text2)' }}>Cancel</button>}</div>
        </form>
      </aside>
    </div>
  );
}
