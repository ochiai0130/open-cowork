---
name: pptx-gen
description: "pptxgenjs を使って .pptx を新規生成するスキル。AIがプレゼン内容を設計し、build.js を生成して実行する。"
license: MIT (self-authored)
---

# PPTX 生成スキル(自作)

## 概要

このスキルは PowerPoint(.pptx)を **pptxgenjs を直接呼ぶ JavaScript(build.js)** で生成する。
HTML 中間表現や外部レンダラは使わない。位置・サイズはインチ単位で直接指定する。

## まず読むもの(順番厳守)

コードを書く前に、必ず以下を **全文** 読むこと:

1. `skill/design-guide.md` — デザイン原則(配色・余白・タイポ・禁止事項)
2. `skill/pptxgenjs-reference.md` — pptxgenjs の API チートシート

部分的な知識で書き始めると、はみ出し・重なり・低品質スライドの原因になる。

## ワークフロー

1. **設計を言葉にする**:聴衆・目的・伝えたい1つの核を決め、各スライドの役割を箇条書きにする。
2. **build.js を生成**(write_file):
   - `const pptxgen = require("pptxgenjs");`
   - `pptx.defineLayout` / `pptx.layout` でスライド寸法を設定(既定 13.33 x 7.5 in = 16:9)
   - スライドごとに `addText` / `addShape` / `addImage` / `addChart` / `addTable` を呼ぶ
   - 最後に `await pptx.writeFile({ fileName: "output.pptx" })`
3. **生成**:`node build.js` を run_command で実行。
4. **検証**:`soffice --headless --convert-to pdf output.pptx` で PDF 化し、
   エラーが出ないこと・スライド数が想定通りかを確認する。
5. **完了**:`finish` ツールに `output.pptx` を渡す。

## スライド寸法(16:9 標準)

- キャンバス: 幅 13.33in × 高さ 7.5in
- 安全マージン: 上下左右 0.5in
- タイトル帯: y=0.3〜1.2in / 本文: y=1.4〜6.8in / フッター: y=7.0〜7.3in

## エラー時の対応

- `node build.js` が失敗したら STDERR を読み、build.js を修正して再実行する。
- `pptxgenjs not found` の場合は run_command で `npm install pptxgenjs` を実行する。
