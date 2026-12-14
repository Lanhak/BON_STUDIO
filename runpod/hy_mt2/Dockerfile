FROM nvidia/cuda:12.4.1-devel-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/runpod-volume/huggingface \
    LLAMA_CACHE=/runpod-volume/llama-cache

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake git libcurl4-openssl-dev pkg-config python3 python3-pip \
    && rm -rf /var/lib/apt/lists/*

RUN git clone https://github.com/ggml-org/llama.cpp.git /opt/llama.cpp \
    && cd /opt/llama.cpp \
    && git fetch --depth=1 origin pull/19357/head:refs/remotes/origin/pr-19357 \
    && git checkout --detach refs/remotes/origin/pr-19357 \
    && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF \
       -DGGML_CUDA=ON -DLLAMA_CURL=ON -DLLAMA_BUILD_UI=OFF \
       -DCMAKE_EXE_LINKER_FLAGS="-L/usr/local/cuda/lib64/stubs -lcuda" \
       -DLLAMA_USE_PREBUILT_UI=OFF -DLLAMA_BUILD_WEBUI=OFF \
    && cmake --build build --config Release --parallel 2 --target llama-server \
    && test -x build/bin/llama-server

RUN pip3 install --no-cache-dir runpod requests==2.32.3

WORKDIR /app
COPY handler.py /app/handler.py
CMD ["python3", "-u", "/app/handler.py"]
