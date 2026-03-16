import asyncio
import logging
import os
from dotenv import load_dotenv
from scanner import BSCScanner
from telegram_bot import TelegramAlerter

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("bot.log", encoding="utf-8")
    ]
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────
# 🔧 配置区
# ─────────────────────────────────────────
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "你的BotToken")
TELEGRAM_CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID",   "7592571470")

# 🚨 涨幅报警阈值（百分比）
ALERT_THRESHOLDS = [
    float(os.getenv("ALERT_THRESHOLD_1", 50)),
    float(os.getenv("ALERT_THRESHOLD_2", 100)),
    float(os.getenv("ALERT_THRESHOLD_3", 200)),
]

SCAN_INTERVAL   = int(os.getenv("SCAN_INTERVAL", 3))      # 扫链间隔（秒）
PRICE_INTERVAL  = 6                                        # 价格更新间隔（秒）
STATUS_INTERVAL = 3600                                      # 状态报告间隔（秒）
# ─────────────────────────────────────────


async def monitor_prices(scanner: BSCScanner, alerter: TelegramAlerter):
    """持续监控已追踪代币的价格和 Bonding Curve 状态"""
    while True:
        try:
            updated_tokens = scanner.update_prices()

            for token in updated_tokens:
                address = token["address"].lower()

                # 毕业通知（只发一次）
                if token.get("liquidity_added") and not token.get("graduation_alerted"):
                    token["graduation_alerted"] = True
                    logger.info(f"🎓 {token['symbol']} 毕业！进入 PancakeSwap")
                    await alerter.send_graduation_alert(token)

                # 涨幅报警
                gain = scanner.calculate_gain(token)
                if gain > 0:
                    for threshold in sorted(ALERT_THRESHOLDS):
                        if gain >= threshold and threshold not in token["alerted_thresholds"]:
                            token["alerted_thresholds"].add(threshold)
                            logger.info(f"🚨 {token['symbol']} 涨幅 {gain:.1f}% 触发 {threshold}% 阈值")
                            await alerter.send_pump_alert(token, gain, threshold)

        except Exception as e:
            logger.error(f"价格监控出错: {e}")

        await asyncio.sleep(PRICE_INTERVAL)


async def scan_new_tokens(scanner: BSCScanner, alerter: TelegramAlerter):
    """持续扫描 Four.meme 新上线代币"""
    scan_count = 0
    last_status_time = asyncio.get_event_loop().time()

    while True:
        try:
            scan_count += 1
            logger.info(f"🔍 第 {scan_count} 次扫链... (追踪中: {len(scanner.known_tokens)} 个代币)")

            new_tokens = scanner.scan_new_tokens()

            for token in new_tokens:
                logger.info(f"👀 静默追踪: {token['symbol']} | CA: {token['address']}")
                

            # 每小时发状态报告
            now = asyncio.get_event_loop().time()
            if now - last_status_time > STATUS_INTERVAL:
                last_status_time = now
                await alerter.send_status(len(scanner.known_tokens), scan_count)

        except Exception as e:
            logger.error(f"扫链出错: {e}")

        await asyncio.sleep(SCAN_INTERVAL)


async def main():
    logger.info("🚀 BSC Four.meme 狙击 Bot 启动中...")

    scanner = BSCScanner(min_mc=0, max_mc=999_999_999)  # 捕捉所有 Four.meme 新币
    alerter = TelegramAlerter(token=TELEGRAM_BOT_TOKEN, chat_id=TELEGRAM_CHAT_ID)

    await alerter.send_startup(
        min_mc=0,
        max_mc=999_999_999,
        thresholds=ALERT_THRESHOLDS
    )

    logger.info(f"🚨 报警阈值: {ALERT_THRESHOLDS}")
    logger.info(f"⏱️  扫描间隔: {SCAN_INTERVAL}s")

    # 并行运行扫链 + 价格监控
    await asyncio.gather(
        scan_new_tokens(scanner, alerter),
        monitor_prices(scanner, alerter),
    )


if __name__ == "__main__":
    asyncio.run(main())