# ppt-agent — OpenAI + Azure Blob による PPT 生成エージェント(プロトタイプ)

open-cowork の「スキル + エージェント」による PPT 生成の仕組みを、
**OpenAI API(頭脳)** と **Azure Blob(保存)** で再現した最小実装。
Anthropic 独自の `html2pptx.tgz` は使わず、**スキルを自作**し、AI が
**pptxgenjs のコードを直接生成**する方式(ライセンスクリーン)。

## 仕組み(本家との対応)

| open-cowork | このプロトタイプ |
|---|---|
| Claude(pi-ai) | OpenAI Chat Completions(function calling) |
| pi-coding-agent ループ | `agent.py` の自作ループ |
| Bash ツール | `run_command`(コマンドはホワイトリスト) |
| `.claude/skills/pptx`(独自) | `skill/`(自作・MIT) |
| html2pptx.tgz | 不使用。AI が pptxgenjs を直接記述 |
| ローカルFS | 作業ディレクトリ + Azure Blob |
| soffice 検証 | soffice 検証(同じ) |

## 処理の流れ

```
ユーザー要求
  → OpenAI に messages + tools 送信
  → AI が read_file で skill/SKILL.md → design-guide.md → pptxgenjs-reference.md を読む
  → AI が write_file で build.js を生成
  → run_command "node build.js" → output.pptx
  → run_command "soffice --headless --convert-to pdf output.pptx" で検証
  → finish → (任意)Azure Blob にアップロードして SAS URL を返す
```

スキル本文はシステムプロンプトに丸ごと入れず、`read_file` で**段階的に読ませる**
(progressive disclosure)。トークン節約とスキル追加の容易さのため。

## セットアップ

### ローカル実行

```bash
cd ppt-agent
pip install -r requirements.txt
npm install
export OPENAI_API_KEY=sk-...
python agent.py "新規SaaSの投資家向けピッチを5枚で。トーンはモダンで大胆に。"
# → _work/output.pptx が生成される
```

LibreOffice(`soffice`)が PATH にあれば PDF 検証も走る。

### Docker 実行(サンドボックス推奨)

```bash
docker build -t ppt-agent .
docker run --rm -v "$PWD/out:/app/_work" \
  -e OPENAI_API_KEY=sk-... \
  ppt-agent "四半期業績レビューを3枚で"
```

### Azure Blob に保存する場合

```bash
export AZURE_STORAGE_CONNECTION_STRING="DefaultEndpointsProtocol=...;AccountKey=...;"
export AZURE_BLOB_CONTAINER="presentations"
python agent.py "..."
# → 結果 JSON の blob_url に 24h 有効な SAS URL が入る
```

## 環境変数

| 変数 | 既定 | 説明 |
|------|------|------|
| `OPENAI_API_KEY` | (必須) | OpenAI APIキー |
| `OPENAI_MODEL` | `gpt-4o` | 使用モデル |
| `PPT_AGENT_WORKDIR` | `./_work` | 作業ディレクトリ |
| `PPT_AGENT_MAX_TURNS` | `40` | エージェントの最大反復回数 |
| `PPT_AGENT_CMD_TIMEOUT` | `180` | 1コマンドのタイムアウト(秒) |
| `AZURE_STORAGE_CONNECTION_STRING` | (任意) | 設定時のみ Blob 保存 |
| `AZURE_BLOB_CONTAINER` | (任意) | 保存先コンテナ |

## セキュリティ上の注意

- AI が生成したコードを実行するため、**必ず隔離環境(コンテナ等)で動かす**こと。
- `run_command` は `ALLOWED_COMMANDS` でホワイトリスト化済み。広げる場合は慎重に。
- ファイル I/O は作業ディレクトリ外への参照を拒否する(`ToolRunner._resolve`)。

## このプロトタイプに含まれない(拡張余地)

- テンプレート流用ワークフロー(既存 .pptx の解析・差し替え)
- 生成画像の自動取り込み(現状は assets/ に置く前提)
- PDF を画像化して AI に見せる「目視検証ループ」(pdftoppm は同梱済み、配線は未実装)
- 並列生成・キューイング・Web API 化(FastAPI 等でラップ)
