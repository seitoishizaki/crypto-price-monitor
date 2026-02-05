"""
リアルタイム暗号通貨価格表示アプリ
Binance WebSocket APIを使用してリアルタイム価格を取得
仮想取引機能・ローソク足チャート付き
"""

import tkinter as tk
from tkinter import ttk, messagebox
import urllib.request
import json
import threading
import time
from datetime import datetime
from collections import deque

try:
    import websocket
    WEBSOCKET_AVAILABLE = True
except ImportError:
    WEBSOCKET_AVAILABLE = False
    print("websocket-client がインストールされていません")
    print("pip install websocket-client を実行してください")


# サポートするコイン
COINS = {
    "BTC": {"name": "Bitcoin", "symbol": "₿", "color": "#f39c12", "stream": "btcusdt"},
    "ETH": {"name": "Ethereum", "symbol": "Ξ", "color": "#627eea", "stream": "ethusdt"},
    "XRP": {"name": "Ripple", "symbol": "✕", "color": "#00aae4", "stream": "xrpusdt"},
    "SOL": {"name": "Solana", "symbol": "◎", "color": "#9945ff", "stream": "solusdt"},
    "DOGE": {"name": "Dogecoin", "symbol": "Ð", "color": "#c2a633", "stream": "dogeusdt"},
    "ADA": {"name": "Cardano", "symbol": "₳", "color": "#0033ad", "stream": "adausdt"},
}

# チャート設定
CANDLE_COUNT = 60  # 表示するローソク足の数
CANDLE_INTERVAL = 5  # ローソク足の間隔（秒）


class CandleData:
    """ローソク足データ"""
    def __init__(self, timestamp, open_price):
        self.timestamp = timestamp
        self.open = open_price
        self.high = open_price
        self.low = open_price
        self.close = open_price

    def update(self, price):
        self.high = max(self.high, price)
        self.low = min(self.low, price)
        self.close = price


class CandlestickChart(tk.Canvas):
    """ローソク足チャート"""
    def __init__(self, parent, **kwargs):
        super().__init__(parent, bg="#0d0d1a", highlightthickness=0, **kwargs)
        self.padding = {"left": 60, "right": 15, "top": 20, "bottom": 25}
        self.bind("<Configure>", self._on_resize)
        self.width = 440
        self.height = 180

    def _on_resize(self, event):
        self.width = event.width
        self.height = event.height

    def draw_chart(self, candles, coin_color="#00ff88"):
        """ローソク足チャートを描画"""
        self.delete("all")

        if len(candles) < 2:
            self.create_text(
                self.width // 2, self.height // 2,
                text="データ収集中...",
                fill="#666666",
                font=("Helvetica", 11)
            )
            return

        candle_list = list(candles)

        # 価格範囲を計算
        all_highs = [c.high for c in candle_list]
        all_lows = [c.low for c in candle_list]
        min_price = min(all_lows)
        max_price = max(all_highs)
        price_range = max_price - min_price

        if price_range == 0:
            price_range = max_price * 0.001

        # マージンを追加
        margin = price_range * 0.1
        min_price -= margin
        max_price += margin
        price_range = max_price - min_price

        chart_width = self.width - self.padding["left"] - self.padding["right"]
        chart_height = self.height - self.padding["top"] - self.padding["bottom"]

        # グリッド線を描画
        self._draw_grid(min_price, max_price, price_range, chart_height)

        # ローソク足を描画
        self._draw_candles(candle_list, min_price, price_range, chart_width, chart_height)

        # 現在価格ライン
        self._draw_current_price_line(candle_list[-1].close, min_price, price_range, chart_width, chart_height)

    def _draw_grid(self, min_price, max_price, price_range, chart_height):
        """グリッド線と価格ラベルを描画"""
        num_lines = 5
        for i in range(num_lines + 1):
            y = self.padding["top"] + (chart_height * i / num_lines)
            price = max_price - (price_range * i / num_lines)

            # グリッド線
            self.create_line(
                self.padding["left"], y,
                self.width - self.padding["right"], y,
                fill="#1a1a2e", dash=(2, 4)
            )

            # 価格ラベル
            if price >= 1000:
                label = f"{price:,.0f}"
            elif price >= 1:
                label = f"{price:,.3f}"
            else:
                label = f"{price:,.5f}"

            self.create_text(
                self.padding["left"] - 5, y,
                text=label,
                fill="#555555",
                font=("Helvetica", 8),
                anchor="e"
            )

    def _draw_candles(self, candles, min_price, price_range, chart_width, chart_height):
        """ローソク足を描画"""
        num_candles = len(candles)
        candle_width = max(3, (chart_width / num_candles) * 0.7)
        candle_spacing = chart_width / num_candles

        for i, candle in enumerate(candles):
            x = self.padding["left"] + (i + 0.5) * candle_spacing

            # Y座標を計算
            open_y = self.padding["top"] + chart_height * (1 - (candle.open - min_price) / price_range)
            close_y = self.padding["top"] + chart_height * (1 - (candle.close - min_price) / price_range)
            high_y = self.padding["top"] + chart_height * (1 - (candle.high - min_price) / price_range)
            low_y = self.padding["top"] + chart_height * (1 - (candle.low - min_price) / price_range)

            # 陽線（上昇）か陰線（下降）か
            is_bullish = candle.close >= candle.open
            color = "#00dd66" if is_bullish else "#dd3333"
            body_color = color if is_bullish else color

            # ヒゲ（上下の線）
            self.create_line(
                x, high_y, x, low_y,
                fill=color, width=1
            )

            # 実体（四角形）
            body_top = min(open_y, close_y)
            body_bottom = max(open_y, close_y)
            body_height = max(1, body_bottom - body_top)

            self.create_rectangle(
                x - candle_width / 2, body_top,
                x + candle_width / 2, body_top + body_height,
                fill=body_color, outline=color
            )

    def _draw_current_price_line(self, current_price, min_price, price_range, chart_width, chart_height):
        """現在価格の水平ラインを描画"""
        y = self.padding["top"] + chart_height * (1 - (current_price - min_price) / price_range)

        # 点線
        self.create_line(
            self.padding["left"], y,
            self.width - self.padding["right"], y,
            fill="#ffaa00", dash=(4, 2), width=1
        )

        # 価格ラベル
        if current_price >= 1000:
            label = f"{current_price:,.0f}"
        elif current_price >= 1:
            label = f"{current_price:,.3f}"
        else:
            label = f"{current_price:,.5f}"

        self.create_rectangle(
            self.width - self.padding["right"] + 2, y - 8,
            self.width - 2, y + 8,
            fill="#ffaa00", outline=""
        )
        self.create_text(
            self.width - self.padding["right"] / 2, y,
            text=label,
            fill="#000000",
            font=("Helvetica", 7, "bold"),
            anchor="center"
        )


class CryptoPriceApp:
    def __init__(self, root):
        self.root = root
        self.root.title("暗号通貨モニター")
        self.root.geometry("550x800")
        self.root.minsize(450, 650)
        self.root.configure(bg="#1a1a2e")

        self.running = True
        self.ws = None
        self.jpy_rate = 150.0
        self.connected = False

        # 各コインの価格データ
        self.prices = {coin: {"usd": 0, "prev_usd": 0} for coin in COINS}
        self.selected_coin = "BTC"

        # ローソク足データ
        self.candles = {coin: deque(maxlen=CANDLE_COUNT) for coin in COINS}
        self.current_candle = {coin: None for coin in COINS}
        self.last_candle_time = {coin: 0 for coin in COINS}

        # 仮想取引用の変数
        self.initial_jpy = 1000000
        self.jpy_balance = self.initial_jpy
        self.holdings = {coin: 0.0 for coin in COINS}
        self.trade_history = []

        self.setup_ui()
        self.start_exchange_rate_updates()
        self.start_websocket()

    def setup_ui(self):
        # メインフレーム（スクロール対応のため）
        main_frame = tk.Frame(self.root, bg="#1a1a2e")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # タイトル
        title_label = tk.Label(
            main_frame,
            text="暗号通貨モニター",
            font=("Helvetica", 18, "bold"),
            fg="#ffffff",
            bg="#1a1a2e"
        )
        title_label.pack(pady=5)

        # コイン選択タブ
        self.coin_frame = tk.Frame(main_frame, bg="#1a1a2e")
        self.coin_frame.pack(pady=5, fill=tk.X)

        self.coin_buttons = {}
        for coin, info in COINS.items():
            btn = tk.Button(
                self.coin_frame,
                text=f"{info['symbol']} {coin}",
                font=("Helvetica", 9, "bold"),
                fg="#ffffff",
                bg="#2a2a3e",
                activebackground=info["color"],
                activeforeground="#ffffff",
                width=6,
                cursor="hand2",
                command=lambda c=coin: self.select_coin(c)
            )
            btn.pack(side=tk.LEFT, padx=2, expand=True)
            self.coin_buttons[coin] = btn

        self.update_coin_buttons()

        # 価格表示エリア
        self.price_frame = tk.Frame(main_frame, bg="#1a1a2e")
        self.price_frame.pack(pady=5, fill=tk.X)

        # コインシンボルと名前
        self.coin_title = tk.Label(
            self.price_frame,
            text="₿ Bitcoin",
            font=("Helvetica", 20, "bold"),
            fg="#f39c12",
            bg="#1a1a2e"
        )
        self.coin_title.pack(pady=3)

        # 価格フレーム
        prices_row = tk.Frame(self.price_frame, bg="#1a1a2e")
        prices_row.pack(pady=3)

        # USD価格
        self.usd_frame = tk.Frame(prices_row, bg="#1a1a2e")
        self.usd_frame.pack(side=tk.LEFT, padx=15)

        tk.Label(
            self.usd_frame,
            text="USD",
            font=("Helvetica", 10),
            fg="#888888",
            bg="#1a1a2e"
        ).pack()

        self.usd_label = tk.Label(
            self.usd_frame,
            text="接続中...",
            font=("Helvetica", 22, "bold"),
            fg="#00ff88",
            bg="#1a1a2e"
        )
        self.usd_label.pack()

        # JPY価格
        self.jpy_frame = tk.Frame(prices_row, bg="#1a1a2e")
        self.jpy_frame.pack(side=tk.LEFT, padx=15)

        tk.Label(
            self.jpy_frame,
            text="JPY",
            font=("Helvetica", 10),
            fg="#888888",
            bg="#1a1a2e"
        ).pack()

        self.jpy_label = tk.Label(
            self.jpy_frame,
            text="接続中...",
            font=("Helvetica", 22, "bold"),
            fg="#00ff88",
            bg="#1a1a2e"
        )
        self.jpy_label.pack()

        # 価格変動インジケータ
        self.change_indicator = tk.Label(
            self.price_frame,
            text="",
            font=("Helvetica", 14),
            bg="#1a1a2e"
        )
        self.change_indicator.pack(pady=2)

        # チャートセクション
        chart_container = tk.Frame(main_frame, bg="#1a1a2e")
        chart_container.pack(pady=5, fill=tk.BOTH, expand=True)

        chart_header = tk.Frame(chart_container, bg="#1a1a2e")
        chart_header.pack(fill=tk.X)

        tk.Label(
            chart_header,
            text="ローソク足チャート",
            font=("Helvetica", 10),
            fg="#666666",
            bg="#1a1a2e"
        ).pack(side=tk.LEFT)

        tk.Label(
            chart_header,
            text=f"({CANDLE_INTERVAL}秒足)",
            font=("Helvetica", 9),
            fg="#444444",
            bg="#1a1a2e"
        ).pack(side=tk.LEFT, padx=5)

        # チャート
        self.chart = CandlestickChart(chart_container)
        self.chart.pack(pady=3, fill=tk.BOTH, expand=True)

        # 更新時刻
        self.time_label = tk.Label(
            main_frame,
            text="",
            font=("Helvetica", 8),
            fg="#555555",
            bg="#1a1a2e"
        )
        self.time_label.pack(pady=2)

        # 区切り線
        separator = tk.Frame(main_frame, height=2, bg="#333355")
        separator.pack(fill=tk.X, pady=5)

        # ポートフォリオセクション
        portfolio_frame = tk.Frame(main_frame, bg="#1a1a2e")
        portfolio_frame.pack(fill=tk.X)

        portfolio_title = tk.Label(
            portfolio_frame,
            text="仮想ポートフォリオ",
            font=("Helvetica", 12, "bold"),
            fg="#f39c12",
            bg="#1a1a2e"
        )
        portfolio_title.pack(pady=3)

        # 資産情報を2列で表示
        assets_container = tk.Frame(portfolio_frame, bg="#1a1a2e")
        assets_container.pack(pady=3, fill=tk.X)

        # 左列
        left_col = tk.Frame(assets_container, bg="#1a1a2e")
        left_col.pack(side=tk.LEFT, expand=True, fill=tk.X)

        # 現金
        jpy_row = tk.Frame(left_col, bg="#1a1a2e")
        jpy_row.pack(fill=tk.X, pady=1)
        tk.Label(jpy_row, text="現金:", font=("Helvetica", 10), fg="#888888", bg="#1a1a2e", width=8, anchor="e").pack(side=tk.LEFT)
        self.jpy_balance_label = tk.Label(jpy_row, text="¥1,000,000", font=("Helvetica", 10, "bold"), fg="#ffffff", bg="#1a1a2e")
        self.jpy_balance_label.pack(side=tk.LEFT, padx=5)

        # コイン保有
        coin_row = tk.Frame(left_col, bg="#1a1a2e")
        coin_row.pack(fill=tk.X, pady=1)
        self.coin_holding_label_title = tk.Label(coin_row, text="BTC保有:", font=("Helvetica", 10), fg="#888888", bg="#1a1a2e", width=8, anchor="e")
        self.coin_holding_label_title.pack(side=tk.LEFT)
        self.coin_holding_label = tk.Label(coin_row, text="0.00000000", font=("Helvetica", 10, "bold"), fg="#f39c12", bg="#1a1a2e")
        self.coin_holding_label.pack(side=tk.LEFT, padx=5)

        # 評価額
        value_row = tk.Frame(left_col, bg="#1a1a2e")
        value_row.pack(fill=tk.X, pady=1)
        tk.Label(value_row, text="評価額:", font=("Helvetica", 10), fg="#888888", bg="#1a1a2e", width=8, anchor="e").pack(side=tk.LEFT)
        self.coin_value_label = tk.Label(value_row, text="¥0", font=("Helvetica", 10, "bold"), fg="#ffffff", bg="#1a1a2e")
        self.coin_value_label.pack(side=tk.LEFT, padx=5)

        # 右列
        right_col = tk.Frame(assets_container, bg="#1a1a2e")
        right_col.pack(side=tk.LEFT, expand=True, fill=tk.X)

        # 総資産
        total_row = tk.Frame(right_col, bg="#1a1a2e")
        total_row.pack(fill=tk.X, pady=1)
        tk.Label(total_row, text="総資産:", font=("Helvetica", 10), fg="#888888", bg="#1a1a2e", width=8, anchor="e").pack(side=tk.LEFT)
        self.total_label = tk.Label(total_row, text="¥1,000,000", font=("Helvetica", 10, "bold"), fg="#ffffff", bg="#1a1a2e")
        self.total_label.pack(side=tk.LEFT, padx=5)

        # 損益
        pnl_row = tk.Frame(right_col, bg="#1a1a2e")
        pnl_row.pack(fill=tk.X, pady=1)
        tk.Label(pnl_row, text="損益:", font=("Helvetica", 10), fg="#888888", bg="#1a1a2e", width=8, anchor="e").pack(side=tk.LEFT)
        self.pnl_label = tk.Label(pnl_row, text="¥0 (0.00%)", font=("Helvetica", 10, "bold"), fg="#888888", bg="#1a1a2e")
        self.pnl_label.pack(side=tk.LEFT, padx=5)

        # 保有一覧
        holdings_row = tk.Frame(right_col, bg="#1a1a2e")
        holdings_row.pack(fill=tk.X, pady=1)
        tk.Label(holdings_row, text="保有:", font=("Helvetica", 10), fg="#888888", bg="#1a1a2e", width=8, anchor="e").pack(side=tk.LEFT)
        self.holdings_display = tk.Label(holdings_row, text="なし", font=("Helvetica", 9), fg="#666666", bg="#1a1a2e", anchor="w", justify=tk.LEFT)
        self.holdings_display.pack(side=tk.LEFT, padx=5)

        # 取引ボタンフレーム
        button_frame = tk.Frame(main_frame, bg="#1a1a2e")
        button_frame.pack(pady=10)

        self.buy_button = tk.Button(
            button_frame,
            text="購入",
            font=("Helvetica", 12, "bold"),
            fg="#ffffff",
            bg="#00aa55",
            activebackground="#00cc66",
            activeforeground="#ffffff",
            width=8,
            cursor="hand2",
            command=self.open_buy_dialog
        )
        self.buy_button.pack(side=tk.LEFT, padx=10)

        self.sell_button = tk.Button(
            button_frame,
            text="売却",
            font=("Helvetica", 12, "bold"),
            fg="#ffffff",
            bg="#cc3333",
            activebackground="#ff4444",
            activeforeground="#ffffff",
            width=8,
            cursor="hand2",
            command=self.open_sell_dialog
        )
        self.sell_button.pack(side=tk.LEFT, padx=10)

        self.reset_button = tk.Button(
            button_frame,
            text="リセット",
            font=("Helvetica", 10),
            fg="#888888",
            bg="#2a2a3e",
            activebackground="#3a3a4e",
            activeforeground="#ffffff",
            width=7,
            cursor="hand2",
            command=self.reset_portfolio
        )
        self.reset_button.pack(side=tk.LEFT, padx=10)

        # 接続ステータス
        self.status_label = tk.Label(
            main_frame,
            text="○ WebSocket接続中...",
            font=("Helvetica", 9),
            fg="#f39c12",
            bg="#1a1a2e"
        )
        self.status_label.pack(pady=5)

    def update_coin_buttons(self):
        """コインボタンの選択状態を更新"""
        for coin, btn in self.coin_buttons.items():
            if coin == self.selected_coin:
                btn.config(bg=COINS[coin]["color"])
            else:
                btn.config(bg="#2a2a3e")

    def select_coin(self, coin):
        """コインを選択"""
        self.selected_coin = coin
        self.update_coin_buttons()
        self.update_price_display()
        self.update_portfolio_display()
        self.update_chart()

    def get_jpy_price(self, coin=None):
        """指定コインのJPY価格を取得"""
        if coin is None:
            coin = self.selected_coin
        usd = self.prices[coin]["usd"]
        return usd * self.jpy_rate if usd > 0 else 0

    def get_total_assets(self):
        """総資産を計算"""
        total = self.jpy_balance
        for coin in COINS:
            total += self.holdings[coin] * self.get_jpy_price(coin)
        return total

    def update_candle(self, coin, price):
        """ローソク足データを更新"""
        current_time = int(time.time())
        candle_time = (current_time // CANDLE_INTERVAL) * CANDLE_INTERVAL

        if self.last_candle_time[coin] != candle_time:
            # 新しいローソク足を開始
            if self.current_candle[coin] is not None:
                self.candles[coin].append(self.current_candle[coin])
            self.current_candle[coin] = CandleData(candle_time, price)
            self.last_candle_time[coin] = candle_time
        else:
            # 現在のローソク足を更新
            if self.current_candle[coin] is not None:
                self.current_candle[coin].update(price)

    def open_buy_dialog(self):
        """購入ダイアログを開く"""
        coin = self.selected_coin
        if self.prices[coin]["usd"] <= 0:
            messagebox.showwarning("エラー", "価格データを取得中です")
            return

        jpy_price = self.get_jpy_price(coin)
        max_amount = self.jpy_balance / jpy_price if jpy_price > 0 else 0

        TradeDialog(
            self.root,
            f"{coin} 購入",
            f"現在価格: ¥{jpy_price:,.2f}/{coin}",
            f"購入可能: {max_amount:.8f} {coin}",
            max_amount,
            coin,
            lambda amt, c=coin: self.execute_buy(c, amt)
        )

    def open_sell_dialog(self):
        """売却ダイアログを開く"""
        coin = self.selected_coin
        if self.prices[coin]["usd"] <= 0:
            messagebox.showwarning("エラー", "価格データを取得中です")
            return

        if self.holdings[coin] <= 0:
            messagebox.showwarning("エラー", f"{coin}を保有していません")
            return

        jpy_price = self.get_jpy_price(coin)

        TradeDialog(
            self.root,
            f"{coin} 売却",
            f"現在価格: ¥{jpy_price:,.2f}/{coin}",
            f"売却可能: {self.holdings[coin]:.8f} {coin}",
            self.holdings[coin],
            coin,
            lambda amt, c=coin: self.execute_sell(c, amt)
        )

    def execute_buy(self, coin, amount):
        """購入を実行"""
        jpy_price = self.get_jpy_price(coin)
        total_cost = amount * jpy_price

        if total_cost > self.jpy_balance:
            messagebox.showerror("エラー", "残高が不足しています")
            return False

        self.jpy_balance -= total_cost
        self.holdings[coin] += amount

        self.trade_history.append({
            "type": "BUY",
            "coin": coin,
            "amount": amount,
            "price": jpy_price,
            "total": total_cost,
            "time": datetime.now()
        })

        self.update_portfolio_display()
        return True

    def execute_sell(self, coin, amount):
        """売却を実行"""
        if amount > self.holdings[coin]:
            messagebox.showerror("エラー", "保有量が不足しています")
            return False

        jpy_price = self.get_jpy_price(coin)
        total_value = amount * jpy_price

        self.holdings[coin] -= amount
        self.jpy_balance += total_value

        self.trade_history.append({
            "type": "SELL",
            "coin": coin,
            "amount": amount,
            "price": jpy_price,
            "total": total_value,
            "time": datetime.now()
        })

        self.update_portfolio_display()
        return True

    def reset_portfolio(self):
        """ポートフォリオをリセット"""
        if messagebox.askyesno("確認", "ポートフォリオをリセットしますか？\n（初期状態に戻ります）"):
            self.jpy_balance = self.initial_jpy
            self.holdings = {coin: 0.0 for coin in COINS}
            self.trade_history = []
            self.update_portfolio_display()

    def update_chart(self):
        """チャートを更新"""
        coin = self.selected_coin
        # 完了したローソク足 + 現在のローソク足
        candles_to_draw = list(self.candles[coin])
        if self.current_candle[coin] is not None:
            candles_to_draw.append(self.current_candle[coin])
        self.chart.draw_chart(candles_to_draw, COINS[coin]["color"])

    def update_price_display(self):
        """価格表示を更新"""
        coin = self.selected_coin
        info = COINS[coin]
        usd_price = self.prices[coin]["usd"]
        prev_usd = self.prices[coin]["prev_usd"]

        self.coin_title.config(text=f"{info['symbol']} {info['name']}", fg=info["color"])

        if usd_price > 0:
            jpy_price = usd_price * self.jpy_rate

            # 小数点以下の桁数を価格に応じて調整
            if usd_price >= 100:
                self.usd_label.config(text=f"${usd_price:,.2f}")
            elif usd_price >= 1:
                self.usd_label.config(text=f"${usd_price:,.4f}")
            else:
                self.usd_label.config(text=f"${usd_price:,.6f}")

            if jpy_price >= 100:
                self.jpy_label.config(text=f"¥{jpy_price:,.2f}")
            elif jpy_price >= 1:
                self.jpy_label.config(text=f"¥{jpy_price:,.4f}")
            else:
                self.jpy_label.config(text=f"¥{jpy_price:,.6f}")

            # 価格変動インジケータ
            if prev_usd > 0:
                if usd_price > prev_usd:
                    self.change_indicator.config(text="▲", fg="#00ff88")
                    self.usd_label.config(fg="#00ff88")
                    self.jpy_label.config(fg="#00ff88")
                elif usd_price < prev_usd:
                    self.change_indicator.config(text="▼", fg="#ff4444")
                    self.usd_label.config(fg="#ff4444")
                    self.jpy_label.config(fg="#ff4444")
                else:
                    self.change_indicator.config(text="")

    def update_portfolio_display(self):
        """ポートフォリオ表示を更新"""
        coin = self.selected_coin
        info = COINS[coin]
        jpy_price = self.get_jpy_price(coin)
        coin_value = self.holdings[coin] * jpy_price
        total_assets = self.get_total_assets()
        pnl = total_assets - self.initial_jpy
        pnl_percent = (pnl / self.initial_jpy) * 100

        self.jpy_balance_label.config(text=f"¥{self.jpy_balance:,.0f}")
        self.coin_holding_label_title.config(text=f"{coin}保有:")
        self.coin_holding_label.config(text=f"{self.holdings[coin]:.8f}", fg=info["color"])
        self.coin_value_label.config(text=f"¥{coin_value:,.0f}")
        self.total_label.config(text=f"¥{total_assets:,.0f}")

        if pnl > 0:
            self.pnl_label.config(text=f"+¥{pnl:,.0f} (+{pnl_percent:.2f}%)", fg="#00ff88")
        elif pnl < 0:
            self.pnl_label.config(text=f"¥{pnl:,.0f} ({pnl_percent:.2f}%)", fg="#ff4444")
        else:
            self.pnl_label.config(text=f"¥0 (0.00%)", fg="#888888")

        # 保有一覧（コンパクト表示）
        holdings_parts = []
        for c in COINS:
            if self.holdings[c] > 0:
                holdings_parts.append(f"{c}:{self.holdings[c]:.4f}")
        self.holdings_display.config(text=" | ".join(holdings_parts) if holdings_parts else "なし")

    def fetch_exchange_rate(self):
        """USD/JPY為替レートを取得"""
        url = "https://api.exchangerate-api.com/v4/latest/USD"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as response:
                data = json.loads(response.read().decode())
                return data["rates"]["JPY"]
        except Exception as e:
            print(f"為替レート取得エラー: {e}")
            return None

    def exchange_rate_loop(self):
        """為替レートを定期的に更新"""
        while self.running:
            rate = self.fetch_exchange_rate()
            if rate:
                self.jpy_rate = rate
            time.sleep(300)

    def start_exchange_rate_updates(self):
        """為替レート更新スレッドを開始"""
        rate = self.fetch_exchange_rate()
        if rate:
            self.jpy_rate = rate

        thread = threading.Thread(target=self.exchange_rate_loop, daemon=True)
        thread.start()

    def on_ws_message(self, ws, message):
        """WebSocketメッセージ受信時"""
        try:
            data = json.loads(message)
            stream = data.get("stream", "")
            trade_data = data.get("data", {})
            price = float(trade_data.get("p", 0))

            # どのコインのデータか判定
            for coin, info in COINS.items():
                if info["stream"] in stream:
                    self.prices[coin]["prev_usd"] = self.prices[coin]["usd"]
                    self.prices[coin]["usd"] = price
                    self.update_candle(coin, price)
                    break

            self.root.after(0, self.update_display)
        except Exception as e:
            print(f"メッセージ処理エラー: {e}")

    def on_ws_error(self, ws, error):
        """WebSocketエラー時"""
        print(f"WebSocketエラー: {error}")
        self.connected = False
        self.root.after(0, lambda: self.status_label.config(
            text="○ 再接続中...", fg="#ff4444"
        ))

    def on_ws_close(self, ws, close_status_code, close_msg):
        """WebSocket切断時"""
        self.connected = False
        if self.running:
            self.root.after(0, lambda: self.status_label.config(
                text="○ 再接続中...", fg="#f39c12"
            ))
            threading.Timer(3.0, self.start_websocket).start()

    def on_ws_open(self, ws):
        """WebSocket接続時"""
        self.connected = True
        self.root.after(0, lambda: self.status_label.config(
            text="● リアルタイム接続中", fg="#00ff88"
        ))

    def websocket_thread(self):
        """WebSocket接続スレッド"""
        if not WEBSOCKET_AVAILABLE:
            self.root.after(0, lambda: self.status_label.config(
                text="websocket-client未インストール", fg="#ff4444"
            ))
            return

        # 複合ストリームURL
        streams = "/".join([f"{info['stream']}@trade" for info in COINS.values()])
        url = f"wss://stream.binance.com:9443/stream?streams={streams}"

        websocket.enableTrace(False)
        self.ws = websocket.WebSocketApp(
            url,
            on_message=self.on_ws_message,
            on_error=self.on_ws_error,
            on_close=self.on_ws_close,
            on_open=self.on_ws_open
        )
        self.ws.run_forever()

    def start_websocket(self):
        """WebSocket接続を開始"""
        if not self.running:
            return
        thread = threading.Thread(target=self.websocket_thread, daemon=True)
        thread.start()

    def update_display(self):
        """UIを更新"""
        self.update_price_display()
        self.update_portfolio_display()
        self.update_chart()
        self.time_label.config(text=f"最終更新: {datetime.now().strftime('%H:%M:%S')}")

    def on_close(self):
        """アプリ終了時の処理"""
        self.running = False
        if self.ws:
            self.ws.close()
        self.root.destroy()


class TradeDialog(tk.Toplevel):
    """取引ダイアログ"""
    def __init__(self, parent, title, price_info, available_info, max_amount, coin, execute_callback):
        super().__init__(parent)
        self.title(title)
        self.geometry("320x220")
        self.configure(bg="#1a1a2e")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.max_amount = max_amount
        self.coin = coin
        self.execute_callback = execute_callback

        # 価格情報
        tk.Label(
            self,
            text=price_info,
            font=("Helvetica", 11),
            fg="#ffffff",
            bg="#1a1a2e"
        ).pack(pady=10)

        tk.Label(
            self,
            text=available_info,
            font=("Helvetica", 10),
            fg="#888888",
            bg="#1a1a2e"
        ).pack()

        # 数量入力
        input_frame = tk.Frame(self, bg="#1a1a2e")
        input_frame.pack(pady=15)

        tk.Label(
            input_frame,
            text=f"数量 ({coin}):",
            font=("Helvetica", 10),
            fg="#888888",
            bg="#1a1a2e"
        ).pack(side=tk.LEFT, padx=5)

        default_val = "0.001" if coin == "BTC" else "0.01" if coin in ["ETH", "SOL"] else "10"
        self.amount_var = tk.StringVar(value=default_val)
        self.amount_entry = tk.Entry(
            input_frame,
            textvariable=self.amount_var,
            font=("Helvetica", 12),
            width=15,
            bg="#2a2a3e",
            fg="#ffffff",
            insertbackground="#ffffff"
        )
        self.amount_entry.pack(side=tk.LEFT)

        # クイックボタン
        quick_frame = tk.Frame(self, bg="#1a1a2e")
        quick_frame.pack(pady=5)

        for pct in [25, 50, 75, 100]:
            btn = tk.Button(
                quick_frame,
                text=f"{pct}%",
                font=("Helvetica", 9),
                fg="#ffffff",
                bg="#2a2a3e",
                activebackground="#3a3a4e",
                width=4,
                command=lambda p=pct: self.set_percentage(p)
            )
            btn.pack(side=tk.LEFT, padx=2)

        # 実行ボタン
        button_frame = tk.Frame(self, bg="#1a1a2e")
        button_frame.pack(pady=15)

        is_buy = "購入" in title
        btn_color = "#00aa55" if is_buy else "#cc3333"

        tk.Button(
            button_frame,
            text="実行",
            font=("Helvetica", 11, "bold"),
            fg="#ffffff",
            bg=btn_color,
            width=8,
            command=self.execute
        ).pack(side=tk.LEFT, padx=10)

        tk.Button(
            button_frame,
            text="キャンセル",
            font=("Helvetica", 11),
            fg="#ffffff",
            bg="#555555",
            width=8,
            command=self.destroy
        ).pack(side=tk.LEFT, padx=10)

        self.amount_entry.focus_set()
        self.amount_entry.select_range(0, tk.END)

    def set_percentage(self, pct):
        """パーセンテージで数量を設定"""
        amount = self.max_amount * (pct / 100)
        self.amount_var.set(f"{amount:.8f}")

    def execute(self):
        """取引を実行"""
        try:
            amount = float(self.amount_var.get())
            if amount <= 0:
                messagebox.showerror("エラー", "数量は0より大きい値を入力してください")
                return
            if amount > self.max_amount:
                messagebox.showerror("エラー", "数量が上限を超えています")
                return

            if self.execute_callback(amount):
                self.destroy()
        except ValueError:
            messagebox.showerror("エラー", "有効な数値を入力してください")


def main():
    if not WEBSOCKET_AVAILABLE:
        print("\n" + "="*50)
        print("websocket-client をインストールしてください:")
        print("  pip install websocket-client")
        print("="*50 + "\n")

    root = tk.Tk()
    app = CryptoPriceApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
