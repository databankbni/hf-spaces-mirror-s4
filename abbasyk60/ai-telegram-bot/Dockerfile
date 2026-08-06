FROM ghcr.io/ggml-org/llama.cpp:server

ENV LLAMA_ARG_HOST=0.0.0.0
ENV LLAMA_ARG_PORT=7860
ENV LLAMA_ARG_HF_REPO=bartowski/microsoft_Phi-4-mini-instruct-GGUF
ENV LLAMA_ARG_HF_FILE=microsoft_Phi-4-mini-instruct-Q4_K_M.gguf
ENV LLAMA_ARG_CTX_SIZE=32768
ENV LLAMA_ARG_THREADS=2
ENV LLAMA_ARG_BATCH=64

EXPOSE 7860

CMD ["--host", "0.0.0.0", "--port", "7860", "--hf-repo", "bartowski/microsoft_Phi-4-mini-instruct-GGUF", "--hf-file", "microsoft_Phi-4-mini-instruct-Q4_K_M.gguf", "--ctx-size", "32768", "--threads", "2", "--batch-size", "64"]
