from __future__ import annotations

import argparse
import json

from .config import load_config
from .legacy_audit import audit_legacy, write_audit


def main() -> None:
    parser = argparse.ArgumentParser(prog="lddos-research")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate-config")
    validate.add_argument("path")
    audit = commands.add_parser("audit-legacy")
    audit.add_argument("--input", required=True)
    audit.add_argument("--output", required=True)
    train = commands.add_parser("train")
    train.add_argument("--config", required=True)
    train.add_argument("--data", required=True, nargs="+")
    train.add_argument("--output", required=True)
    train.add_argument("--epochs", type=int, default=100)
    finalize = commands.add_parser("finalize-run")
    finalize.add_argument("--run-dir", required=True)
    finalize.add_argument("--accepted-dir", required=True)
    finalize.add_argument("--quarantine-dir", required=True)
    args = parser.parse_args()

    if args.command == "validate-config":
        config = load_config(args.path)
        print(json.dumps({
            "status": "valid",
            "attack_configurations": config.attack_configurations,
            "history_steps": config.history_steps,
            "horizon_steps": config.horizon_steps,
        }, indent=2))
    elif args.command == "audit-legacy":
        report = audit_legacy(args.input)
        write_audit(report, args.output)
        print(json.dumps(report["aggregate"], indent=2))
    elif args.command == "train":
        from .training import train_forecaster

        results = train_forecaster(
            config_path=args.config,
            data_paths=args.data,
            output_dir=args.output,
            epochs=args.epochs,
        )
        print(json.dumps(results["metrics"], indent=2))
    elif args.command == "finalize-run":
        from .run_validation import finalize_run

        report = finalize_run(
            run_dir=args.run_dir,
            accepted_dir=args.accepted_dir,
            quarantine_dir=args.quarantine_dir,
        )
        print(json.dumps(report, indent=2))



if __name__ == "__main__":
    main()

