import { useEffect, useState } from 'react';
import { apiFetch } from '../../api/client';

// Expanded row content: comment thread + expiry-reminder status.
export default function AssetDetailPanel({ asset }) {
  const [comments, setComments] = useState([]);
  const [body, setBody] = useState('');
  const [loading, setLoading] = useState(true);
  const [posting, setPosting] = useState(false);

  const loadComments = async () => {
    setLoading(true);
    try {
      const res = await apiFetch(`/assets/${asset.id}/comments/`);
      if (res.ok) setComments(await res.json());
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadComments(); }, [asset.id]);

  const handlePostComment = async (e) => {
    e.preventDefault();
    if (!body.trim()) return;
    setPosting(true);
    try {
      const res = await apiFetch(`/assets/${asset.id}/comments/`, {
        method: 'POST',
        body: JSON.stringify({ body }),
      });
      if (res.ok) {
        setBody('');
        await loadComments();
      }
    } finally {
      setPosting(false);
    }
  };

  return (
    <div className="asset-detail-panel">
      <div className="asset-detail-col">
        <h4>Comments</h4>
        {loading ? (
          <p className="asset-no-date">Loading…</p>
        ) : (
          <div className="asset-comment-list">
            {comments.length === 0 && <p className="asset-no-date">No comments yet.</p>}
            {comments.map((c) => (
              <div key={c.id} className="asset-comment">
                <strong>{c.username}</strong>
                <span className="asset-comment-time">{new Date(c.createdAt).toLocaleString()}</span>
                <p>{c.body}</p>
              </div>
            ))}
          </div>
        )}
        <form onSubmit={handlePostComment} className="asset-comment-form">
          <input
            placeholder="Add a comment…"
            value={body}
            onChange={(e) => setBody(e.target.value)}
          />
          <button className="btn btn-primary" type="submit" disabled={posting || !body.trim()}>
            {posting ? 'Posting…' : 'Post'}
          </button>
        </form>
      </div>

      <div className="asset-detail-col">
        <h4>Expiry reminder</h4>
        <p className="asset-no-date" style={{ marginBottom: '0.5rem' }}>
          The owner is emailed automatically 3 days before this asset's expiry date.
        </p>
        {asset.expiryReminderSentAt ? (
          <p className="asset-comment-time">
            Reminder sent {new Date(asset.expiryReminderSentAt).toLocaleString()}.
          </p>
        ) : (
          <p className="asset-no-date">No reminder sent yet.</p>
        )}
      </div>
    </div>
  );
}
