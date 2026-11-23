FROM python:3.12-slim AS whisper-build
RUN apt-get update && apt-get install -y --no-install-recommends cmake g++ make && rm -rf /var/lib/apt/lists/*
COPY .local-tools/whisper-source.tar.gz /tmp/whisper-source.tar.gz
RUN echo '2c2b020305abe6024c07716d40c71a7172182dd2063e076b8b509882023aa7bb  /tmp/whisper-source.tar.gz' | sha256sum -c - && mkdir /src && tar -xzf /tmp/whisper-source.tar.gz --strip-components=1 -C /src
RUN cmake -S /src -B /src/build -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF -DGGML_OPENMP=OFF -DGGML_CUDA=OFF -DWHISPER_BUILD_TESTS=OFF && cmake --build /src/build --target whisper-cli -j2

FROM python:3.12-slim
WORKDIR /app
ENV PYTEST_ADDOPTS="-p no:cacheprovider"
ENV WHISPER_BIN=/usr/local/bin/whisper-cli WHISPER_MODEL=/opt/ritmo-model/ggml-base.bin
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libstdc++6 && rm -rf /var/lib/apt/lists/*
COPY --from=whisper-build /src/build/bin/whisper-cli /usr/local/bin/whisper-cli
COPY --from=whisper-build /src/LICENSE /usr/share/licenses/whisper.cpp/LICENSE
COPY .local-tools/ggml-base.bin /opt/ritmo-model/ggml-base.bin
RUN echo '60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe  /opt/ritmo-model/ggml-base.bin' | sha256sum -c -
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home app
COPY app ./app
COPY tests ./tests
ARG RITMO_REVISION=unknown
ENV RITMO_REVISION=${RITMO_REVISION}
LABEL org.opencontainers.image.revision=${RITMO_REVISION}
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers", "--workers", "1"]
