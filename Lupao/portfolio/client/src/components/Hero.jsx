// src/components/Hero.jsx
import React from "react";
import { motion } from "framer-motion";
import "../assets/portfolio.css"; // ensure global styles are loaded

export default function Hero() {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="hero"
    >
      <h1>Welcome to My Portfolio</h1>
      <p>Computer Science student and leader.</p>
      <div className="hero-actions">
        <a href="#projects" className="cta">View Projects</a>
        <a href="#experience" className="cta secondary">My Experience</a>
      </div>
    </motion.div>
  );
}
