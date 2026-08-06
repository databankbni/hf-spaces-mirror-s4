# NOODLES QUANTARION LLM  
## Model Card / README  
### (QUANTARION-EDU-AI)

---

## Model Summary

**Model Name:** NOODLES Quantarion LLM  
**Repository:** Aqarion13/QUANTARION-EDU-AI  
**Model Type:** Autoregressive Language Model  
**Base Architecture:** GPT-2 Small (124M parameters)  
**Framework:** PyTorch / Transformers  
**Interface:** Gradio (Hugging Face Spaces)  
**License:** Apache-2.0  

This model is a **small, multilingual, educational language model** intended for low-stakes text generation and experimentation.

---

## Intended Use

### Supported Use Cases
- Educational experimentation with language models  
- Text generation (stories, prompts, continuations)  
- Autocomplete-style generation  
- Demonstrations of transformer-based LLMs  

### Not Intended For
- High-risk or safety-critical applications  
- Medical, legal, or financial decision support  
- Autonomous agents or tool-using systems  
- Claims of reasoning, planning, or intelligence  

---

## Architecture

- Decoder-only transformer
- Autoregressive next-token prediction
- Fixed context window (GPT-2 class)
- No tool use
- No external memory
- No reinforcement learning or alignment layer

---

## Training Data

The model was fine-tuned on **publicly available datasets**:

- Wikipedia (English)
- Project Gutenberg (public-domain books)
- OpenWebText (curated subset)

### Preprocessing
- Text cleaning and normalization  
- Tokenization using GPT-2 BPE tokenizer  
- Fixed-length token blocks for training  

No private, proprietary, or sensitive data was used.

---

## Supported Languages

- English (primary, strongest performance)
- Hindi
- Chinese
- Spanish

Non-English performance is limited and varies by domain.

---

## Evaluation

### Evaluation Scope
Evaluation is limited to **standard language modeling performance**.  
This model is **not evaluated** as a research system, autonomous agent, or reasoning engine.

### Metrics

| Metric | Observed Range |
|------|----------------|
| Perplexity | ~16.8 – 18.5 |
| Next-token accuracy | ~72 – 75% |
| Generation stability | Stable within short–medium contexts |

Metrics are computed on held-out validation subsets drawn from the same distribution as training data.

### Qualitative Findings
- Grammatically coherent English generation  
- Local coherence only (short-horizon)  
- No emergent reasoning or planning  
- Degradation under long prompts  

---

## Limitations

- Small parameter count (124M)  
- Short context window  
- No long-term memory  
- No reasoning or abstraction capabilities  
- Performance degrades outside training distribution  

---

## Safety and Ethics

- No autonomous behavior
- No self-directed actions
- No real-world execution capability
- May reflect biases present in public text corpora

Users are responsible for downstream use and outputs.

---

## Release Information

- **Version:** v2.0  
- **Release Date:** 2026-02-03  
- **Maintainer:** Aqarion13  

---

## Attribution

- Base Model: GPT-2 Small (OpenAI)  
- Fine-tuning and deployment: Aqarion13  

---

## Summary

NOODLES Quantarion LLM is a **small, educational, multilingual text generation model** designed for experimentation and learning. It makes no claims beyond standard GPT-2–class language modeling behavior.