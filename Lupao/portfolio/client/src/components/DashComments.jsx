import { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../api/axios';

export default function DashComments() {
  const [items, setItems] = useState([]);
  const load = () => api.get('/comment/getcomments').then(({ data }) => setItems(data.comments || [])).catch((err) => toast.error(err.response?.data?.message || 'Failed to load comments'));
  useEffect(() => { load(); }, []);
  const approve = async (id) => { await api.patch(`/comment/${id}/approve`); toast.success('Comment approved'); load(); };
  const remove = async (id) => { await api.delete(`/comment/${id}`); toast.success('Comment deleted'); load(); };
  return <section className="dashboard-panel"><div className="dashboard-panel-head"><div><p>Moderation</p><h2>Comments</h2></div><button type="button" onClick={load}>Refresh</button></div><div className="dashboard-list">{items.length === 0 && <div className="dashboard-empty">No comments yet.</div>}{items.map((item)=><article key={item._id} className="dashboard-list-card"><div><strong>{item.author || item.userName || item.userId}</strong><span>{item.postId || item.post}</span><p>{item.content || item.text}</p><small>{item.status || 'pending'} | {item.numberOfLikes || item.likes || 0} likes</small></div><div className="dashboard-row-actions"><button onClick={()=>approve(item._id)}>Approve</button><button onClick={()=>remove(item._id)}>Delete</button></div></article>)}</div></section>;
}
