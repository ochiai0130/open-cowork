# pptxgenjs API チートシート(自作)

座標・サイズはすべて **インチ**。原点は左上 (0,0)。16:9 は 13.33 × 7.5 in。

## 基本骨格(build.js)

```javascript
const pptxgen = require("pptxgenjs");
const pptx = new pptxgen();

// 16:9 ワイド(既定で LAYOUT_WIDE = 13.33 x 7.5)
pptx.defineLayout({ name: "WIDE16x9", width: 13.33, height: 7.5 });
pptx.layout = "WIDE16x9";

const BRAND = "1F6FEB";   // 基調色(# は不要)
const INK = "1D1D1D";

const slide = pptx.addSlide();
slide.background = { color: "FFFFFF" };

// ... 各要素を追加 ...

(async () => {
  await pptx.writeFile({ fileName: "output.pptx" });
  console.log("done");
})();
```

> 色は `#` なしの 6 桁 HEX 文字列。

## テキスト

```javascript
slide.addText("タイトル", {
  x: 0.5, y: 0.3, w: 12.33, h: 0.9,
  fontSize: 36, bold: true, color: INK, fontFace: "Arial",
  align: "left", valign: "middle",
});

// 箇条書き(配列で行ごとに指定)
slide.addText(
  [
    { text: "ポイント1", options: { bullet: true } },
    { text: "ポイント2", options: { bullet: true } },
  ],
  { x: 0.6, y: 1.6, w: 6, h: 4, fontSize: 16, color: INK, lineSpacingMultiple: 1.2 }
);
```

## 図形(帯・カード・アクセント)

```javascript
// 左端の太いアクセント帯
slide.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: 0.2, h: 7.5, fill: { color: BRAND } });

// 角丸カード
slide.addShape(pptx.ShapeType.roundRect, {
  x: 0.6, y: 1.6, w: 5.5, h: 4.5,
  fill: { color: "F5F5F5" }, line: { color: "C8C8C8", width: 1 }, rectRadius: 0.1,
});
```

代表的な ShapeType: `rect`, `roundRect`, `ellipse`, `line`, `triangle`。

## 画像

```javascript
// 実寸からアスペクト比を保って配置する(歪み防止)
const imgW = 1860, imgH = 1519;
const dispW = 5.0, dispH = dispW * (imgH / imgW);
slide.addImage({ path: "assets/photo.png", x: 7.0, y: 1.6, w: dispW, h: dispH });
// data URL も可: { data: "image/png;base64,...." }
```

## チャート

```javascript
const data = [{ name: "売上", labels: ["Q1", "Q2", "Q3"], values: [12, 18, 9] }];
slide.addChart(pptx.ChartType.bar, data, {
  x: 7, y: 1.6, w: 5.8, h: 4.5,
  showLegend: false, chartColors: [BRAND],
});
```

ChartType: `bar`, `line`, `pie`, `doughnut`, `scatter`, `area`。

## 表

```javascript
const rows = [
  [{ text: "項目", options: { bold: true, fill: { color: BRAND }, color: "FFFFFF" } },
   { text: "値",   options: { bold: true, fill: { color: BRAND }, color: "FFFFFF" } }],
  ["売上", "120"],
  ["利益", "32"],
];
slide.addTable(rows, { x: 0.6, y: 1.6, w: 6, fontSize: 14, border: { color: "C8C8C8", pt: 1 } });
```

## スピーカーノート

```javascript
slide.addNotes("ここに発表者用メモ");
```

## よくある落とし穴

- 色に `#` を付けると無視される。`"1F6FEB"` と書く。
- `w`/`h` 未指定だと意図しない既定値になる。テキスト・図形は常に x/y/w/h を指定。
- `writeFile` は async。`await` するか Promise を解決してからプロセス終了する。
- キャンバス外(x+w > 13.33 など)に置くと見切れる。安全マージン 0.5in を守る。
