# ReplicaLab — Distributed Database Replication and Consensus Protocol Simulator

> **Standalone refactored edition:** Shared files required by this project are bundled locally. Original tests have been consolidated into reusable assertions and scenario manifests. This is an expansion checkpoint, not a 5,000 application LOC release.

Project 9 in the software simulation series. An offline, deterministic web application for experimenting with replica consistency, leader failover, quorum availability and simplified consensus rounds.

## Problem statement

Distributed databases must coordinate updates across multiple replicas while tolerating node crashes and network partitions. Replication lag, unavailable leaders and conflicting versions can produce stale reads, data loss or rejected requests. Understanding the trade-offs between availability and consistency requires observing the same workload under multiple replication policies.

## Background

Leader-based replication coordinates writes through a primary node. Asynchronous acknowledgement reduces the write acknowledgement threshold but can expose acknowledged writes to loss before replication. Quorum protocols use read and write replica counts to determine request eligibility. Majority consensus uses intersecting majorities to preserve committed state across leadership changes. ReplicaLab models these properties as explicit deterministic events rather than executing actual network protocols.

## Features

- Configurable cluster sizes (3–9 replicas), key count, seeded workload, operation mix and repair interval.
- Leader-based asynchronous, majority and all-replica acknowledgement policies.
- Quorum-based replication with weak, balanced, strong and custom R/W settings.
- Simplified Raft-inspired majority election and atomic commit rounds; all-node commit as a comparison policy.
- Healthy, node crash, partition and random fault scenarios with recovery.
- Replica topology, online state, leader, term, network components, per-key versions and log lengths.
- Read repair, periodic reconciliation, stale reads, blocked operations and replication divergence.
- Acknowledged-write loss detection for asynchronous leader replication.
- Step-by-step playback, charts, side-by-side policy comparisons and downloadable JSON/CSV event traces.
- SQLite-backed local experiment history.

## Run on Windows

Extract the ZIP. Open PowerShell in the extracted project folder (the folder containing app.py), then execute:

```powershell
python app.py
```

Open http://127.0.0.1:8000 in the browser. Keep the terminal running. Stop with Ctrl+C. Python 3.10+ is recommended; no additional packages, API keys or internet access are required. The application creates experiments.sqlite3 automatically.

## Example demonstrations

1. Open Leader replication, load the failure example and run. Inspect the partition at approximately one quarter of the run and the recovery at three quarters. Compare asynchronous and synchronous acknowledgement policies.
2. Open Quorum consistency. Compare weak R=1/W=1 against majority quorums under a partition. The model shows weak reads that return an older version and strong overlap that avoids stale reads under the assumptions below.
3. Open Consensus rounds. Run a majority commit experiment under a partition. Inspect the term, leader and committed count. Compare the stricter all-node policy to see additional blocked writes.
4. Use saved experiments to reopen or delete earlier runs, or export event trace files.

## Architecture

- static/index.html, static/style.css, static/app.js — responsive browser dashboard.
- engine.py — deterministic workload, network components, node state, replication, election and quorum operations.
- app.py — local HTTP API, bounded JSON request processing and SQLite persistence.
- tests/ — handwritten API and behavior tests plus generated workload regressions.
- tools/generate_benchmarks.py — reproducible test case generation.

API endpoints:
- GET / — dashboard
- POST /api/run — execute and save a simulation
- POST /api/compare — run all policies for the selected mode and same workload
- GET /api/history — list recent session-owned runs
- GET /api/history/{id} — retrieve a session-owned run
- DELETE /api/history/{id} — remove a session-owned run

## Model assumptions

- A round is one sequential client operation with atomic message exchanges; versions are globally ordered operation counters, not real wall-clock timestamps.
- Network components are fully connected within the same group; there are no delayed packets, partial acknowledgements or Byzantine actors.
- All leader policies require a majority component to serve, even asynchronous acknowledgement. Asynchronous writes are initially leader-only and can disappear from the current leader log during failover; the loss metric measures acknowledged versions absent from that log. It is not a durable-loss oracle.
- Synchronous leader operations copy the log to reachable followers. A committed consensus entry is appended atomically to a majority (or all replicas in the stricter comparison). The leader election selects the most up-to-date candidate in a majority component.
- Quorum writes are atomic, rejected operations have no partial writes, and periodic reconciliation uses latest-version-wins per key. Overlapping quorums avoid stale reads under those assumptions; this does not prove linearizability for arbitrary real distributed protocols.
- The consensus model is Raft-inspired, not a complete implementation of Raft, Paxos or a networked production database. No real RPCs, durable per-node WALs, election timing, joint membership changes or uncommitted log suffix negotiation are modeled.

## Limitations and mitigation

| Limitation | Mitigation / future extension |
| --- | --- |
| Discrete simulated rounds do not model network latency or concurrency. | Add an event queue and delayed messages, then compare against real integration tests. |
| Simplified quorum versioning cannot represent all concurrent-write conflicts. | Extend with vector clocks and sibling resolution or transactional conflict handling. |
| Consensus rounds are atomic abstractions. | Implement and formally verify voting, persistent log replication and recovery before using any real protocol. |
| SQLite only stores experiment results. | Use actual database nodes for production replication, not this simulator. |
| Session token isolation is not multi-user authentication. | Keep loopback binding; add authentication, HTTPS and quotas before any network deployment. |
| Browser visual rendering is not certified by backend tests. | Run the dashboard in a target browser and inspect its desktop/mobile layout. |

## Verification

```powershell
python -m unittest discover -s tests
```

Verify the compact executable workload grid:

```powershell
python tools/generate_benchmarks.py
```

The grid exercises distinct policies, replica counts, failure scenarios, random seeds, repair intervals and write percentages. Assertions check operation accounting, acknowledgement thresholds, per-replica state, quorum overlap and committed log prefixes. Repeated generated test code is now consolidated into reusable templates plus case data. See LOC_REPORT.json and TEST_REPORT.txt.

Security measures include loopback binding, host/origin validation, bounded JSON payloads, parameterized SQLite queries, anonymous session ownership, and content-security headers. This is not a production security audit.

## Publish to GitHub

Create an empty repository called Distributed-Consensus-Studio.

```powershell
git init
git add .
git commit -m "Add distributed replication and consensus simulator"
git branch -M main
git remote add origin https://github.com/somasundartadepalli60-pixel/Distributed-Consensus-Studio.git
git push -u origin main
```

If the remote already contains commits, integrate them safely before pushing.


## Standalone run
Run `python app.py` from this folder, then open http://127.0.0.1:8000. Run `python -m unittest discover -s tests` to verify the original regression suite.


## Experiment study workbench

Use the new **Study workbench** link on the existing dashboard, or visit
http://127.0.0.1:8000/study after running `python app.py`. The original
simulators, public endpoints and regression scenarios remain in place.

- Select a domain-specific simulation mode and load its working example.
- Edit baseline JSON or add factor levels via JSON Pointer paths.
- Use full-factorial or one-factor-at-a-time studies, with at most 48 runs.
- Evaluate objective thresholds for each run; inspect means, standard
  deviations and approximate intervals by variant and factor.
- Save versioned plans and reports in a separate SQLite file
  (`studies.sqlite3`), run saved plans, write notes and compare reports.
- Replay a run and inspect its original engine output, numeric trace metrics,
  event counts and checksum; export the plan or report as JSON or run data as CSV.
- Assess selected regression objectives against recorded metrics without rerunning.

This study layer is shared intentionally by the eight simulator projects.
Each standalone archive has exactly one copy and its own domain adapter.
The new module uses the standard library. The local session-cookie model
is not user authentication; keep the server bound to loopback. Approximate
intervals and matched-run comparisons are descriptive, not statistical proof.
Tests check the APIs and script syntax, not visual browser rendering or
production security.

The actual physical application LOC, file counts, normalized LOC and exact
six-line duplication measurement are in LOC_REPORT.json. The 5,000-line
target is not yet achieved; no filler or generated scenario data are counted
as application source.
