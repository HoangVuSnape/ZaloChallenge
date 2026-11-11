# Offline Submission Container for Team_TVD — Zalo AI Challenge 2026 (DataMate)
FROM vllm/vllm-openai:v0.10.1.1

# Clear upstream OpenAI entrypoint so `CMD ["bash", "/code/predict.sh"]` works directly
ENTRYPOINT []

WORKDIR /code

ENV HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    PIP_NO_CACHE_DIR=1 \
    NCCL_P2P_DISABLE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/code \
    DATAMATE_CACHE_DIR=/tmp/datamate_lakehouse

COPY requirements.txt /code/requirements.txt
RUN pip install --no-cache-dir -r /code/requirements.txt && \
    pip install --no-cache-dir nvidia-nccl-cu12==2.27.7

COPY src/ /code/src/
COPY prompts/ /code/prompts/
COPY models/ /code/models/
COPY training_code/ /code/training_code/
COPY predict.sh /code/predict.sh
COPY README.md /code/README.md

# Normalize CRLF -> LF when built from Windows checkouts and make shell scripts executable
RUN sed -i 's/\r$//' /code/predict.sh /code/training_code/train.sh && \
    chmod +x /code/predict.sh /code/training_code/train.sh

CMD ["bash", "/code/predict.sh"]
