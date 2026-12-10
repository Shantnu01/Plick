import time
import redis
import streamlit as st


# build rediss:// url from REDIS_URL or Upstash REST secrets (used in rate_limit.py, queue.py)
def get_redis_url():
    if st.secrets.get("REDIS_URL"):
        return st.secrets["REDIS_URL"]
    host = st.secrets.get("UPSTASH_REDIS_REST_URL", "").replace("https://", "").replace("http://", "").strip("/")
    token = st.secrets.get("UPSTASH_REDIS_REST_TOKEN", "")
    return f"rediss://default:{token}@{host}:6379" if host and token else None


@st.cache_resource
def get_redis():
    url = get_redis_url()
    return redis.from_url(url, decode_responses=True) if url else None


# sliding window limiter using a Redis sorted set (used in login.py, screens)
def allow_request(key, limit=5, window_sec=60):
    r = get_redis()
    if not r:
        return True  # skip if REDIS_URL isn't set

    try:
        now = time.time()
        pipe = r.pipeline()
        pipe.zremrangebyscore(key, 0, now - window_sec)  # 1. drop timestamps older than 60s
        pipe.zcard(key)                                  # 2. count attempts in last 60s
        pipe.zadd(key, {f"{now}": now})                  # 3. add current attempt
        pipe.expire(key, window_sec)                     # 4. auto-delete key after 60s idle
        _, count, _, _ = pipe.execute()
        return count < limit
    except Exception as e:
        print(f"Rate limit error: {e}")
        return True  # fail-open so a Redis blip doesn't lock everyone out