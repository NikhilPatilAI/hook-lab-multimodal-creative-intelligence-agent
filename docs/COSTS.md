# What Hook Lab costs to run

Generated numbers live in [`evals/results/costs.md`](../evals/results/costs.md) (and `costs.json`), written by `uv run python ml/eval/costs.py`. Prices are Azure list prices for Central India from the public Azure Retail Prices API, read 2026-12-12. This is an estimate of list prices, not a bill: Azure credits, GST and discounts are not applied, and nothing has been deployed yet, so no real invoice backs it.

## Monthly cost on Azure Container Apps (the Bicep in `infra/azure/`)

| Monthly, INR | 100 analyses | 1,000 analyses | 10,000 analyses |
|---|---|---|---|
| Container Apps (web, API, worker, MCP) | 0 | 4,238 | 27,325 |
| Postgres Flexible Server | 2,051 | 2,051 | 7,036 |
| Container Registry Basic | 471 | 471 | 471 |
| Azure Files (videos, models) | 22 | 98 | 850 |
| Log Analytics | 0 | 0 | 1,645 |
| Key Vault | 14 | 14 | 14 |
| Networking (load balancer, public IP), worst case | 2,035 | 2,035 | 2,035 |
| **Total** | **4,593** | **8,906** | **39,376** |
| Per analysis | 45.93 | 8.91 | 3.94 |

## Single VM with Docker Compose (the cheap option)

`make demo` on one VM runs the whole product: Postgres, API, worker, MCP server and web app. It was measured end to end on a Standard_D4s_v5 (4 vCPU, 16 GB) on 2026-12-11 (`evals/results/make_demo.json`): 552 s from a fresh machine, no restarts, no out of memory kills.

* Standard_D4s_v5 with a 32 GB Standard SSD: INR 13,946 a month, always on.
* Standard_B4ms (burstable, same memory): INR 12,386 a month. Not measured.

One worker handles an analysis in about 33 s on that VM, so it has room for far more than 10,000 analyses a month, if they do not all arrive at once.

## What this means

* **Under about 1,000 analyses a month, Container Apps is cheaper**, because the apps scale to zero and Azure's monthly free grant (180,000 vCPU seconds, 360,000 GiB seconds, 2 million requests per subscription) covers most of the compute. The fixed floor is the database (about INR 2,050) and the registry (about INR 470).
* **At 10,000 a month the single VM wins** (about INR 13,900 against 39,400), because always-on replicas are billed per second while one VM is a flat price. The trade: the VM has no automatic scaling, no managed database backups and one machine to patch. Moving the database to Flexible Server and keeping the apps on the VM is the middle path.
* **The LLM is the cost that can run away.** In DEMO_MODE it is zero. With keys, every agent run is capped at Rs 5 (`HOOKLAB_AGENT_RUN_BUDGET_INR`) and every workspace at Rs 500 a month (`HOOKLAB_WORKSPACE_MONTHLY_BUDGET_INR`), so the worst case is bounded by configuration. The average live cost per run is TBD until real usage exists.
* **Tier 2 is not in these numbers.** It needs a GPU to serve at a usable speed (ADR 0016); a serverless T4 on Container Apps lists at INR 0.0095 per second, about INR 34 per GPU hour, and is only worth it if `evals/results/tier2.md` shows a real gain.

## Assumptions behind the table

Measured: a 33 s analysis on 4 vCPUs (`make_demo.json`), a 34 s model load (`perception_timings.md`), a 2.4 GB worker peak (`worker_memory.json`). Assumed, and named in `ml/eval/costs.py` so they can be changed and rerun:

* the worker runs at 2 vCPU and 4 GiB, and an analysis takes twice as long as on 4 vCPUs (66 s);
* at 100 and 1,000 a month every analysis wakes the worker from zero (model load plus the 300 s cooldown), the worst case;
* the web app and API stay up 10 minutes per analysis; at 10,000 a month every app keeps one replica all month and Postgres moves to B2s;
* 30 MB per upload kept 30 days, 200 requests and 1 MB of logs per analysis;
* the load balancer and public IP a custom virtual network can bring are counted in full.
