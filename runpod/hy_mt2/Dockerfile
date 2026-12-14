FROM nvidia/cuda:12.4.1-devel-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/runpod-volume/huggingface \
    LLAMA_CACHE=/runpod-volume/llama-cache

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake git libcurl4-openssl-dev pkg-config python3 python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Keep source checkout as a separate layer so later linker fixes do not re-clone it.
RUN git clone https://github.com/ggml-org/llama.cpp.git /opt/llama.cpp \
    && cd /opt/llama.cpp \
    && git fetch --depth=1 origin pull/19357/head:refs/remotes/origin/pr-19357 \
    && git checkout --detach refs/remotes/origin/pr-19357

# CUDA devel images ship the driver stub as libcuda.so, while dependent CUDA
# libraries request the SONAME libcuda.so.1 during final executable linking.
RUN test -f /usr/local/cuda/lib64/stubs/libcuda.so \
    && ln -sf libcuda.so /usr/local/cuda/lib64/stubs/libcuda.so.1

RUN cd /opt/llama.cpp \
    && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF \
       -DGGML_CUDA=ON -DLLAMA_CURL=ON -DLLAMA_BUILD_UI=OFF \
       -DLLAMA_USE_PREBUILT_UI=OFF -DLLAMA_BUILD_WEBUI=OFF \
       -DCMAKE_EXE_LINKER_FLAGS="-Wl,-rpath-link,/usr/local/cuda/lib64/stubs" \
       -DCMAKE_SHARED_LINKER_FLAGS="-Wl,-rpath-link,/usr/local/cuda/lib64/stubs" \
    && cmake --build build --config Release --parallel 2 --target llama-server \
    && test -x build/bin/llama-server

RUN pip3 install --no-cache-dir runpod requests==2.32.3

WORKDIR /app
COPY handler.py /app/handler.py
CMD ["python3", "-u", "/app/handler.py"]
