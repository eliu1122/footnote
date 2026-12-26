# The hosted SEC Simplifier: the same app.py, reading the index from Supabase
# and writing answers with Gemini's free tier. Built for Hugging Face Spaces
# (Docker SDK), which runs containers as uid 1000 and routes to port 7860.
#
# Secrets are not baked in. Set them in the Space's settings:
#   SUPABASE_DB_URL   session-pooler connection string, password included
#   GEMINI_API_KEY    from https://aistudio.google.com/apikey

FROM python:3.11-slim

RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    VECTOR_STORE=supabase \
    SEC_SIMPLIFIER_BACKEND=gemini \
    SEC_SIMPLIFIER_HOST=0.0.0.0 \
    PORT=7860
WORKDIR /home/user/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Download the embedding model (~80 MB) at build time, so the first visitor's
# question does not wait for it - and a model host outage cannot break startup.
RUN python -c "from chromadb.utils.embedding_functions import DefaultEmbeddingFunction as E; E()(['warm up'])"

COPY --chown=user . .

EXPOSE 7860
CMD ["python", "app.py"]
