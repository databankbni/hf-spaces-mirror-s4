import React, { useState } from 'react';
import { FaSpotify, FaPlay, FaPause, FaForward, FaBackward } from 'react-icons/fa6';

export default function PlaylistWidget() {
  const [isPlaying, setIsPlaying] = useState(false);

  return (
    <div className="playlist-widget">
      <div className="playlist-header">
        <FaSpotify className="spotify-icon" />
        <span>Currently Listening</span>
      </div>
      
      <div className="playlist-content">
        <div className="album-art">
          <div className={`vinyl ${isPlaying ? 'spinning' : ''}`}></div>
          <img src="https://images.unsplash.com/photo-1614613535308-eb5fbd3d2c17?auto=format&fit=crop&w=150&q=80" alt="Album cover" />
        </div>
        
        <div className="track-info">
          <h4>Lofi Coding Beats</h4>
          <p>Chillwave</p>
          
          <div className="player-controls">
            <button className="control-btn"><FaBackward /></button>
            <button className="control-btn play-btn" onClick={() => setIsPlaying(!isPlaying)}>
              {isPlaying ? <FaPause /> : <FaPlay />}
            </button>
            <button className="control-btn"><FaForward /></button>
          </div>
          
          <div className="progress-bar">
            <div className="progress-fill" style={{ width: isPlaying ? '45%' : '0%', transition: 'width 20s linear' }}></div>
          </div>
        </div>
      </div>
    </div>
  );
}
