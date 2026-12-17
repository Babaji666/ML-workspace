# Shared runtime qualification decision

Assessment baseline `6bd4aa655d6372a7b1905f3ce67963887438fbc7`.
The owner accepted the 11B fixture-only checkpoint. Its mocked exit and
admission evidence, and its Python/TypeScript golden vectors, remain contract
evidence. This read-only assessment grants no runtime or provisioning authority.

## Decision

Qualify one OS execution boundary and one resource admission authority on an
already provisioned, approved isolated test host. Start with one CPU slot,
one disposable workspace and one runner. Use a no-NIC guest with one bounded
non-IP transport if the selected host can supply it. Independently prove that
the transport cannot relay arbitrary paths, DNS, network requests or host
execution. Reuse the same admission, lifecycle and transport controls when
they remain identical. Keep capability-specific adapters and evidence separate.

Current Studio and Lab claims use reciprocal `BEGIN IMMEDIATE` checks within
one workspace database. Their workspace locks and Windows Job Objects already
provide useful ownership and termination patterns. They do not arbitrate
across workspaces or establish filesystem or network isolation. The earlier
Job Object sentinel read an out-of-scope synthetic file. Reuse the ownership
and failure-injection patterns, not the Job Object as the containment boundary.
Keep the current guards and schema 5. The proposed authority owns its own
private lease record outside the workspace database. Do not implement a
general scheduler, a second artifact store or a public IPC API.

## Host and options

Read-only inspection found Windows 11 Home build 26300, an active hypervisor,
Virtual Machine Platform and `vmcompute`. The Hyper-V management namespace
was unavailable. Docker and WSL CLI binaries were present. Docker's service
was stopped and neither standard engine pipe was present. No already qualified
guest was identified. This inventory did not start or enter any distribution.

| Option | Security and compatibility | Cost and decision |
| --- | --- | --- |
| Existing Job Objects and the offline monitor | Proven narrow process controls. Prior filesystem denial failed. Monitoring does not block native outbound traffic. | Lowest overhead and effort. Reuse for ownership and physical-trial observation only. |
| Existing WSL/Docker tooling | Installed tooling establishes no isolation policy. A candidate would need affirmative evidence against host mounts, credentials, host execution, native egress and resolver/broker paths. | Unmeasured overhead and appreciable configuration and regression work. Skip as the first candidate on the owner host. |
| Windows Sandbox or full Hyper-V on the current host | The installed Home edition lacks supported Windows Sandbox and full Hyper-V role. An active hypervisor alone does not establish a usable VM manager. | No eligible local deployment identified. Avoid an edition upgrade or new hypervisor for this assessment. [Hyper-V requirements](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/get-started/install-hyper-v) · [Windows Sandbox editions](https://learn.microsoft.com/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-overview) |
| Approved existing guest on a separate host | Strongest candidate if there are no host shares, integrations or guest NIC and one scoped local transport. Requires its own profile proof. Windows Lab compatibility must be checked separately. | Medium integration effort and explicit image/patch maintenance. Guest, broker and sidecar overhead are unmeasured. Run an inert resource preflight before choosing it for embeddings. |
| Dedicated physical Windows test host | Best fit for the existing S9-001 physical observer. An isolated lab LAN controls the exercise, while positive OS-bound filesystem and egress enforcement still require separate evidence. | Modest effort if already available. Run the reconnection trial independently on it. A physical host alone supplies no guest or broker proof. |

## Implementation and qualification order

1. **Approve a host and inert-only trial.** Record OS/image digest, local
   principal and actual isolation/IPC topology. Limit the guest to pinned
   inputs and bounded scratch, with no host workspace or secrets. Stage inputs
   by approved digest before execution. The host broker accepts only typed
   operations on scoped IDs, no arbitrary path, URL or process action. Bound
   frame bytes, message count, deadlines and scratch. Reject malformed,
   unauthorized, duplicate, out-of-order and oversized requests without
   allocating work. Use synthetic canaries and controlled endpoints. Require
   zero forbidden filesystem reads/writes, zero successful native IPv4/IPv6
   TCP/UDP or resolver egress through worker, descendants and broker, and
   complete immutable input verification. Count attempts and prove the
   evidence path with a positive control on the isolated test setup.
2. **Approve broker implementation and cross-capability integration.** Use
   an OS-protected single authority with atomic durable lease and fencing.
   Bind ownership to installed runtime, operation, process creation identity
   and guest instance. Reserve before spawn, fence stale completions and hold
   capacity through cancellation and uncertain exit. Verify both directions of
   admission for Studio, Lab, retrieval and LoRA wherever profiles conflict.
   Exercise concurrent starts, replay and altered-plan replay, cancellation,
   timeout, worker crash, broker crash before spawn and after spawn, then host
   restart with an unresolved reservation. Require at most one owner per
   slot, zero early releases, zero successful stale publication, and zero
   remaining owned workers/listeners when release is confirmed. Reuse Studio
   supervisor probes, Lab recovery harness and 11B fixture fault cases. Add
   only the probes for the selected OS boundary and transport.
3. **Keep capability acceptance independent.** S9-001 still requires the
   physical transition after first streamed text on the approved Windows test
   host, saved partial output, guard/observer correlation, tree/listener
   cleanup and 1/3/4-second limits. Retained defaults still fail preflight.
   S9-002 keeps the online allowlist empty until separately approved native
   enforcement, attributable IPv4/IPv6 UDP and brokered DNS controls, plus
   restoration verification. The offline guest is not an online pass.
   AUD-009/semantic retrieval additionally requires exact installed
   runtime/model and immutable corpus provenance, scientific gates and end-to-end
   memory and timing. Keep 768 MiB attributable memory, 512 MiB sidecar, one
   worker/two threads, 750 ms warm p95, 2 s valid-index cold p95 and 15 s for the
   primary 100-change workload. Count guest, broker and transfer cost. If the
   guest cannot meet the memory cap, keep retrieval gated even if the CPU
   LoRA profile is viable.
4. **Approve a CPU reference trial separately.** The shortest governed path
   is host selection and inert proof, then an explicit owner decision on the
   current roadmap order before any early disposable CPU trial. Without an
   amendment, finish the Stage 9 and 10 prerequisites first. With an approved
   amendment specific to disposable CPU qualification, pin the CPU runtime,
   dependency hashes, advisories, license, base/tokenizer digests, synthetic
   split and the small two-step FP32 workload. Freeze enforceable resource
   ceilings and repeatability tolerance before running. Require finite
   supervised loss with correct token denominators, adapter-only trainable
   tensors, verified tensor-only output, owned shutdown, and measured process
   tree commit, scratch and wall time within the approved envelope. Independent
   paired held-out evaluation, installed compatibility and owner activation
   are later gates. QLoRA is outside this path.

Evidence anchors are the [C4 adverse containment evidence](c1/c4-integration-decision.md),
the [Stage 9 owner trial](c1/runtime-qualification-resumption.md), and the
[CPU candidate profile](stage11b-implementation-plan.md). The shared boundary
is a design hypothesis. No platform or capability qualified in this review.

## Assessment self-review

Initial to revised design-evidence scores were architecture 8→9,
compatibility 7→9, security 7→8, reliability 7→8 and reproducibility 8→9.
Weighted score **7.33→8.44/10** on **45/80 applicable weight points**.
The revision separated capability and OS boundary gates, made admission
cross-workspace and restart-safe in the design, and added positive controls
and full overhead accounting. Security and recovery remain below target
because qualifying isolation and exit/recovery evidence do not exist.
Functional behavior, tests and performance were unmeasured. UX and scientific
outcomes were outside this architecture assessment. No score overrides a
mandatory gate.

## Laptop feasibility follow-up — 2026-12-17

Owner accepted assessment a76ea22. Try native Windows first on this laptop.
Keep the guest as fallback. No deployment decision or activation follows from
API availability. Baseline read-only inventory (PowerShell, no guest entry):
Get-CimInstance Win32_OperatingSystem and Win32_Processor showed Home Single
Language build 26300, Ryzen AI 7 350, 16 logical CPUs, 23.29 GiB visible,
10.46 GiB free at one observation. wsl --version and wsl --list --verbose
showed WSL 2.7.11.0, Ubuntu-26.04 and docker-desktop both stopped, version 2.
No user .wslconfig. Docker Desktop file version 4.84.0.234817, CLI 29.6.2,
service stopped, neither standard engine pipe observed. BFE, MpsSvc, HNS
and vmcompute running. CreateAppContainerProfile, UpdateProcThreadAttribute
and CreateJobObjectW exports resolved. Policy, image availability, guest
settings, actual enforcement and incremental CPU/RAM remain unmeasured.

| Candidate | Files, network and host exposure | Termination, cost and fit |
| --- | --- | --- |
| Native [LPAC](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer) plus [Job](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) | Test less-privileged token, no network capabilities or exemptions, disposable package SID, explicit read-only staged runtime and input ACLs, bounded scratch, clean environment and handle allowlist. Audit ambient readable files, registry, credentials, pipes, COM, DNS brokers and child launch. A restricted token alone supplies no egress proof. | Lowest expected fixed overhead, no VM distribution. Medium Windows-specific effort. Verify token and job membership before resume, no breakaway, kill on close and reconcile tree. Prefer for retrieval and CPU LoRA. Native DLL availability and permitted OS reads can disqualify it. |
| [WSL2](https://learn.microsoft.com/en-us/windows/wsl/wsl-config) | A fresh distro would need no DrvFs mounts, interop, agents or GUI bridges, non-root worker and denied remount. Network mode none is VM-wide. Check DNS tunneling and host relays separately. Never reconfigure personal Ubuntu. | Linux runtime port and cgroup teardown proof required. Shared VM memory and global settings disrupt other users of WSL. High maintenance, poor fit for Windows Lab. |
| [Docker Desktop Linux on Home](https://docs.docker.com/desktop/setup/install/windows-install/) | Pinned image, non-root, no capabilities, no privilege gains, read-only root, capped tmpfs, no mounts, devices, daemon socket or secrets. [None networking](https://docs.docker.com/engine/network/drivers/none/) retains loopback. Verify DNS and engine paths. | [CPU/memory limits](https://docs.docker.com/engine/containers/resource_constraints/), PID cap, bounded logs, no restart. Reconcile by immutable container ID after engine loss. VM plus daemon cost, medium-high image maintenance. Second candidate for Linux CPU if separately approved. No Windows worker equivalence. |
| Minimal no-NIC guest | Immutable disk, no shares, clipboard, host agents or credential forwarding. One authenticated non-IP stream. [Hyper-V sockets](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/make-integration-service) require host registration. Deny other services and relays. | Reconcile VM instance and teardown before release. Highest packaging, patching and separate kernel cost. No supported local manager established. Reserve for failed lighter profiles. |

All four need the same host arbitration. Start with one cooperating local
user across workspaces, one protected durable slot, no resident scheduler.
Serialize claim/reconcile under an OS lock, persist generation and workspace,
profile, operation and plan before launch. Lock abandonment never frees a
claim. Fail closed on unreadable state, PID reuse or uncertain ownership.
Per-user scope cannot guarantee machine-wide admission across accounts.
Require a protected machine authority before claiming that guarantee. Enroll
all launch paths before relying on exclusivity. Keep Studio's current local
execution separate. Lab's llm_ollama.py loopback and llm_windows.py listener
checks require a separate profile. Never grant a blanket loopback exemption.

1. Seek one inert-only approval for a temporary LPAC profile, disposable
   ACLs, local synthetic helper and Job, bounded inherited pipes, controlled
   dual-stack and DNS witnesses and cleanup verification. No owner files,
   external destinations, firewall edits, guest startup, dependencies or models.
   First verify LPAC token, permitted read and IPC. Stop on unavailable proof.
   Apply steps 1–2 above to every profile, including native IPv4 and IPv6
   TCP and UDP, direct and brokered DNS, credential and host-launch canaries.
   Require observed positive controls and zero forbidden successes. Missing
   attribution is inconclusive. Reject oversized frames before reading bodies.
   Compare cold and warm idle versus helper tree CPU, commit, scratch and
   elapsed time. Remove profile and scratch and verify no residual grants.
2. Only after evidence review approve durable authority implementation and
   two-workspace crash trials. Preserve steps 3–4 above in full. No CPU
   trial before roadmap clearance and separate runtime approval.

Fixture review at 70a5b61 used PYTHONPATH=src and the existing parent
Python environment because the worktree interpreter lacked pytest.
Run python -m pytest -q tests/finetune. Local .cache/laptop/ contains
baseline (42 passed), red (2 failures), green (44 passed), final (49 passed).
Scoped Ruff checks passed after newline normalization. Initial → revised
self-review for fixture and design only: correctness 7→9 (missing ID could
alias free slot), recovery 7→9 (uncertain exit lost timeout), tests 7→9
(invalid IDs and synchronized four-way race added), architecture 8→9
(separate Lab profile), compatibility 8→9 (verified Home tooling and
listener constraint), documentation 8→9 (reproduction and cleanup criteria).
Weighted 7.33→9.00/10, 60/80 applicable points. No cross-process proof.
Runtime security and performance unmeasured, science and UX out of scope.
No independent verification. Revert the fixture commit to roll back tests
and double together. No production state changed.
