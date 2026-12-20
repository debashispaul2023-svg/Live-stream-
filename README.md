# Secret Wars Countdown Live Stream (GitHub Actions)

## Repo structure
```
countdown.py
.github/workflows/stream.yml   <- put stream.yml here
```

## Setup (one time)
1. Create a **public** GitHub repo and push these two files (stream.yml goes inside `.github/workflows/`).
2. YouTube Studio > Create > Go Live > Stream. Copy the **Stream key**.
3. GitHub repo > Settings > Secrets and variables > Actions > New repository secret
   - Name: `YOUTUBE_STREAM_KEY`
   - Value: your stream key
4. GitHub repo > Settings > Actions > General > Workflow permissions > select **Read and write permissions**.
5. Actions tab > **Countdown Live Stream** > Run workflow.
6. Check YouTube Studio: the stream should show as live after about a minute. Press **Go Live** there if needed.

## Notes
- Each run lasts about 5h50m, then the next queued run takes over. Expect a short gap of a few seconds to a minute.
- Use a stream key set to "reusable" in YouTube so the key stays the same.
- To change the date, edit `TARGET` at the top of `countdown.py`.
- Never paste the stream key into the code or the repo.
