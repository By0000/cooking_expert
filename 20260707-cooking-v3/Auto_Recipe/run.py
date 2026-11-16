#!/usr/bin/env python3
"""
命令行入口。用法：
  python run.py --file data/input/some_recipe.json
  python run.py --file data/input/some_recipe.txt --type text
  python run.py --batch data/input          # 批量处理目录下所有文件
  python run.py --resume-review dish_xxx     # 人工审核完成后继续跑完剩余阶段

【可升级点】这是当前唯一的驱动方式（本地CLI批处理）。后续如果要接入
v3项目的WebSocket/Agent交互，只需要新写一个入口调用 pipeline.runner 里
的 run_pipeline/resume_from_review，不需要改动 pipeline 内部任何代码。
"""
import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from pipeline.runner import run_pipeline, resume_from_review

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


def main():
    parser = argparse.ArgumentParser(description="菜谱自动结构化流水线")
    parser.add_argument("--file", help="单个菜谱文件路径")
    parser.add_argument("--type", default="", help="显式指定输入类型: text/markdown/structured_json")
    parser.add_argument("--batch", help="批量处理该目录下所有文件")
    parser.add_argument("--resume-review", help="继续跑完某个dish_id已审核完成的流水线")
    args = parser.parse_args()

    if args.resume_review:
        result = resume_from_review(args.resume_review)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.batch:
        _run_batch(args.batch)
        return

    if args.file:
        result = run_pipeline(file_path=args.file, input_type=args.type)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    parser.print_help()


def _run_batch(dir_path: str):
    files = sorted(p for p in Path(dir_path).iterdir() if p.is_file())
    summary = {"ok": [], "pending_review": [], "failed": []}
    for f in files:
        result = run_pipeline(file_path=str(f))
        summary[result["status"]].append({"file": f.name, **result})
        logging.info(f"{f.name} -> {result['status']}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
