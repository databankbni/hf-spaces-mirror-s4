const mongoose = require('mongoose');

const faqSchema = mongoose.Schema(
  {
    question: {
      type: String,
      required: [true, 'Question is required'],
      trim: true,
      maxLength: 200,
    },
    answer: {
      type: String,
      required: [true, 'Answer is required'],
      trim: true,
      maxLength: 1000,
    },
    category: {
      type: String,
      enum: ['General', 'Research', 'Collaborations', 'Technical'],
      default: 'General',
    },
    order: {
      type: Number,
      default: 0,
    },
  },
  { timestamps: true }
);

module.exports = mongoose.model('Faq', faqSchema);
