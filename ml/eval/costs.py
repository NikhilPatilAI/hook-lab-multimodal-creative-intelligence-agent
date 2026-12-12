"""Monthly Azure cost of Hook Lab at 100, 1,000 and 10,000 analyses (docs/COSTS.md).

Prices are Azure retail list prices for Central India, read from the public Retail Prices API
(https://prices.azure.com/api/retail/prices) on 2026-12-12. Container Apps prices are rounded to
four decimals in INR by that API, so they are taken in USD and converted at the rate the same API
implies (INR 15.4786 / USD 0.1666 for one Basic registry day). Measured inputs come from
evals/results; everything else is an assumption, named in ASSUMPTIONS and printed with the table.
This is an estimate of list prices, not a bill: credits, taxes and discounts are not included.

    uv run python ml/eval/costs.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Final

ROOT: Final = Path(__file__).resolve().parents[2]
OUT: Final = ROOT / "evals" / "results"

USD_INR: Final = 15.4786 / 0.1666
HOURS: Final = 730.0
PRICES: Final[dict[str, float]] = {
    # Azure Container Apps, Consumption plan (USD list price x USD_INR).
    "aca_vcpu_active_s": 0.000024 * USD_INR,
    "aca_vcpu_idle_s": 0.000003 * USD_INR,
    "aca_gib_s": 0.000003 * USD_INR,  # active and idle memory are the same price
    "aca_requests_m": 0.4 * USD_INR,
    # Azure Database for PostgreSQL Flexible Server.
    "pg_b1ms_h": 2.2763,
    "pg_b2s_h": 9.1051,
    "pg_storage_gb_month": 12.171,
    # Container Registry Basic, Azure Files (Files v2, hot LRS), Key Vault, Log Analytics.
    "acr_basic_day": 15.4786,
    "files_hot_gb_month": 2.7873,
    "keyvault_10k_ops": 2.7873,
    "log_gb": 299.1662,
    # Networking a custom virtual network can add (Standard load balancer, one static public IP).
    "lb_standard_h": 2.3227,
    "public_ip_h": 0.4645,
    # Single VM option.
    "vm_d4s_v5_h": 18.7676,
    "vm_b4ms_h": 16.6307,
    "disk_e4_month": 245.2791,
}
FREE: Final = {"vcpu_s": 180_000, "gib_s": 360_000, "requests": 2_000_000, "log_gb": 5.0}

MEASURED: Final = {
    # make_demo.json: the strong_start report on a 4 vCPU D4s_v5, before Tier 1 weights were added
    "analysis_s_4vcpu": 33,
    "model_load_s": 34.25,  # perception_timings.md: one time engine load and warm up
    "worker_peak_mb": 2462,  # worker_memory.json
}
ASSUMPTIONS: Final[dict[str, Any]] = {
    "worker": "2 vCPU, 4 GiB (measured peak 2.4 GB); one analysis takes 66 s, twice the 33 s "
    "measured on 4 vCPUs",
    "worker_wake_s": "every wake loads the models (34 s measured) and stays up for the "
    "300 s scale-down cooldown; at 100 and 1,000 a month every analysis wakes it (worst case)",
    "web_api": "web 0.5 vCPU / 1 GiB and API 1 vCPU / 2 GiB, both kept up 10 minutes per "
    "analysis (upload, wait, read, chat)",
    "busy": "at 10,000 a month web, API and worker keep one replica each all month, active only "
    "while working and at the idle rate otherwise; Postgres moves up to B2s",
    "requests": "200 HTTP requests per analysis (polling, pages, clips)",
    "video_mb": "30 MB average upload, kept 30 days, plus 5 GB of model files on the share",
    "logs": "1 MB of logs per analysis plus 0.5 GB a month of baseline",
    "keyvault": "50,000 secret reads a month",
    "networking": "the virtual network the API needs to trust its proxy subnet may bring a "
    "billed Standard load balancer and public IP; counted in full as a worst case",
    "llm": "0 in DEMO_MODE; with keys each agent run is capped at Rs 5 (agent_run_budget_inr), "
    "measured live average TBD",
}


def _aca(n: int, busy: bool) -> dict[str, float]:
    analysis_s = 2 * MEASURED["analysis_s_4vcpu"]
    month_s = HOURS * 3600
    if busy:
        worker_active = n * analysis_s
        api_active = web_active = n * 600
        active_vcpu = worker_active * 2 + api_active * 1 + web_active * 0.5
        idle_vcpu = (
            (month_s - worker_active) * 2 + (month_s - api_active) + (month_s - web_active) * 0.5
        )
        gib_s = month_s * (4 + 2 + 1)
    else:
        wake_s = analysis_s + MEASURED["model_load_s"] + 300
        active_vcpu = n * (wake_s * 2 + 600 * 1.5)
        idle_vcpu = 0.0
        gib_s = n * (wake_s * 4 + 600 * 3)
    billable_vcpu = max(0.0, active_vcpu + idle_vcpu - FREE["vcpu_s"])
    # The free grant is applied to active seconds first (the higher rate) as a conservative split
    # would; idle seconds are billed at the idle rate.
    active_billed = max(0.0, active_vcpu - FREE["vcpu_s"])
    idle_billed = billable_vcpu - active_billed
    requests = n * 200
    return {
        "vcpu_s": active_vcpu + idle_vcpu,
        "gib_s": gib_s,
        "inr": active_billed * PRICES["aca_vcpu_active_s"]
        + idle_billed * PRICES["aca_vcpu_idle_s"]
        + max(0.0, gib_s - FREE["gib_s"]) * PRICES["aca_gib_s"]
        + max(0, requests - FREE["requests"]) / 1e6 * PRICES["aca_requests_m"],
    }


def scenario(n: int) -> dict[str, Any]:
    busy = n >= 10_000
    aca = _aca(n, busy)
    pg_hour = PRICES["pg_b2s_h"] if busy else PRICES["pg_b1ms_h"]
    storage_gb = n * 0.03 + 5
    log_gb = n * 0.001 + 0.5
    lines = {
        "Container Apps (web, API, worker, MCP)": aca["inr"],
        "Postgres Flexible Server": pg_hour * HOURS + 32 * PRICES["pg_storage_gb_month"],
        "Container Registry Basic": PRICES["acr_basic_day"] * HOURS / 24,
        "Azure Files (videos, models)": storage_gb * PRICES["files_hot_gb_month"],
        "Log Analytics": max(0.0, log_gb - FREE["log_gb"]) * PRICES["log_gb"],
        "Key Vault": 5 * PRICES["keyvault_10k_ops"],
        "Networking (load balancer, public IP), worst case": (
            PRICES["lb_standard_h"] + PRICES["public_ip_h"]
        )
        * HOURS,
    }
    total = sum(lines.values())
    return {
        "analyses": n,
        "lines_inr": {k: round(v) for k, v in lines.items()},
        "total_inr": round(total),
        "per_analysis_inr": round(total / n, 2),
        "container_apps_vcpu_s": round(aca["vcpu_s"]),
        "container_apps_gib_s": round(aca["gib_s"]),
    }


def vm_option() -> dict[str, int]:
    disk = PRICES["disk_e4_month"]
    return {
        "Standard_D4s_v5 (4 vCPU, 16 GB), the size make demo was measured on": round(
            PRICES["vm_d4s_v5_h"] * HOURS + disk
        ),
        "Standard_B4ms (4 vCPU, 16 GB, burstable), not measured": round(
            PRICES["vm_b4ms_h"] * HOURS + disk
        ),
    }


def markdown(rows: list[dict[str, Any]], vm: dict[str, int]) -> str:
    names = list(rows[0]["lines_inr"])
    head = "| Monthly, INR | " + " | ".join(f"{r['analyses']:,} analyses" for r in rows) + " |"
    out = [
        "# Azure cost estimate",
        "",
        "List prices, Central India, Azure Retail Prices API, read 2026-12-12. An estimate, not a "
        "bill: no credits, taxes or discounts. Generated by `ml/eval/costs.py`.",
        "",
        head,
        "|---|" + "---|" * len(rows),
    ]
    for name in names:
        out.append(f"| {name} | " + " | ".join(f"{r['lines_inr'][name]:,}" for r in rows) + " |")
    out.append("| **Total** | " + " | ".join(f"**{r['total_inr']:,}**" for r in rows) + " |")
    out.append("| Per analysis | " + " | ".join(f"{r['per_analysis_inr']:,}" for r in rows) + " |")
    out += ["", "Single VM with Docker Compose (always on, any volume up to its capacity):", ""]
    out += [f"* {k}: INR {v:,} a month" for k, v in vm.items()]
    out += ["", "Measured inputs:", ""]
    out += [f"* {k}: {v}" for k, v in MEASURED.items()]
    out += ["", "Assumptions:", ""]
    out += [f"* {k}: {v}" for k, v in ASSUMPTIONS.items()]
    return "\n".join(out) + "\n"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    rows = [scenario(n) for n in (100, 1_000, 10_000)]
    vm = vm_option()
    OUT.mkdir(parents=True, exist_ok=True)
    payload = {
        "prices_inr": PRICES,
        "usd_inr": USD_INR,
        "free_grants": FREE,
        "measured": MEASURED,
        "assumptions": ASSUMPTIONS,
        "scenarios": rows,
        "vm": vm,
    }
    (OUT / "costs.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    text = markdown(rows, vm)
    (OUT / "costs.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
