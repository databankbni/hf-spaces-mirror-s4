import { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../api/axios';

const emptyAward = { title: '', year: '', org: '', description: '', imageUrl: '', sourceLabel: '', sourceUrl: '', order: '' };

function normalizeAward(award, index) {
  return {
    ...emptyAward,
    ...award,
    _rowId: award._id || award.id || `award-${award.title || 'untitled'}-${award.year || index}-${index}`,
    _isSeeded: !award._id && !award.id,
  };
}

export default function DashAwards() {
  const [awards, setAwards] = useState([]);
  const [formData, setFormData] = useState(emptyAward);
  const [currentAward, setCurrentAward] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const fetchAwards = async () => {
    setLoading(true);
    try {
      const res = await api.get('/awards');
      setAwards((res.data.awards || []).map(normalizeAward));
    } catch (err) {
      toast.error(err.response?.data?.message || 'Failed to fetch awards');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAwards();
  }, []);

  const openForm = (award = null) => {
    setCurrentAward(award);
    setFormData(award ? {
      title: award.title || '',
      year: award.year || '',
      org: award.org || '',
      description: award.description || '',
      imageUrl: award.imageUrl || '',
      sourceLabel: award.sourceLabel || '',
      sourceUrl: award.sourceUrl || '',
      order: award.order ?? '',
    } : emptyAward);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    const payload = {
      ...formData,
      year: formData.year ? Number(formData.year) : undefined,
      order: formData.order !== '' ? Number(formData.order) : undefined,
    };

    try {
      if (currentAward?._id) {
        await api.put(`/awards/${currentAward._id}`, payload);
        toast.success('Award updated');
      } else {
        await api.post('/awards', payload);
        toast.success(currentAward?._isSeeded ? 'Seeded award copied into editable records' : 'Award created');
      }
      openForm(null);
      await fetchAwards();
    } catch (err) {
      toast.error(err.response?.data?.message || err.response?.data?.error || 'Failed to save award');
    } finally {
      setSaving(false);
    }
  };

  const deleteAward = async (award) => {
    if (!award._id) {
      toast.error('Seeded awards are read-only until copied into the database');
      return;
    }
    try {
      await api.delete(`/awards/${award._id}`);
      toast.success('Award deleted');
      if (currentAward?._id === award._id) openForm(null);
      await fetchAwards();
    } catch (err) {
      toast.error(err.response?.data?.message || 'Failed to delete award');
    }
  };

  return (
    <div className="grid gap-5 xl:grid-cols-[1fr_360px]">
      <section className="rounded-xl p-4" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="dash-h1">Manage Awards</h1>
            <p className="dash-sub mb-0">Recognition, bursaries, and milestones shown on the public portfolio.</p>
          </div>
          <button type="button" onClick={() => openForm(null)} className="rounded-md px-4 py-2 text-sm font-semibold transition-all hover:-translate-y-px" style={{ background: 'var(--accent)', color: 'var(--bg)' }}>
            Add Award
          </button>
        </div>

        <div className="tbl-w overflow-x-auto">
          <table>
            <thead>
              <tr>
                <th>Year</th>
                <th>Award</th>
                <th>Organization</th>
                <th>Source</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan="5">Loading awards...</td></tr>
              ) : awards.length ? (
                awards.map((award) => (
                  <tr key={award._rowId}>
                    <td>{award.year || 'N/A'}</td>
                    <td>
                      <div className="td-t">{award.icon ? `${award.icon} ${award.title}` : award.title}</div>
                      {(award.description || award.org) && <div className="mt-1 text-[11px] leading-5" style={{ color: 'var(--text2)' }}>{award.description || award.org}</div>}
                    </td>
                    <td>{award.org || '-'}</td>
                    <td>{award.sourceUrl ? <a href={award.sourceUrl} target="_blank" rel="noreferrer" className="sb sb-pub no-underline">Source</a> : <span className={award._isSeeded ? 'sb sb-pend' : 'sb sb-pub'}>{award._isSeeded ? 'Seeded' : 'Database'}</span>}</td>
                    <td>
                      <div className="t-acts">
                        <button type="button" onClick={() => openForm(award)} className="t-btn">{award._isSeeded ? 'Copy' : 'Edit'}</button>
                        <button type="button" onClick={() => deleteAward(award)} disabled={award._isSeeded} className="t-btn del disabled:cursor-not-allowed disabled:opacity-40">Delete</button>
                      </div>
                    </td>
                  </tr>
                ))
              ) : (
                <tr><td colSpan="5">No awards found. Create the first award from the form.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <aside className="cpw max-w-none">
        <h2 className="mb-1 text-sm font-semibold" style={{ color: 'var(--text)' }}>{currentAward ? (currentAward._isSeeded ? 'Copy seeded award' : 'Edit award') : 'Create award'}</h2>
        <p className="mb-4 text-xs" style={{ color: 'var(--text2)' }}>Seeded rows are visible immediately. Copy one to make it editable when MongoDB is connected.</p>
        <form onSubmit={handleSave}>
          <label className="field-label">Title</label>
          <input className="input-field mb-3" value={formData.title} onChange={(e) => setFormData({ ...formData, title: e.target.value })} placeholder="Award title" required />

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="field-label">Year</label>
              <input type="number" className="input-field mb-3" value={formData.year} onChange={(e) => setFormData({ ...formData, year: e.target.value })} placeholder="2026" />
            </div>
            <div>
              <label className="field-label">Order</label>
              <input type="number" className="input-field mb-3" value={formData.order} onChange={(e) => setFormData({ ...formData, order: e.target.value })} placeholder="1" />
            </div>
          </div>

          <label className="field-label">Organization</label>
          <input className="input-field mb-3" value={formData.org} onChange={(e) => setFormData({ ...formData, org: e.target.value })} placeholder="Africa University" />

          <label className="field-label">Description</label>
          <textarea className="input-field min-h-[120px] resize-y" value={formData.description} onChange={(e) => setFormData({ ...formData, description: e.target.value })} placeholder="Optional context" />

          <label className="field-label mt-3">Source URL</label>
          <input className="input-field mb-3" value={formData.sourceUrl} onChange={(e) => setFormData({ ...formData, sourceUrl: e.target.value })} placeholder="https://..." />

          <div className="mt-4 flex gap-2">
            <button disabled={saving} className="flex-1 rounded-md px-4 py-2 text-sm font-semibold disabled:opacity-60" style={{ background: 'var(--accent)', color: 'var(--bg)' }}>{saving ? 'Saving...' : currentAward ? 'Save award' : 'Create award'}</button>
            {currentAward && <button type="button" onClick={() => openForm(null)} className="rounded-md border px-4 py-2 text-sm" style={{ borderColor: 'var(--border2)', color: 'var(--text2)' }}>Cancel</button>}
          </div>
        </form>
      </aside>
    </div>
  );
}
