# Production Architecture Refactor - Summary

## What Changed

Your application now uses a **distributed worker architecture** instead of BackgroundTasks. This solves the 512MB memory ceiling on Render.

### New Files Created

1. **`app/core/queue.py`**
   - Task queue management using RQ (Redis Queue)
   - `get_queue()`: Connect to Redis
   - `enqueue_task()`: Queue tasks for processing
   - `get_task_result()`: Retrieve completed task results

2. **`app/worker.py`**
   - Worker service that runs on separate Render instance
   - Listens to Redis queue for tasks
   - Processes document uploads, insights, etc.
   - Has its own memory allocation (1-2GB recommended)

3. **`app/extraction/queue_tasks.py`**
   - Task function definitions for the worker
   - `process_document_async()`: Process uploaded PDFs
   - `process_insights_async()`: Extract insights after user tags
   - `extract_insights_async()`: Category-based extraction
   - `extract_key_findings_async()`: Find key insights

4. **`DEPLOYMENT_WORKER.md`**
   - Complete step-by-step deployment guide
   - Architecture diagrams
   - Troubleshooting section
   - Monitoring and scaling guidance

5. **`render.yaml`**
   - Infrastructure-as-code for Render deployment
   - Defines web service + worker service configs
   - All environment variables specified

### Modified Files

1. **`app/api/endpoints/projects.py`**
   - Upload endpoint now uses `enqueue_task()` instead of `BackgroundTasks.add_task()`
   - Removed dependency on FastAPI BackgroundTasks
   - Updated category tagging to queue insights extraction

2. **`requirements.txt`**
   - Added `redis>=5.0.0` - Redis client
   - Added `rq>=1.15.0` - Redis Queue framework

## How It Works Now

### Old Flow (Limited by 512MB)
```
User uploads PDF → FastAPI BackgroundTask
  → Heavy imports (8GB total)
  → Memory exceeded
  → Task dies
  → File stuck in pending
```

### New Flow (Unlimited by task separation)
```
User uploads PDF → FastAPI API (lightweight)
  → S3 upload (streaming, no buffering)
  → Queue task to Redis
  → Return response immediately (200 OK)

[Background Worker Process]
  → Picks task from Redis queue
  → Full 1-2GB of RAM available
  → Docling parsing
  → OCR + embeddings
  → Stores vectors in Pinecone
  → Updates database
  → Removes from queue
```

## Deployment Steps (In Order)

### 1. Create Upstash Redis (5 mins)
- Go to https://console.upstash.com
- Create free database
- Copy Redis URL
- Cost: Free up to 10K commands/day

### 2. Update Render Web Service (5 mins)
- Add `REDIS_URL` env var
- Redeploy
- Test: `curl https://your-api.onrender.com/health`

### 3. Create Render Worker Service (5 mins)
- New "Background Worker" on Render
- Start command: `python -m app.worker`
- Copy all env vars from web service
- Recommend: 2GB instance (not free tier)
- Redeploy

### 4. Test Upload (5-10 mins)
- Upload small PDF from frontend
- Watch logs in both services
- Expected: File transitions pending → processing → completed
- Check that worker logs show parsing steps

**Total setup time: ~20 minutes**

## Key Differences from Before

| Aspect | Before | Now |
|--------|--------|-----|
| **Memory limit** | 512MB (entire API) | 1-2GB per worker |
| **Processing** | Dies on heavy imports | Can fully complete |
| **Scalability** | One web service only | Multiple workers possible |
| **Queue** | Implicit (FastAPI) | Explicit (Redis) |
| **Cost** | Free web tier only | ~$7/month for worker |

## What Doesn't Change

- ✅ Frontend (Vercel) - exactly the same
- ✅ Database (Render Postgres) - same connection string
- ✅ S3 uploads (AWS) - same bucket
- ✅ Vector storage (Pinecone) - same index
- ✅ LLM (HuggingFace) - same API
- ✅ API endpoints - same URLs/responses
- ✅ Local development - BackgroundTasks still work

## Testing Locally (Optional)

To test the queue architecture before deploying:

```bash
# Terminal 1: Redis
docker run -d -p 6379:6379 redis

# Terminal 2: Worker
REDIS_URL=redis://localhost:6379 python -m app.worker

# Terminal 3: API
REDIS_URL=redis://localhost:6379 uvicorn app.api.main:app --reload

# Terminal 4: Upload
curl -X POST http://localhost:8080/projects/1/files ...
```

You'll see tasks appear in the Redis queue and the worker processing them.

## Troubleshooting Checklist

If uploads still get stuck:

- [ ] REDIS_URL set on both web service and worker?
- [ ] Upstash database active and in same region as Render?
- [ ] Worker service actually running (check logs)?
- [ ] Worker logs show "Ready to process tasks"?
- [ ] Check for "Out of memory" in worker logs (upgrade RAM)
- [ ] Check for connection errors (verify REDIS_URL format)

See `DEPLOYMENT_WORKER.md` for detailed troubleshooting.

## Next Steps

1. **Follow `DEPLOYMENT_WORKER.md`** step-by-step
2. **Create Upstash database** (takes 2 minutes)
3. **Update Render web service** with REDIS_URL
4. **Create Render worker service**
5. **Test with small PDF**
6. **Monitor logs** to verify pipeline completion

Once working, you can:
- Upload larger PDFs (previously impossible)
- Add more workers for higher throughput
- Monitor Pinecone for embedded chunks
- Implement project-level insights extraction

Good luck! Let me know if you hit any issues during deployment.
