"""Wait for the Nova5 producer only when the native build needs its inputs."""

import json
import os
import subprocess
import time


def producer_ready(jobs):
    # Reusable workflows prefix the job name with their caller and matrix values.
    producers = [j for j in jobs if j["name"].split(" / ")[-1] == "Linux RPC inputs (nova5)"]
    if not producers or (len(producers) == 1 and producers[0]["status"] != "completed"):
        return False
    if len(producers) != 1:
        raise RuntimeError("Multiple Linux RPC input jobs in the current attempt")
    result = producers[0]["conclusion"]
    if result != "success":
        raise RuntimeError(f"Linux RPC input generation ended with {result}")
    return True


def wait(timeout=1800):
    # For a partial rerun, GitHub includes successes carried over from earlier attempts.
    path = (f'repos/{os.environ["GITHUB_REPOSITORY"]}/actions/runs/{os.environ["GITHUB_RUN_ID"]}'
            f'/attempts/{os.environ["GITHUB_RUN_ATTEMPT"]}/jobs?per_page=100')
    deadline = time.monotonic() + timeout
    errors = 0
    while time.monotonic() < deadline:
        try:
            data = subprocess.check_output(["gh", "api", "--paginate", "--slurp", path],
                                           text=True, encoding="utf-8", timeout=30)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            errors += 1
            if errors >= 3:
                raise
        else:
            errors = 0
            if producer_ready(job for page in json.loads(data) for job in page["jobs"]):
                print("Linux RPC inputs ready.")
                return
        print("Waiting for Linux RPC inputs...", flush=True)
        time.sleep(15)
    raise TimeoutError("Timed out waiting for Linux RPC inputs in this run")


if __name__ == "__main__":
    wait()
