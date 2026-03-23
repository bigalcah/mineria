import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
import redis.asyncio as aioredis
from collections import defaultdict
import json
import os

app = FastAPI()

# We connect to redis synchronously to check connection but use asyncio for pubsub
r = aioredis.Redis(host="redis", port=6379, decode_responses=True)

word_count = defaultdict(lambda: {"python": 0, "java": 0, "total": 0})
clients = []

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(redis_listener())
    asyncio.create_task(broadcast_loop())

async def redis_listener():
    pubsub = r.pubsub()
    await pubsub.subscribe("words")
    async for message in pubsub.listen():
        if message["type"] == "message":
            data = message["data"]
            if ":" in data:
                lang, word = data.split(":", 1)
                if lang in ["python", "java"]:
                    word_count[word][lang] += 1
                    word_count[word]["total"] += 1
            else:
                # Fallback for old data in redis
                word_count[data]["total"] += 1

async def broadcast_loop():
    while True:
        await asyncio.sleep(1) # Broadcast top words every second to avoid flooding
        if not clients:
            continue
            
        # Top 100 words is enough for the frontend to slice what it needs
        sorted_words = sorted(word_count.items(), key=lambda x: x[1]["total"], reverse=True)[:100]
        # structure: {"get": {"python": 10, "java": 20, "total": 30}, ...}
        payload = json.dumps({k: v for k, v in sorted_words})
        
        dead_clients = []
        for ws in clients:
            try:
                await ws.send_text(payload)
            except:
                dead_clients.append(ws)
                
        for ws in dead_clients:
            if ws in clients:
                clients.remove(ws)

@app.get("/")
async def get_index():
    with open("index.html", "r") as f:
        return HTMLResponse(f.read())

@app.get("/top")
def get_top(n: int = 10):
    sorted_words = sorted(word_count.items(), key=lambda x: x[1]["total"], reverse=True)[:n]
    return {k: v for k, v in sorted_words}

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    if ws not in clients:
        clients.append(ws)
    try:
        while True:
            # Keep connection alive, can accept config like 'N' here if we wanted
            data = await ws.receive_text()
    except WebSocketDisconnect:
        if ws in clients:
            clients.remove(ws)
    except Exception:
        if ws in clients:
            clients.remove(ws)