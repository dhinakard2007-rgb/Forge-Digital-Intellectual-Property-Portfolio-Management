import { useEffect, useRef, useState } from 'react';
import './HowItWorksModal.css';

// Real video player for the "How it works" walkthrough.
// Drop your recorded video at forge-ui/public/videos/how-it-works.mp4
// (see forge-ui/public/videos/README.md) and it plays here automatically.
// If the file is missing, this shows a clear placeholder instead of a
// broken player, with a link to the script you can record it from.
const VIDEO_SRC = '/videos/how-it-works.mp4';
const POSTER_SRC = '/videos/how-it-works-poster.jpg'; // optional, safe to omit

export default function HowItWorksModal({ onClose }) {
  const videoRef = useRef(null);
  const [videoMissing, setVideoMissing] = useState(false);

  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  useEffect(() => {
    // Autoplay once opened, if the browser allows it (muted autoplay is
    // generally allowed; if blocked, the user just presses play manually).
    videoRef.current?.play?.().catch(() => {});
  }, []);

  return (
    <div className="hiw-overlay" onClick={onClose}>
      <div className="hiw-modal glass-panel aurora-edge is-active" onClick={(e) => e.stopPropagation()}>
        <button className="hiw-close" onClick={onClose} aria-label="Close">✕</button>

        <p className="eyebrow">How it works</p>
        <h2 className="hiw-title">Problem, objective, and solution — in 60 seconds</h2>

        {videoMissing ? (
          <div className="hiw-video-missing">
            <p>
              No video file found yet at <code>public/videos/how-it-works.mp4</code>.
            </p>
            <p className="hiw-body-text">
              Record a screen-capture walking through the app (upload an asset, show the
              dashboard, open notifications) and save it to that exact path —
              it'll play here automatically, no code changes needed.
            </p>
          </div>
        ) : (
          <video
            ref={videoRef}
            className="hiw-video"
            src={VIDEO_SRC}
            poster={POSTER_SRC}
            controls
            playsInline
            onError={() => setVideoMissing(true)}
          >
            Your browser doesn't support embedded video.
          </video>
        )}
      </div>
    </div>
  );
}
