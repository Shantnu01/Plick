import redis
import streamlit as st
from rq import Queue, Worker
from rq.job import Job

from utils.rate_limit import get_redis_url


@st.cache_resource
def get_queue():
    url = get_redis_url()
    if not url:
        return None
    conn = redis.from_url(url)
    return Queue("ai_jobs", connection=conn)


def enqueue_job(func, *args):
    q = get_queue()
    if not q:
        return None
    try:
        # if no rq worker is online (e.g. Streamlit Cloud), fall back to direct execution
        if Worker.count(queue=q) == 0:
            return None
        job = q.enqueue(func, *args, result_ttl=300)
        return job.id
    except Exception as e:
        print(f"Queue error: {e}")
        return None


def get_job_status(job_id):
    q = get_queue()
    if not q:
        return "failed", None
    job = Job.fetch(job_id, connection=q.connection)
    if job.is_finished:
        return "done", job.result
    if job.is_failed:
        return "failed", None
    return "running", None
