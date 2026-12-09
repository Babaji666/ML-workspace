# LLM Laboratory development candidate

The dashboard provides prompt configuration, an advisory pattern inspector,
streaming output, experiment history, two-run comparison and reference-answer
evaluation. Generation is gated until the installed Ollama executable and at
least one complete model pass offline and context-fit qualification. An empty
allowlist keeps the current candidate disabled. No automatic model installation
or downloads are part of the workflow.

## Evidence and limits

- Schema 5 stores an actual CSV prompt dataset linked to the experiment run.
  Exact system prompts, inputs, references, order and whitespace remain in the
  snapshot. Only system and input text go to the runtime.
- The language-generation artifact keeps case status, output, expected prompt
  digest, model and runtime observations, sent options and measurements. The
  recorded options are what ML Workspace sent. They do not imply the runtime
  independently attested every setting or model byte. A seed records a replay
  input and does not establish deterministic output.
- Exact matching compares text verbatim. Normalized matching applies Unicode
  NFC, case folding and whitespace collapse. The denominator distinguishes
  requested references from cases actually evaluated. Matching does not measure
  factual accuracy or general answer quality.
- First-text latency is based on the first observed nonempty text frame.
  Throughput uses the runtime's output-token count and generation duration.
  Missing observations stay unavailable.
- One generation or Studio training job may hold the shared admission slot, with
  no wait queue. A generation is limited to 25 cases, 180 seconds total,
  30-second runtime read inactivity, 16 KiB per prompt pair, 4,096 context tokens,
  1,024 output tokens, 64 KiB per runtime frame and bounded 1 MiB stream and
  request bodies. A named Windows Job Object bounds the dedicated tree to eight
  processes and 12 GiB of host commit. This is a provisional CPU-memory boundary,
  not a GPU memory cap.
- The runtime listens on 127.0.0.1:11439, disables cloud access and pruning in
  its own process environment, declines redirects and uses temporary settings.
  The app verifies listener executable and Job Object membership before use.
  Browser disconnect detaches the observer. Explicit cancellation targets the
  owned job, and an unconfirmed exit retains the durable shared reservation.
- The inspector matches a small set of local text patterns. Its findings are
  advisory and can include misses or false positives. Generated content is
  plain text and has no tool permissions. Stage 10 can reuse the inspector and
  evidence identities, with authorization kept separate from detection.

## Network-isolated Windows qualification

The preflight found Ollama 0.40.13 and three installed manifests in the configured
model root. All three lacked their main model blob. Restore a complete existing
DeepSeek Coder 6.7B model from an offline backup or point the test process to an
existing complete offline copy using the Ollama model-directory setting. The
script does not install models or write an activation profile.

From this checkout in an ordinary PowerShell, verify the dedicated executable,
listener and process-tree exit without generating text.

```powershell
.\.stage7-venv\Scripts\python.exe -I scripts\qualify_lab_ollama.py
```

For synthetic generation, use a disposable Windows session or disconnect its
external network links manually. Keep the session isolated until the probe
exits. Do not run it against ports 8000 or 8010. These commands inspect adapters
and default routes without changing them.

```powershell
Get-NetAdapter -Physical | Select-Object Name, Status
Get-NetRoute | Where-Object DestinationPrefix -in '0.0.0.0/0','::/0'
.\.stage7-venv\Scripts\python.exe -I scripts\qualify_lab_ollama.py --offline
```

Retain the actual output and confirm model/runtime provenance, context boundaries
including template and reserved output, deadlines, cancellation, crash recovery and
resource usage before adding any model to the allowlist. The offline probe only
establishes behavior in that isolated session. Production network isolation
requires its own enforced boundary and evidence.
