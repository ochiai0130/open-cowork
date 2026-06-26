"""
ppt-agent — OpenAI Function Calling ベースの PPT 生成エージェント

設計:
- 頭脳    : OpenAI Chat Completions (function calling)
- 実行    : ローカル作業ディレクトリ上でツール(write_file/read_file/run_command/list_files)を実行
- スキル  : skill/ 配下の自作 Markdown を read_file で段階的に読ませる(progressive disclosure)
- 生成    : AI が pptxgenjs スクリプト(build.js)を生成 → node 実行で .pptx 出力
- 保存    : 任意で Azure Blob にアップロードし SAS URL を返す

依存: openai>=1.0, (任意) azure-storage-blob
実行環境: node + pptxgenjs、LibreOffice(soffice) が PATH に必要(Dockerfile 参照)
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

from openai import OpenAI

# --------------------------------------------------------------------------- #
# 設定
# --------------------------------------------------------------------------- #
MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o")
MAX_TURNS = int(os.environ.get("PPT_AGENT_MAX_TURNS", "40"))
COMMAND_TIMEOUT = int(os.environ.get("PPT_AGENT_CMD_TIMEOUT", "180"))

SKILL_DIR = Path(__file__).parent / "skill"

# 実行を許可するコマンドのみホワイトリスト(任意コード実行の最小化)
ALLOWED_COMMANDS = {"node", "npm", "python3", "soffice", "pdftoppm", "ls", "cat"}


# --------------------------------------------------------------------------- #
# ツール定義(OpenAI function calling 用スキーマ)
# --------------------------------------------------------------------------- #
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "作業ディレクトリまたはスキルディレクトリ内のファイルを読む。"
                "スキル本文 (skill/SKILL.md など) を読むのに使う。"
            ),
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "作業ディレクトリにファイルを書き込む(HTMLや build.js などを生成)。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": (
                "作業ディレクトリでコマンドを実行する。許可: "
                + ", ".join(sorted(ALLOWED_COMMANDS))
                + "。例: 'node build.js', 'soffice --headless --convert-to pdf out.pptx'"
            ),
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string"}},
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "作業ディレクトリのファイル一覧を返す。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finish",
            "description": "生成が完了したら、成果物の .pptx パスを渡して終了する。",
            "parameters": {
                "type": "object",
                "properties": {
                    "pptx_path": {"type": "string"},
                    "summary": {"type": "string"},
                },
                "required": ["pptx_path"],
            },
        },
    },
]

SYSTEM_PROMPT = """\
あなたは PowerPoint プレゼンテーション生成エージェントです。

作業の進め方:
1. まず read_file で `skill/SKILL.md` を全文読み、指示に従う。
2. スキルが指す参照ドキュメント(design-guide.md, pptxgenjs-reference.md)も読む。
3. pptxgenjs を使う build.js を write_file で生成する。
4. run_command で `node build.js` を実行し .pptx を生成する。
5. run_command で soffice により PDF 化して破綻がないか確認する。
6. 問題なければ finish を呼ぶ。

重要:
- スキル本文を読む前にコードを書き始めない。
- エラーが出たら read_file / list_files で状況を確認し、build.js を修正して再実行する。
"""


# --------------------------------------------------------------------------- #
# ツール実装
# --------------------------------------------------------------------------- #
class ToolRunner:
    def __init__(self, workdir: Path):
        self.workdir = workdir

    def _resolve(self, rel: str, *, allow_skill: bool = False) -> Path:
        # スキルディレクトリ参照を許可しつつ、作業ディレクトリ外への書き込みを防ぐ
        if allow_skill and rel.startswith("skill/"):
            p = (SKILL_DIR / rel[len("skill/"):]).resolve()
            if not str(p).startswith(str(SKILL_DIR.resolve())):
                raise ValueError("skill ディレクトリ外へのアクセスは禁止です")
            return p
        p = (self.workdir / rel).resolve()
        if not str(p).startswith(str(self.workdir.resolve())):
            raise ValueError("作業ディレクトリ外へのアクセスは禁止です")
        return p

    def read_file(self, path: str) -> str:
        p = self._resolve(path, allow_skill=True)
        if not p.exists():
            return f"[error] not found: {path}"
        return p.read_text(encoding="utf-8")

    def write_file(self, path: str, content: str) -> str:
        p = self._resolve(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"[ok] wrote {len(content)} bytes to {path}"

    def run_command(self, command: str) -> str:
        prog = command.strip().split()[0] if command.strip() else ""
        if prog not in ALLOWED_COMMANDS:
            return f"[error] command not allowed: {prog}"
        try:
            proc = subprocess.run(
                command,
                shell=True,
                cwd=self.workdir,
                capture_output=True,
                text=True,
                timeout=COMMAND_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            return f"[error] timeout after {COMMAND_TIMEOUT}s"
        out = (proc.stdout or "")[-4000:]
        err = (proc.stderr or "")[-4000:]
        return f"[exit={proc.returncode}]\nSTDOUT:\n{out}\nSTDERR:\n{err}"

    def list_files(self) -> str:
        files = [str(p.relative_to(self.workdir)) for p in self.workdir.rglob("*") if p.is_file()]
        return "\n".join(sorted(files)) or "(empty)"

    def dispatch(self, name: str, args: dict[str, Any]) -> str:
        fn = {
            "read_file": lambda: self.read_file(args["path"]),
            "write_file": lambda: self.write_file(args["path"], args["content"]),
            "run_command": lambda: self.run_command(args["command"]),
            "list_files": self.list_files,
        }.get(name)
        if fn is None:
            return f"[error] unknown tool: {name}"
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            return f"[error] {exc}"


# --------------------------------------------------------------------------- #
# Azure Blob アップロード(任意)
# --------------------------------------------------------------------------- #
def upload_to_blob(local_path: Path) -> str | None:
    conn = os.environ.get("AZURE_STORAGE_CONNECTION_STRING")
    container = os.environ.get("AZURE_BLOB_CONTAINER")
    if not conn or not container:
        return None
    from datetime import datetime, timedelta, timezone

    from azure.storage.blob import (
        BlobServiceClient,
        BlobSasPermissions,
        generate_blob_sas,
    )

    svc = BlobServiceClient.from_connection_string(conn)
    blob_name = f"{uuid.uuid4()}/{local_path.name}"
    container_client = svc.get_container_client(container)
    try:
        container_client.create_container()
    except Exception:  # noqa: BLE001
        pass
    with local_path.open("rb") as fh:
        container_client.upload_blob(name=blob_name, data=fh, overwrite=True)

    sas = generate_blob_sas(
        account_name=svc.account_name,
        container_name=container,
        blob_name=blob_name,
        account_key=svc.credential.account_key,
        permission=BlobSasPermissions(read=True),
        expiry=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    return f"{svc.url}{container}/{blob_name}?{sas}"


# --------------------------------------------------------------------------- #
# エージェントループ
# --------------------------------------------------------------------------- #
def run_agent(user_request: str, workdir: Path) -> dict[str, Any]:
    client = OpenAI()
    runner = ToolRunner(workdir)

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_request},
    ]

    for turn in range(MAX_TURNS):
        resp = client.chat.completions.create(
            model=MODEL, messages=messages, tools=TOOLS, tool_choice="auto"
        )
        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))

        if not msg.tool_calls:
            # ツール呼び出しがない = 確認や質問。続行を促す。
            messages.append(
                {"role": "user", "content": "続けてください。完了したら finish を呼んでください。"}
            )
            continue

        for tc in msg.tool_calls:
            name = tc.function.name
            args = json.loads(tc.function.arguments or "{}")
            print(f"  → tool: {name} {args.get('path') or args.get('command') or ''}")

            if name == "finish":
                pptx_path = (workdir / args["pptx_path"]).resolve()
                blob_url = upload_to_blob(pptx_path) if pptx_path.exists() else None
                return {
                    "pptx_path": str(pptx_path),
                    "exists": pptx_path.exists(),
                    "blob_url": blob_url,
                    "summary": args.get("summary", ""),
                    "turns": turn + 1,
                }

            result = runner.dispatch(name, args)
            messages.append(
                {"role": "tool", "tool_call_id": tc.id, "content": result}
            )

    return {"error": f"max turns ({MAX_TURNS}) reached without finish"}


def main() -> None:
    if len(sys.argv) < 2:
        print('usage: python agent.py "作りたいプレゼンの説明"')
        sys.exit(1)
    request = sys.argv[1]
    workdir = Path(os.environ.get("PPT_AGENT_WORKDIR", "./_work")).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    print(f"workdir: {workdir}")
    result = run_agent(request, workdir)
    print("\n=== RESULT ===")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
