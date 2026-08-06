import { useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../api/axios';

const emptyPost = {
  title: '',
  slug: '',
  excerpt: '',
  content: '',
  category: 'Research',
  status: 'published',
  tagsText: '',
};

const slugify = (value) => value
  .trim()
  .toLowerCase()
  .replace(/[^a-z0-9]+/g, '-')
  .replace(/^-+|-+$/g, '');

function toForm(post) {
  if (!post) return emptyPost;
  return {
    ...emptyPost,
    ...post,
    tagsText: Array.isArray(post.tags) ? post.tags.join(', ') : '',
  };
}

function toPayload(form) {
  return {
    title: form.title.trim(),
    slug: slugify(form.slug || form.title),
    excerpt: form.excerpt.trim(),
    summary: form.excerpt.trim(),
    content: form.content.trim(),
    category: form.category,
    status: form.status,
    tags: form.tagsText.split(',').map((tag) => tag.trim()).filter(Boolean),
  };
}

export default function DashPosts() {
  const [posts, setPosts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(emptyPost);

  const publishedCount = useMemo(() => posts.filter((post) => post.status === 'published').length, [posts]);

  const fetchPosts = async () => {
    setLoading(true);
    try {
      const res = await api.get('/blog/all');
      setPosts(res.data.posts || []);
    } catch (err) {
      toast.error(err.response?.data?.message || 'Failed to fetch posts');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchPosts();
  }, []);

  const startNew = () => {
    setEditing(null);
    setForm(emptyPost);
  };

  const startEdit = (post) => {
    setEditing(post);
    setForm(toForm(post));
  };

  const updateField = (field, value) => {
    setForm((current) => {
      const next = { ...current, [field]: value };
      if (field === 'title' && (!current.slug || current.slug === slugify(current.title))) {
        next.slug = slugify(value);
      }
      return next;
    });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const payload = toPayload(form);
    if (!payload.title || !payload.slug || !payload.content) {
      toast.error('Title, slug, and content are required');
      return;
    }

    setSaving(true);
    try {
      if (editing) {
        await api.put(`/blog/${editing._id}`, payload);
        toast.success('Post updated');
      } else {
        await api.post('/blog', payload);
        toast.success('Post published');
      }
      startNew();
      await fetchPosts();
    } catch (err) {
      toast.error(err.response?.data?.message || 'Failed to save post');
    } finally {
      setSaving(false);
    }
  };

  const deletePost = async (post) => {
    if (!window.confirm(`Delete "${post.title}"?`)) return;
    try {
      await api.delete(`/blog/${post._id}`);
      toast.success('Post deleted');
      if (editing?._id === post._id) startNew();
      await fetchPosts();
    } catch (err) {
      toast.error(err.response?.data?.message || 'Failed to delete post');
    }
  };

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_380px]">
      <section className="min-w-0">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--accent)' }}>CMS</p>
            <h1 className="font-serif text-4xl italic leading-none">Blog posts</h1>
            <p className="mt-2 text-sm" style={{ color: 'var(--text2)' }}>{posts.length} total, {publishedCount} published</p>
          </div>
          <button type="button" onClick={startNew} className="rounded-md px-4 py-2 text-sm font-semibold transition-all hover:-translate-y-px" style={{ background: 'var(--accent)', color: 'var(--bg)' }}>New post</button>
        </div>

        <div className="overflow-hidden rounded-xl" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
          {loading ? (
            <div className="p-6 text-sm" style={{ color: 'var(--text2)' }}>Loading posts...</div>
          ) : posts.length === 0 ? (
            <div className="p-6 text-sm" style={{ color: 'var(--text2)' }}>No posts yet. Create the first one from the editor.</div>
          ) : (
            <div className="divide-y" style={{ borderColor: 'var(--border)' }}>
              {posts.map((post) => (
                <article key={post._id} className="grid gap-3 p-4 sm:grid-cols-[1fr_auto]" style={{ borderBottom: '1px solid var(--border)' }}>
                  <div className="min-w-0">
                    <div className="mb-2 flex flex-wrap items-center gap-2">
                      <span className="rounded-full px-2 py-0.5 text-[10px] uppercase tracking-[.12em]" style={{ color: 'var(--accent)', background: 'var(--glow2)', border: '1px solid var(--border-a)' }}>{post.category || 'Opinion'}</span>
                      <span className="rounded-full px-2 py-0.5 text-[10px]" style={{ color: post.status === 'published' ? 'var(--green)' : 'var(--text3)', border: '1px solid var(--border)' }}>{post.status || 'draft'}</span>
                    </div>
                    <h2 className="truncate text-base font-semibold">{post.title}</h2>
                    <p className="mt-1 line-clamp-2 text-sm" style={{ color: 'var(--text2)' }}>{post.excerpt || post.summary || 'No excerpt yet.'}</p>
                    <p className="mt-2 text-[11px]" style={{ color: 'var(--text3)' }}>/{post.slug}</p>
                  </div>
                  <div className="flex items-start gap-2 sm:justify-end">
                    <button type="button" onClick={() => startEdit(post)} className="rounded-md border px-3 py-1.5 text-sm" style={{ borderColor: 'var(--border2)', color: 'var(--text)' }}>Edit</button>
                    <button type="button" onClick={() => deletePost(post)} className="rounded-md border px-3 py-1.5 text-sm" style={{ borderColor: 'rgba(248,113,113,.35)', color: 'var(--red)' }}>Delete</button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      </section>

      <aside className="lg:sticky lg:top-[78px] lg:self-start">
        <form onSubmit={handleSubmit} className="rounded-xl p-4" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
          <div className="mb-4">
            <p className="text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--text3)' }}>{editing ? 'Editing' : 'Composer'}</p>
            <h2 className="font-serif text-2xl italic">{editing ? 'Update post' : 'Write post'}</h2>
          </div>

          <label className="field-label">Title</label>
          <input className="input-field mb-3" value={form.title} onChange={(e) => updateField('title', e.target.value)} placeholder="Post title" />

          <label className="field-label">Slug</label>
          <input className="input-field mb-3" value={form.slug} onChange={(e) => updateField('slug', e.target.value)} placeholder="post-url-slug" />

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="field-label">Category</label>
              <select className="input-field mb-3" value={form.category} onChange={(e) => updateField('category', e.target.value)}>
                <option>Research</option>
                <option>Development</option>
                <option>Academia</option>
                <option>Technology</option>
                <option>Opinion</option>
              </select>
            </div>
            <div>
              <label className="field-label">Status</label>
              <select className="input-field mb-3" value={form.status} onChange={(e) => updateField('status', e.target.value)}>
                <option value="published">Published</option>
                <option value="draft">Draft</option>
              </select>
            </div>
          </div>

          <label className="field-label">Tags</label>
          <input className="input-field mb-3" value={form.tagsText} onChange={(e) => updateField('tagsText', e.target.value)} placeholder="AI, Research, Africa" />

          <label className="field-label">Excerpt</label>
          <textarea className="input-field mb-3 min-h-[72px] resize-y" value={form.excerpt} onChange={(e) => updateField('excerpt', e.target.value)} placeholder="Short summary for the blog page" />

          <label className="field-label">Content</label>
          <textarea className="input-field min-h-[220px] resize-y font-mono text-[12px]" value={form.content} onChange={(e) => updateField('content', e.target.value)} placeholder="Write the article body here..." />

          <div className="mt-4 flex gap-2">
            <button disabled={saving} className="flex-1 rounded-md px-4 py-2 text-sm font-semibold disabled:opacity-60" style={{ background: 'var(--accent)', color: 'var(--bg)' }}>{saving ? 'Saving...' : editing ? 'Save changes' : 'Publish post'}</button>
            {editing && <button type="button" onClick={startNew} className="rounded-md border px-4 py-2 text-sm" style={{ borderColor: 'var(--border2)', color: 'var(--text2)' }}>Cancel</button>}
          </div>
        </form>
      </aside>
    </div>
  );
}
