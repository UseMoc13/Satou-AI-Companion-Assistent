"""S12-B local diagnostics; stdout only, no settings changes."""
import argparse
import json
from satou.core.model_inventory import LocalInventoryClient, InventoryError
from satou.core.resource_diagnostics import collect, summarize, MIB


def fmt(value, scale=1):
    return "unknown" if value is None else f"{value / scale:.1f}"


def main():
    parser = argparse.ArgumentParser(description="S12-B hardware resource diagnostic")
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--interval", type=int, default=2)
    parser.add_argument("--label", choices=["cold", "warm-idle", "active", "headless", "balanced", "eco", "static"], default="warm-idle")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    client = None
    try:
        from satou.settings import Settings
        client = LocalInventoryClient(Settings().ollama_url)
    except (InventoryError, ValueError, TypeError):
        pass
    try:
        samples = collect(client, args.samples, args.interval)
    except ValueError:
        parser.error("samples 1-30, interval 1-10 seconds, product <=120")
    summary = summarize(samples)
    report = {"label": args.label, "requested_interval_seconds": args.interval,
              "samples": samples, "summary": summary}
    if args.json:
        print(json.dumps(report, ensure_ascii=True, indent=2))
        return 0
    print(f"Satou S12-B | {args.label} | {len(samples)} snapshots")
    last = samples[-1]
    print("Logical CPUs:", last["logical_cpus"])
    ram = last["ram"]
    if ram:
        print(f"Physical RAM: total={fmt(ram['total_bytes'], MIB)} MiB | "
              f"available={fmt(ram['available_bytes'], MIB)} MiB")
    else:
        print("Physical RAM: unknown")
    for gpu in last["nvidia"] or []:
        print(f"GPU {gpu['index']} {gpu['name']}: total={fmt(gpu['total_mib'])} MiB | "
              f"used={fmt(gpu['used_mib'])} MiB | free={fmt(gpu['free_mib'])} MiB")
    print("NVIDIA probe:", last.get("nvidia_status", "unknown"))
    if last["nvidia"] is None:
        print("NVIDIA device metrics: unknown")
    statuses = {}
    for sample in samples:
        status = sample.get("nvidia_status", "unknown")
        statuses[status] = statuses.get(status, 0) + 1
    print("NVIDIA probe samples:", ", ".join(f"{k}={v}" for k, v in sorted(statuses.items())))
    if last["ollama"] is None:
        print("Ollama residency: unknown")
    else:
        print("Ollama resident models:")
        for model in last["ollama"]["models"]:
            print(f"  {model['model']} loaded={fmt(model['loaded_bytes'], MIB)} MiB "
                  f"VRAM={fmt(model['vram_bytes'], MIB)} MiB")
        if not last["ollama"]["models"]:
            print("  none reported")
    def show(label, row, scale=1):
        print(f"{label}: min={fmt(row['min'], scale)} median={fmt(row['median'], scale)} "
              f"max={fmt(row['max'], scale)} | valid={row['valid_samples']}/{row['total_samples']}")
    show("Available RAM (MiB)", summary["ram_available_bytes"], MIB)
    show("Ollama reported VRAM (MiB)", summary["ollama_reported_vram_bytes"], MIB)
    for gpu in summary["nvidia"]:
        show(f"GPU {gpu['index']} free VRAM (MiB)", gpu["free_mib"])
        show(f"GPU {gpu['index']} utilization (%)", gpu["utilization_percent"])
    print("NVIDIA metrics are device-wide; Ollama values are model-reported across devices.")
    print("Free VRAM is a snapshot, not a guarantee of new model capacity.")
    print("No model loaded, unloaded or switched; no automatic routing changes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
