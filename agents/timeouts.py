"""
Shared timeout wrapper for every blocking step in the pipeline: the raw
file-parsing step (pdfplumber/pandas) and each agent's Gemini call.

ponytail: this is a soft timeout — future.result(timeout=...) gives up
waiting on the calling side, but Python can't force-kill a thread, so a
truly hung worker keeps running in the background. Fine for a self-hosted
demo; upgrade to a ProcessPoolExecutor (which CAN be killed) if a genuinely
adversarial file starts leaking hung threads in practice.
"""
import concurrent.futures
import os

PARSE_TIMEOUT_SECONDS = float(os.environ.get("PARSE_TIMEOUT_SECONDS", "15"))
AGENT_TIMEOUT_SECONDS = float(os.environ.get("AGENT_TIMEOUT_SECONDS", "45"))
# Analyst Manager waits on both extractor threads, each of which is already
# bounded by its own parse + agent timeout internally — give it enough
# headroom to not fire before its children's own timeouts would.
ORCHESTRATOR_TIMEOUT_SECONDS = PARSE_TIMEOUT_SECONDS + AGENT_TIMEOUT_SECONDS + 10


class StageTimeoutError(Exception):
    """Raised when a pipeline stage (parse step or agent call) exceeds its time budget."""


def run_with_timeout(fn, *args, timeout: float, label: str = "operation", **kwargs):
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(fn, *args, **kwargs)
        try:
            return future.result(timeout=timeout)
        except concurrent.futures.TimeoutError:
            raise StageTimeoutError(f"{label} timed out after {timeout}s")
