import React, { useState } from 'react';

const LETTERS = "Brian Lupao".split("");
const FUN_EMOJIS = ["🚀", "💻", "⚡", "🎓", "🧠", "🔥"];

export default function InteractiveName() {
  const [emojis, setEmojis] = useState([]);

  const handleHover = (index, e) => {
    // Generate a random emoji that floats up
    const emoji = FUN_EMOJIS[Math.floor(Math.random() * FUN_EMOJIS.length)];
    const rect = e.target.getBoundingClientRect();
    
    const newEmoji = {
      id: Date.now() + Math.random(),
      emoji,
      left: rect.left + 5 + (Math.random() * 10 - 5),
      top: rect.top - 20,
    };
    
    setEmojis(prev => [...prev, newEmoji]);
    
    // Remove after animation
    setTimeout(() => {
      setEmojis(prev => prev.filter(em => em.id !== newEmoji.id));
    }, 1000);
  };

  return (
    <>
      <strong className="interactive-name" style={{ display: 'inline-flex', gap: '1px' }}>
        {LETTERS.map((char, i) => (
          <span 
            key={i} 
            className="interactive-char"
            onMouseEnter={(e) => char !== " " && handleHover(i, e)}
            style={{ display: 'inline-block', transition: 'transform 0.2s', whiteSpace: 'pre' }}
          >
            {char}
          </span>
        ))}
      </strong>
      
      {/* Floating Emojis Overlay */}
      {emojis.map(em => (
        <span 
          key={em.id} 
          style={{
            position: 'fixed',
            left: em.left,
            top: em.top,
            zIndex: 9999,
            pointerEvents: 'none',
            fontSize: '18px',
            animation: 'floatUpAndFade 1s cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards'
          }}
        >
          {em.emoji}
        </span>
      ))}
      <style>{`
        .interactive-char:hover { transform: translateY(-4px) scale(1.1); color: #60a5fa; cursor: default; }
        @keyframes floatUpAndFade {
          0% { transform: translateY(0) scale(0.5); opacity: 1; }
          100% { transform: translateY(-40px) scale(1.5); opacity: 0; }
        }
      `}</style>
    </>
  );
}
