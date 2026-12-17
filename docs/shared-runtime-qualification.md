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
