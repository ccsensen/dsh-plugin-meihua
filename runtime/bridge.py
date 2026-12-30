"""One request on stdin, one JSON result on stdout."""
import json
import os
from pathlib import Path
import sys

# Isolated mode excludes both the invoking directory and PYTHONPATH.
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.umask(0o077)


def main():
    from plum.service import execute
    from plum.meihua import MeihuaError
    from plum.store import open_store, dump
    request = json.load(sys.stdin)
    try:
        with open_store(request["profile"]) as store:
            return dump(execute(store, request))
    except MeihuaError as exc:
        return dump({"ok": False, "code": exc.code, "message": str(exc), "details": exc.details})
    except (ValueError, TypeError, KeyError):
        return dump({"ok": False, "code": "INVALID_INPUT", "message": "请核对工具参数、原话及原盘编号。"})


if __name__ == "__main__":
    try:
        print(main())
    except ModuleNotFoundError as exc:
        print(json.dumps({"ok": False, "code": "DEPENDENCY_MISSING",
                          "message": f"缺少 {exc.name}，请检查 MEIHUA_PYTHON 和 requirements.txt。"}))
    except Exception as exc:
        print(json.dumps({"ok": False, "code": "LOCAL_RUNTIME_ERROR",
                          "message": f"本地运行失败 ({type(exc).__name__})。请检查运行依赖和数据目录权限。"}))
