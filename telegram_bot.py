import logging
from telegram import Bot
from telegram.constants import ParseMode
from telegram.error import TelegramError

logger = logging.getLogger(__name__)


def make_progress_bar(progress: float, length: int = 10) -> str:
    """生成 Bonding Curve 进度条"""
    filled = int(progress / 100 * length)
    bar    = "█" * filled + "░" * (length - filled)
    return f"[{bar}] {progress:.1f}%"


class TelegramAlerter:
    def __init__(self, token: str, chat_id: str):
        self.bot     = Bot(token=token)
        self.chat_id = chat_id

    async def send_new_token_alert(self, token: dict):
        """发送新币发现通知（含 Bonding Curve）"""
        symbol    = token.get("symbol", "Unknown")
        name      = token.get("name", "Unknown")
        address   = token.get("address", "")
        creator   = token.get("creator", "")
        price     = token.get("price_usd", 0)
        mc        = token.get("market_cap", 0)
        progress  = token.get("bc_progress", 0)
        raised    = token.get("bc_raised_bnb", 0)
        max_bnb   = token.get("bc_max_bnb", 24)
        graduated = token.get("liquidity_added", False)

        four_meme_url  = token.get("four_meme_url",   f"https://four.meme/token/{address}")
        bscscan_url    = token.get("bscscan_url",     f"https://bscscan.com/token/{address}")
        dexscreener_url= token.get("dexscreener_url", f"https://dexscreener.com/bsc/{address}")

        # 状态标签
        if graduated:
            status = "🎓 已毕业 → PancakeSwap"
        else:
            status = f"📈 内盘交易中"

        # 进度条
        progress_bar = make_progress_bar(progress)

        # 价格行（可能还没有）
        price_line = f"💰 价格: `${price:.8f}`\n" if price > 0 else "💰 价格: `暂无数据`\n"
        mc_line    = f"📊 市值: `${mc:,.0f}`\n"   if mc > 0    else ""

        message = (
            f"🆕 *新币发现！*\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🪙 *{symbol}* ({name})\n"
            f"📋 CA: `{address}`\n"
            f"👤 Creator: `{creator[:8]}...{creator[-4:]}`\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{price_line}"
            f"{mc_line}"
            f"🔥 Bonding Curve:\n"
            f"   {progress_bar}\n"
            f"   💎 已筹: `{raised:.3f}` / `{max_bnb:.0f}` BNB\n"
            f"   {status}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔗 [Four\\.meme]({four_meme_url}) \\| "
            f"[DexScreener]({dexscreener_url}) \\| "
            f"[BSCScan]({bscscan_url})\n"
        )

        await self._send(message)

    async def send_pump_alert(self, token: dict, gain_pct: float, threshold: float):
        """发送拉升预警"""
        symbol        = token.get("symbol", "Unknown")
        address       = token.get("address", "")
        current_price = token.get("price_usd", 0)
        initial_price = token.get("initial_price", 0)
        mc            = token.get("market_cap", 0)
        progress      = token.get("bc_progress", 0)
        raised        = token.get("bc_raised_bnb", 0)
        max_bnb       = token.get("bc_max_bnb", 24)
        graduated     = token.get("liquidity_added", False)

        four_meme_url  = token.get("four_meme_url",   f"https://four.meme/token/{address}")
        dexscreener_url= token.get("dexscreener_url", f"https://dexscreener.com/bsc/{address}")
        bscscan_url    = token.get("bscscan_url",     f"https://bscscan.com/token/{address}")

        if gain_pct >= 200:
            emoji, level = "🚀🚀🚀", "爆拉！！"
        elif gain_pct >= 100:
            emoji, level = "🚀🚀", "大涨！"
        else:
            emoji, level = "🚀", "上涨"

        progress_bar = make_progress_bar(progress)
        stage = "🎓 已毕业 PancakeSwap" if graduated else "🔥 内盘进行中"

        message = (
            f"{emoji} *拉升预警 \\- {level}*\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🪙 *{symbol}*\n"
            f"📋 CA: `{address}`\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📈 涨幅: `+{gain_pct:.1f}%`\n"
            f"💰 当前价: `${current_price:.8f}`\n"
            f"🏁 初始价: `${initial_price:.8f}`\n"
            f"📊 市值: `${mc:,.0f}`\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔥 Bonding Curve:\n"
            f"   {progress_bar}\n"
            f"   💎 已筹: `{raised:.3f}` / `{max_bnb:.0f}` BNB\n"
            f"   {stage}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔗 [Four\\.meme]({four_meme_url}) \\| "
            f"[DexScreener]({dexscreener_url}) \\| "
            f"[BSCScan]({bscscan_url})\n"
        )

        await self._send(message)

    async def send_graduation_alert(self, token: dict):
        """发送毕业通知（Bonding Curve 完成，进入 PancakeSwap）"""
        symbol  = token.get("symbol", "Unknown")
        address = token.get("address", "")
        raised  = token.get("bc_raised_bnb", 0)

        dexscreener_url = token.get("dexscreener_url", f"https://dexscreener.com/bsc/{address}")
        bscscan_url     = token.get("bscscan_url",     f"https://bscscan.com/token/{address}")

        message = (
            f"🎓 *毕业通知！*\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🪙 *{symbol}*\n"
            f"📋 CA: `{address}`\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"✅ Bonding Curve 完成\n"
            f"💎 共筹: `{raised:.3f}` BNB\n"
            f"🏦 流动性已注入 PancakeSwap\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔗 [DexScreener]({dexscreener_url}) \\| [BSCScan]({bscscan_url})\n"
        )

        await self._send(message)

    async def send_status(self, tracked_count: int, scan_count: int):
        """每小时状态报告"""
        message = (
            f"📡 *Bot 状态报告*\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔍 扫描次数: `{scan_count}`\n"
            f"👁 追踪代币: `{tracked_count}` 个\n"
            f"✅ Bot 运行正常"
        )
        await self._send(message)

    async def send_startup(self, min_mc: float, max_mc: float, thresholds: list):
        """启动通知"""
        thresholds_str = " / ".join([f"\\+{t:.0f}%" for t in thresholds])
        message = (
            f"✅ *BSC 狙击 Bot 已启动\\!*\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🌐 链: BSC \\(BNB Chain\\)\n"
            f"🚀 来源: Four\\.meme\n"
            f"🚨 预警阈值: `{thresholds_str}`\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔍 开始扫链中\\.\\.\\."
        )
        await self._send(message)

    async def _send(self, message: str):
        try:
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode=ParseMode.MARKDOWN_V2,
                disable_web_page_preview=True
            )
        except TelegramError as e:
            logger.error(f"Telegram 发送失败: {e}")
            # 降级用纯文本重发
            try:
                plain = message.replace("*", "").replace("`", "").replace("\\", "")
                await self.bot.send_message(
                    chat_id=self.chat_id,
                    text=plain,
                    disable_web_page_preview=True
                )
            except Exception as e2:
                logger.error(f"纯文本发送也失败: {e2}")