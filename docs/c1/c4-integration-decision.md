# C4 feasibility and product integration decision — 2026-12-13

**Recommendation C for owner review.** Keep production semantic execution
gated. A model-free integration can expose the C3 evidence and decision
contracts in Workspace Intelligence on ordinary Windows installations.

## Verified host and containment findings

The read-only inventory found Windows 11 Home Single Language, build 26300,
16 logical cores and 23.29 GiB RAM. A hypervisor is present. WSL and Virtual
Machine Platform report installed, `vmcompute` and `WslService` were
running, and the current user has two WSL registration-key children.
The terminal was non-elevated. `Get-VM` and `vmms` were absent. The
virtualization inventory namespace returned `0x8004100e`. The Hyper-V
role and Windows Sandbox were absent from the optional-feature results.
Microsoft excludes Windows Home from both products.
[Hyper-V editions](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/get-started/Install-Hyper-V) · [Windows Sandbox editions](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox)

Docker Desktop and its CLI were present. The service was stopped, with
zero matching runtime processes and zero standard Docker engine pipes.
No preprovisioned ML Workspace embedding guest or broker was identified
in the inspected inventory and qualification records. WSL's documented
defaults include networking and host-drive integration. The assessment
did not enter or inspect the owner's WSL distributions. No worker probe
was launched. [WSL networking and resolver behavior](https://learn.microsoft.com/en-us/windows/wsl/networking) · [WSL drive settings](https://learn.microsoft.com/en-us/windows/wsl/wsl-config#automount-settings)

| Requirement | Verified evidence and remaining prerequisite |
| --- | --- |
| Least privilege, workspace and credentials | The earlier Job Object worker read an out-of-scope synthetic file. Filesystem and credential isolation remain unqualified. A future boundary must expose only immutable model/runtime inputs and bounded scratch, with no workspace mounts, credential stores, host token inheritance, clipboard or host-execution integrations. No credentials were inspected. |
| Native outbound, descendants and brokers | The existing supervisor does not establish native IPv4, IPv6 or resolver denial. The C1 Python socket guard is advisory for native code. A provisioned guest would need an independently verified no-NIC boundary and no network or resolver proxy for guest descendants or brokers. |
| Authenticated IPC and typed bounds | C2 has bounded text, exact embedding response IDs and FP32 validation in-process. A qualified guest transport is unavailable. A hypothetical guest would need one authenticated, authorized broker, bounded frames and deadlines, and no arbitrary path, URL or execution operation. Preserve the 128-token input limit and qualified batching. |
| Memory, startup and inference | Matched C1 FP32 used 322.2–322.5 MiB attributable private commit, 252–413 ms encoder startup and 28.3–47.6 ms warm probe-query p95. The C2 primary replay used 270.52 MiB and 195.3 ms warm p95. These are host-process measurements. Subtracting 322.5 MiB from the 768 MiB cap leaves an illustrative 445.5 MiB for all other costs. Actual guest startup, inference, IPC and combined peak are unmeasured. A future measurement must include guest allocation, hypervisor, broker, buffers, index and recovery cost without double-counting guest-backed host memory. |
| Cancellation, supervisor crash and admission | The disposable Job Object reached zero active processes in 0.66 ms on cancellation and verified worker cleanup in 28.45 ms after supervisor crash. Guest exit, broker-loss recovery, durable reservation and bidirectional Studio admission remain unqualified. A single shared admission authority must hold capacity until owned execution has terminated, including after a crash. |

Hyper-V sockets offer a non-IP transport, with host service registration
and separate peer authorization still required. The current host lacks
the provisioned guest prerequisite. Making that infrastructure a product
requirement would exclude the current Windows Home installation. No system
or network configuration changes were performed.
[Hyper-V socket requirements](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/make-integration-service) · [Job Object controls](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) · [C1 measured resources](supplement-resource-results.md) · [C2 primary results](c2-results.md)

Keep the 768 MiB attributable memory ceiling, 512 MiB sidecar ceiling,
one worker, two encoder threads, 750 ms warm and 2 s valid-index cold
p95, and 15 s for the primary 100-change workload. Guest enablement
remains outside the recommended C4 package.

## Smallest safe product integration

1. Add one bounded, versioned, read-only evidence-packet operation
   within the existing local Intelligence API. Reuse the request guards,
   structured service, app-scoped lexical index and C3 revision watcher.
   Offer deterministic structured and lexical lanes with exact scopes
   and leave the existing query and search responses intact. Preserve
   lexical pause during Studio work and distinguish busy, unavailable,
   stale and no-match outcomes.
2. Reuse the current page and source-inspection pattern. Give supported
   facts and explanations a clear home, with ranked evidence, refused
   conclusions and missing sources shown alongside them. Preserve partial
   support for compound requests. When an entity is ambiguous, show
   authorized alternatives and require an exact selection. Show
   abstention reasons in plain language and render excerpts as text.
3. Expose verified membership for navigation. Scientific relationships
   and explanations require a matching authorized record and validator.
   Reuse the citation opener through an allowlisted adapter for internal
   scientific citations. Recheck authorization and revisions at open,
   and withhold derived findings when constituent access is uncertain.
4. Keep local traces opt-in and default-off. A later explicit export can
   reuse the bounded 48 KiB receipt with no raw query or excerpt text.
   Source identifiers remain in the trace. Keep export local and expose
   replay only with existing build, configuration and revision guards.

Qualify this as one focused package after approval. Require exact
structured output, zero unauthorized or stale citations, correct
clarification and abstention, independent explanation checks and
responsive keyboard-accessible results in both themes. Freeze a matched
baseline before edits. Preserve 50 ms orchestration p95, four Explorer
queries, zero Registry listing blob reads and 120 KiB startup gzip.
Measure scientific reopening and response overhead separately. The
15 ms Registry target and scientific-path p95 remain open. This package
adds bounded SQLite and evidence verification work with no guest or
encoder cost.

The owner endpoint stayed at verified `0101612`, schema 5. Its capability
record reported structured and lexical available and semantic and
generated false. Stage 9 stays gated. This assessment changed no
dashboard, owner data, runtime policy or dependency.
