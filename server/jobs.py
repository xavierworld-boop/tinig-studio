"""One background worker runs AI jobs in order, so the GPU is never asked to do two things at once."""
import queue
import threading
import time
import traceback
import uuid

_jobs: dict[str, dict] = {}
_queue: "queue.Queue[tuple[str, callable, tuple, dict]]" = queue.Queue()


class Cancelled(Exception):
    pass


def friendly_error(e: Exception) -> str:
    """Turn technical errors into a sentence that says what to do."""
    text = f"{e.__class__.__name__}: {e}"
    low = text.lower()
    if isinstance(e, ValueError):
        return str(e)
    if "out of memory" in low or "outofmemory" in low:
        return ("Your graphics card ran out of memory. Close games, video editors and browser tabs with video, "
                "then try again. For long scripts, try the Fast quality setting.")
    if any(k in low for k in ("connection", "timed out", "resolve", "max retries", "offline", "hf_hub", "httperror")):
        return ("Couldn't download the AI model. Check your internet connection and try again. "
                "The download only happens once.")
    if "no space left" in low:
        return "Your disk is full. Free up at least 15 GB and try again."
    if "cuda" in low and ("driver" in low or "no kernel image" in low):
        return ("Your NVIDIA driver is too old for this graphics setup. Update it from nvidia.com, "
                "restart the PC, and try again.")
    return f"Something went wrong: {text[:400]}. If it keeps happening, copy this message and send it to Claude."


class Job:
    def __init__(self, job_id: str):
        self.id = job_id

    def progress(self, message: str, fraction: float | None = None):
        j = _jobs[self.id]
        if j.get("cancel"):
            raise Cancelled()
        j["message"] = message
        if fraction is not None:
            j["progress"] = max(0.0, min(1.0, float(fraction)))


def submit(kind: str, fn, *args, **kwargs) -> dict:
    job_id = uuid.uuid4().hex[:12]
    _jobs[job_id] = {"id": job_id, "kind": kind, "status": "queued", "progress": 0.0,
                     "message": "Waiting for the previous job to finish", "result": None,
                     "error": None, "created": time.time()}
    _queue.put((job_id, fn, args, kwargs))
    return _jobs[job_id]


def get(job_id: str) -> dict | None:
    j = _jobs.get(job_id)
    return {k: v for k, v in j.items() if k != "cancel"} if j else None


def cancel(job_id: str) -> bool:
    j = _jobs.get(job_id)
    if not j:
        return False
    if j["status"] in ("queued", "running"):
        j["cancel"] = True
        j["message"] = "Stopping"
    return True


def _worker():
    while True:
        job_id, fn, args, kwargs = _queue.get()
        j = _jobs[job_id]
        if j.get("cancel"):
            j["status"], j["message"] = "cancelled", "Stopped"
            _queue.task_done()
            continue
        j["status"] = "running"
        j["message"] = "Starting"
        try:
            j["result"] = fn(Job(job_id), *args, **kwargs)
            j["status"] = "done"
            j["progress"] = 1.0
            j["message"] = "Done"
        except Cancelled:
            j["status"], j["message"] = "cancelled", "Stopped"
        except Exception as e:  # report the reason to the page instead of crashing
            if not isinstance(e, ValueError):
                traceback.print_exc()
            j["status"] = "error"
            j["error"] = friendly_error(e)
        finally:
            _queue.task_done()


threading.Thread(target=_worker, daemon=True, name="tinig-worker").start()
