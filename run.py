"""CLI entry point.

  python run.py                  # start a new run (pauses for approval)
  python run.py --resume RUN_ID  # resume a paused run from the SQLite checkpoint
  python run.py --graph          # print the workflow as a Mermaid diagram
"""
from __future__ import annotations

import argparse
import secrets
from datetime import date

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from growth.config import settings
from growth.graph import build_graph


def ask_for_approval(payload: dict) -> dict:
    print("\n" + "=" * 70 + f"\n{payload['message']}\n" + "=" * 70)
    approved, edits = [], {}
    for i, item in enumerate(payload["items"], 1):
        print(f"\n[{i}] angle={item['angle']}\n    hook:    {item['hook']}\n    video:   {item['video']}"
              f"\n    YT:      {item['yt_title']}\n    caption: {item['caption'][:200]!r}")
        ans = input("    approve? [y]es / [n]o / [e]dit hook: ").strip().lower()
        if ans.startswith("e"):
            edits[item["product_id"]] = {"hook": input("    new hook: ").strip()}
            print("    (note: the hook edit applies to captions/ledger; re-run to re-render the video)")
            approved.append(item["product_id"])
        elif ans.startswith("y"):
            approved.append(item["product_id"])
    return {"approved": approved, "edits": edits}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", help="run_id / thread id of a paused run")
    ap.add_argument("--graph", action="store_true", help="print Mermaid diagram and exit")
    args = ap.parse_args()

    with SqliteSaver.from_conn_string(str(settings.checkpoint_db)) as checkpointer:
        graph = build_graph(checkpointer)
        if args.graph:
            print(graph.get_graph().draw_mermaid())
            return

        run_id = args.resume or f"{date.today().isoformat()}-{secrets.token_hex(2)}"
        config = {"configurable": {"thread_id": run_id}}
        print(f"Run {run_id}  (DRY_RUN={settings.dry_run})")

        if args.resume:
            snap = graph.get_state(config)
            pending = [i for t in snap.tasks for i in t.interrupts]
            if not pending:
                print("Nothing to resume for this run.")
                return
            result = graph.invoke(Command(resume=ask_for_approval(pending[0].value)), config)
        else:
            result = graph.invoke({"run_id": run_id}, config)

        while result.get("__interrupt__"):
            decision = ask_for_approval(result["__interrupt__"][0].value)
            result = graph.invoke(Command(resume=decision), config)

        print(f"\nDone. Report: {result.get('report_path')}")
        for e in result.get("errors", []):
            print(f"  ! {e}")


if __name__ == "__main__":
    main()
