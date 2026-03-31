# Production Deployment Guide

This guide outlines how to deploy Pharma Diligence with a proper distributed architecture:
- **Web Service**: Lightweight FastAPI API on Render (512MB+)
- **Worker Service**: Background document processing on Render
- **Message Queue**: Redis via Upstash for task distribution

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│  Frontend (React)                                               │
│  Deployed on Vercel                                             │
│  https://your-frontend.vercel.app                              │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│ Render Web Service (FastAPI)                                    │
│ https://your-api.onrender.com                                  │
│ - Lightweight API endpoints                                     │
│ - Queue file uploads to Redis                                   │
│ - Serve project metadata                                        │
└────────────────┬─────────────────────────────────────────────────┘
                 │
                 │ Enqueue tasks
                 ▼
        ┌────────────────┐
        │   Upstash      │
        │   Redis        │
        └────────┬───────┘
                 │ Dequeue & process
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│ Render Background Worker                                        │
│ Dedicated service running RQ worker                             │
│ - CPU/Memory intensive document processing                      │
│ - Docling PDF parsing + OCR                                     │
│ - Embedding generation + vector storage                         │
│ - LLM-based insight extraction                                  │
└─────────────────────────────────────────────────────────────────┘
```

## Step 1: Set Up Upstash Redis

Redis is the message queue that connects the web service and worker.

### Create Upstash Account & Database

1. Go to https://console.upstash.com
2. Sign up (free tier available)
3. Click **Create Database**
4. Choose:
   - **Region**: Use the same region as your Render services (e.g., `us-east-1`)
   - **Database Name**: `pharma-diligence` or similar
   - **Eviction**: `NoEviction` (keep data)
5. Click **Create**

### Copy Redis URL

1. Go to **Details** tab
2. Copy the **Redis URL** (looks like `rediss://default:password@host:port`)
3. Keep this safe — you'll need it for both Render services

## Step 2: Update Environment Variables

### For Web Service (App)

Add to Render environment variables:

```
REDIS_URL=rediss://default:<password>@<host>:<port>
DATABASE_URL=postgresql://<user>:<password>@<host>:<port>/<dbname>
SUPABASE_URL=...
SUPABASE_SERVICE_ROLE_KEY=...
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=...
AWS_BUCKET_NAME=...
HUGGINGFACE_API_TOKEN=...
PINECONE_API_KEY=...
PINECONE_INDEX_NAME=pharma-chunks
PINECONE_CLOUD=aws
PINECONE_REGION=us-east-1
LLM_PROVIDER=huggingface
EMBEDDING_MODEL=BAAI/bge-base-en-v1.5
PROCESSING_TIMEOUT_MINUTES=20
```

**Important**: 
- `REDIS_URL` is the new critical variable (from Upstash)
- `DATABASE_URL` should point to Render Postgres (external URL for local testing)
- Leave empty locally if using SQLite for development

### For Worker Service

Same environment variables as web service.

## Step 3: Deploy Web Service (Existing)

Your existing Render deployment needs one update:

1. Go to https://dashboard.render.com
2. Select your web service
3. Go to **Environment**
4. Add `REDIS_URL=` with your Upstash Redis URL
5. Deploy

## Step 4: Create Background Worker Service

### On Render Dashboard

1. Click **New +**
2. Select **Background Worker**
3. Configure:
   - **Name**: `pharma-diligence-worker`
   - **Repository**: Your GitHub repo (same as web service)
   - **Branch**: `main` (or your deployment branch)
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `python -m app.worker`
   - **Instance Type**: 
     - **Free tier**: 512MB (minimum, may still run out during heavy PDFs)
     - **Recommended**: 2GB for comfortable operation
   - **Auto-deploy**: Yes
4. Go to **Environment** and add all env vars (same as web service)
5. Click **Create Background Worker**

### Verify Worker is Running

1. Go to worker service logs
2. Look for: `✓ Redis connection successful`
3. Look for: `✓ Worker initialized: 'pharma-worker-1'`
4. You should see: `✓ Ready to process tasks...`

If you see connection errors:
- Check `REDIS_URL` is correctly set
- Verify Upstash database is in same region as Render
- Try redeploying the worker

## Step 5: Test the Deployment

### Upload a Small PDF

1. Go to your frontend app (Vercel)
2. Create a project
3. Upload a small PDF (< 10MB)
4. Watch the status transition:
   ```
   pending → processing → completed
   ```

### Monitor Logs

**Web Service Logs** (Render):
```
✓ Enqueued app.extraction.queue_tasks.process_document_async (job_id=process_file_123)
```

**Worker Logs** (Render):
```
[Step 1/6] Downloading from S3...
[Step 2/6] Parsing PDF with Docling...
[Step 3/6] Chunking document...
[Step 4/6] Generating embeddings...
[Step 5/6] Storing vectors in Pinecone...
[Step 6/6] Extracting LLM insights...
✓ Extraction completed successfully
```

### If File Gets Stuck at "processing"

Check worker logs for:
- Out of memory errors (increase worker RAM)
- Redis connection errors (check REDIS_URL)
- Pipeline import failures (check requirements.txt)
- Timeout errors (increase PROCESSING_TIMEOUT_MINUTES)

## Step 6: Frontend Configuration (Vercel)

Ensure `VITE_API_BASE_URL` is set:

```
VITE_API_BASE_URL=https://your-api.onrender.com
```

This should already be set if you completed the earlier frontend deployment.

## Scaling Considerations

### Document Processing Gets Slow

**Option A: Increase Worker RAM**
- Render free: 512MB (minimum)
- Render paid: 2GB recommended for production
- Cost: ~$7/month for dedicated 2GB instance

**Option B: Multiple Workers**
- Create 2-3 worker instances on Render
- All share the same Redis queue
- Tasks automatically distribute
- Better for high throughput

To add more workers:
1. Clone the existing worker service on Render
2. Give it a different name (`pharma-diligence-worker-2`)
3. Set same environment variables
4. Both pull from same Redis queue

### Redis Rate Limit

Upstash free tier has 10,000 commands/day. For light usage this is fine. If exceeded:
- Upgrade Upstash plan (~$20/month for reasonable capacity)
- Or set up self-hosted Redis on Render (more complex)

## Troubleshooting

### "REDIS_URL not set" Error

**Symptom**: File upload returns 500, logs show "REDIS_URL environment variable not set"

**Fix**:
1. Go to Render web service settings
2. Verify `REDIS_URL` is present (not empty)
3. Redeploy

### Worker Never Picks Up Tasks

**Symptom**: Files stay in "pending" forever, worker logs show no new jobs

**Fix**:
1. Check worker is actually running (look for "Ready to process tasks")
2. Verify `REDIS_URL` is identical on web service and worker
3. Try connecting to Redis manually from worker logs
4. Check Upstash database status (https://console.upstash.com)

### Out of Memory During Processing

**Symptom**: Worker logs show memory exceeded, worker crashes

**Fix**:
1. Increase worker RAM on Render (512MB → 2GB)
2. Additionally, check if PDF is unusually large:
   - Very large PDFs (100MB+) may need even more RAM
   - Consider pre-processing large files
3. Monitor each step in worker logs to see where memory spikes

### Redis Connection Timeout

**Symptom**: Worker logs show "Failed to connect to Redis: connection timeout"

**Fix**:
1. Verify Upstash region matches Render region
2. Check Upstash database is active (not paused)
3. Verify `REDIS_URL` has correct password (no special char escaping)
4. Try pinging Upstash database from Render's diagnostic console

## Monitoring Health

### Check Web Service

```bash
curl https://your-api.onrender.com/health
# Should return: {"status": "ok"}
```

### Check Worker Queue

Redis commands via Upstash console:
```redis
LLEN rq:queue:default         # Number of pending tasks
HGET rq:job:JOB_ID status     # Status of specific job
FLUSHDB                        # Clear all tasks (destructive!)
```

### Check Vector Storage

```bash
# Verify Pinecone connectivity
python -c "from app.models.pinecone_client import PineconeClient; print(PineconeClient.get_index().describe_index_stats())"
```

## Local Development

### Use SQLite Locally

Keep `.env` clean - no `DATABASE_URL`:

```bash
# Local development uses SQLite automatically
DATABASE_URL=          # Leave empty
REDIS_URL=            # Leave empty (no queue needed for BackgroundTasks)
```

### Optional: Use Redis Locally

If you want to test the queue architecture locally:

```bash
# Install Redis locally or via Docker
brew install redis  # macOS
# or
docker run -d -p 6379:6379 redis

# In .env:
REDIS_URL=redis://localhost:6379

# Run worker in separate terminal
python -m app.worker

# API will queue tasks to local Redis
uvicorn app.api.main:app --reload
```

## Next Steps

1. **Monitoring**: Set up Sentry or similar for error tracking
2. **Logging Aggregation**: Render logs are ephemeral; consider Papertrail
3. **Alerting**: Set up Render notifications for worker crashes
4. **Optimization**: Profile document processing to identify bottlenecks

## Support

For issues:
1. Check Render logs (web service + worker)
2. Check Upstash Redis status
3. Verify all environment variables are set
4. Test locally with SQLite + BackgroundTasks first
