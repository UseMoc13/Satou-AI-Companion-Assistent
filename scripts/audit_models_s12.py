"""Run explicitly: python -m scripts.audit_models_s12 [--json].
No model load, generation, embeddings, web/cloud, or configuration writes.
"""
import argparse
import json
from satou.core.model_inventory import (
    LocalInventoryClient, InventoryError, audit_inventory, configured_roles,
)


def mib(value):
    return "unknown" if value is None else f"{value / 1048576:.1f} MiB"


def main():
    parser = argparse.ArgumentParser(description="S12-A local Ollama model inventory")
    parser.add_argument("--json", action="store_true", help="Print sanitized JSON to stdout")
    args = parser.parse_args()
    try:
        from satou.settings import Settings
        settings = Settings()
        report = audit_inventory(LocalInventoryClient(settings.ollama_url),
                                 configured_roles(settings))
    except InventoryError as exc:
        print("Inventory unavailable:", str(exc))
        return 1
    except (ValueError, TypeError):
        print("Inventory unavailable: invalid_settings")
        return 1
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=True))
        return 0
    print("Satou S12-A | read-only local model inventory")
    for row in report["roles"]:
        caps = row.get("capabilities")
        cap_text = "unknown" if caps is None else ", ".join(caps) or "none reported"
        match = row.get("capability_match")
        print(f"{row['role']}: {row['model']} | {row['status']} | "
              f"capabilities={cap_text} | role match={match}")
        print(f"  disk={mib(row.get('disk_bytes'))} | resident={row.get('loaded')} "
              f"| loaded={mib(row.get('loaded_bytes'))} | VRAM={mib(row.get('vram_bytes'))}")
    print("Resident models (including models outside Satou configuration):")
    if report["resident_models"] is None:
        print("  unknown; /api/ps unavailable")
    else:
        for row in report["resident_models"]:
            print(f"  {row['model']}: loaded={mib(row['loaded_bytes'])}, VRAM={mib(row['vram_bytes'])}")
        if not report["resident_models"]:
            print("  none reported")
    print("Disk size is not required VRAM. Role match is metadata, not quality validation.")
    print("No model or routing settings were changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
