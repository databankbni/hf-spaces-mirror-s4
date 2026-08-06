import React, { useState, useRef, useEffect } from 'react';
import { FaArrowUp, FaCheckDouble } from 'react-icons/fa6';

export default function IosContactForm() {
  const [messages, setMessages] = useState([
    { id: 1, text: "Hi Brian! I saw your portfolio and would love to chat.", isSender: true },
    { id: 2, text: "Hey! Thanks for reaching out. What's on your mind? (You can send me a message right here!)", isSender: false }
  ]);
  const [inputValue, setInputValue] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isTyping]);

  const handleSend = (e) => {
    e.preventDefault();
    if (!inputValue.trim()) return;

    const newMessage = { id: Date.now(), text: inputValue.trim(), isSender: true, isNew: true };
    setMessages(prev => [...prev, newMessage]);
    setInputValue('');
    
    // Simulate typing and reply
    setIsTyping(true);
    setTimeout(() => {
      setIsTyping(false);
      setMessages(prev => [...prev, { 
        id: Date.now() + 1, 
        text: "Got it! This is just a UI demo, but you can email me directly at lupaobrian98@gmail.com.", 
        isSender: false,
        isNew: true
      }]);
    }, 1500);
  };

  return (
    <div className="ios-contact-container">
      <div className="ios-contact-header">
        <div className="ios-avatar">
          <span>BL</span>
        </div>
        <div className="ios-header-info">
          <strong>Brian Lupao</strong>
          <small>iMessage</small>
        </div>
      </div>
      
      <div className="ios-chat-area">
        <div className="ios-chat-timestamp">Today 9:41 AM</div>
        {messages.map((msg) => (
          <div key={msg.id} className={`ios-message-row ${msg.isSender ? 'sender' : 'receiver'} ${msg.isNew ? 'animate-in' : ''}`}>
            {!msg.isSender && <div className="ios-message-avatar">BL</div>}
            <div className={`ios-bubble ${msg.isSender ? 'ios-bubble-blue' : 'ios-bubble-gray'}`}>
              {msg.text}
            </div>
            {msg.isSender && <div className="ios-read-receipt">Delivered</div>}
          </div>
        ))}
        {isTyping && (
          <div className="ios-message-row receiver">
            <div className="ios-message-avatar">BL</div>
            <div className="ios-bubble ios-bubble-gray typing-indicator">
              <span></span><span></span><span></span>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form className="ios-input-area" onSubmit={handleSend}>
        <input 
          type="text" 
          placeholder="iMessage" 
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
        />
        <button type="submit" className={`ios-send-btn ${inputValue.trim() ? 'active' : ''}`} disabled={!inputValue.trim()}>
          <FaArrowUp />
        </button>
      </form>
    </div>
  );
}
