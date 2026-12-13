# The machine every finding's script runs on. Built by the gate from the base branch,
# then run with no network. Versions are pinned so a result means the same thing next year.
FROM python:3.12-slim
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt
