import { useEffect, useState } from 'react';
import { useAssets } from '../../context/AssetsContext';
import { ASSET_TYPES, ASSET_STATUSES } from '../../data/sampleAssets';
import SecureDocumentButton from './SecureDocumentButton';
import './AssetForm.css';

const emptyForm = {
  title: '',
  type: 'Patent',
  status: 'Pending',
  jurisdiction: '',
  applicationNumber: '',
  owner: '',
  filingDate: '',
  registrationDate: '',
  expiryDate: '',
  description: '',
};

export default function AssetForm({ editingAsset, onClose }) {
  const { addAsset, updateAsset } = useAssets();
  const [form, setForm] = useState(emptyForm);
  const [file, setFile] = useState(null);

  useEffect(() => {
    setForm(editingAsset ? { ...emptyForm, ...editingAsset } : emptyForm);
    setFile(null);
  }, [editingAsset]);

  const handleChange = (field) => (e) => setForm((f) => ({ ...f, [field]: e.target.value }));

  const handleFileChange = (e) => setFile(e.target.files?.[0] || null);

  const handleSubmit = async (e) => {
    e.preventDefault();

    // Only bother with multipart FormData when there's actually a file to
    // send — plain JSON is simpler for everything else.
    let payload = form;
    if (file) {
      const fd = new FormData();
      Object.entries(form).forEach(([key, value]) => {
        if (value !== null && value !== undefined) fd.append(key, value);
      });
      fd.append('document', file);
      payload = fd;
    }

    const success = editingAsset
      ? await updateAsset(editingAsset.id, payload)
      : await addAsset(payload);
    if (success) onClose();
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-panel" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>{editingAsset ? 'Edit asset' : 'Add new asset'}</h3>
          <button className="modal-close" onClick={onClose} aria-label="Close">×</button>
        </div>

        <form onSubmit={handleSubmit} className="asset-form">
          <label>
            Title
            <input required value={form.title} onChange={handleChange('title')} />
          </label>

          <div className="form-row">
            <label>
              Type
              <select value={form.type} onChange={handleChange('type')}>
                {ASSET_TYPES.map((t) => <option key={t}>{t}</option>)}
              </select>
            </label>
            <label>
              Status
              <select value={form.status} onChange={handleChange('status')}>
                {ASSET_STATUSES.map((s) => <option key={s}>{s}</option>)}
              </select>
            </label>
          </div>

          <label>
            Jurisdiction
            <input required value={form.jurisdiction} onChange={handleChange('jurisdiction')} placeholder="e.g. United States (USPTO)" />
          </label>

          <div className="form-row">
            <label>
              Application number
              <input value={form.applicationNumber} onChange={handleChange('applicationNumber')} />
            </label>
            <label>
              Owner
              <input value={form.owner} onChange={handleChange('owner')} />
            </label>
          </div>

          <div className="form-row form-row-3">
            <label>
              Filing date
              <input type="date" value={form.filingDate || ''} onChange={handleChange('filingDate')} />
            </label>
            <label>
              Registration date
              <input type="date" value={form.registrationDate || ''} onChange={handleChange('registrationDate')} />
            </label>
            <label>
              Expiry date
              <input type="date" value={form.expiryDate || ''} onChange={handleChange('expiryDate')} />
            </label>
          </div>

          <label>
            Description
            <textarea rows={3} value={form.description} onChange={handleChange('description')} />
          </label>

          <label>
            Patent / IP document (soft copy)
            <input
              type="file"
              accept=".pdf,.doc,.docx,.png,.jpg,.jpeg"
              onChange={handleFileChange}
            />
            {editingAsset?.hasDocument && !file && (
              <span style={{ display: 'block', marginTop: '0.4rem' }}>
                <SecureDocumentButton
                  assetId={editingAsset.id}
                  hasDocument
                  className="link-btn"
                  label="View current document"
                />
              </span>
            )}
            {file && (
              <span style={{ display: 'block', marginTop: '0.4rem', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                Selected: {file.name}
              </span>
            )}
          </label>

          <div className="form-actions">
            <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
            <button type="submit" className="btn btn-primary">
              {editingAsset ? 'Save changes' : 'Add asset'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
