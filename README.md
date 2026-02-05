# Crypto Price Monitor

リアルタイム暗号通貨価格モニター＆仮想取引アプリ

## 機能

- **リアルタイム価格表示**: Binance WebSocket APIを使用した即時価格更新
- **ローソク足チャート**: 5秒足のリアルタイムチャート
- **複数コイン対応**: BTC, ETH, XRP, SOL, DOGE, ADA
- **仮想取引**: 100万円の仮想資金で取引シミュレーション
- **ポートフォリオ管理**: 保有資産、評価額、損益の表示

## スクリーンショット

![App Screenshot](screenshot.png)

## 必要要件

- Python 3.7+
- websocket-client

## インストール

```bash
pip install websocket-client
```

## 使い方

```bash
python bitcoin_price.py
```

## 対応通貨

| シンボル | 名前 |
|---------|------|
| BTC | Bitcoin |
| ETH | Ethereum |
| XRP | Ripple |
| SOL | Solana |
| DOGE | Dogecoin |
| ADA | Cardano |

## 仮想取引機能

- 初期資金: ¥1,000,000
- 購入/売却ボタンで取引
- 25%/50%/75%/100% クイック注文
- リアルタイム損益計算

## 技術詳細

- **価格データ**: Binance WebSocket API (wss://stream.binance.com)
- **為替レート**: exchangerate-api.com (5分ごと更新)
- **GUI**: tkinter
- **チャート**: カスタムCanvas描画

## ライセンス

MIT License
