import logging
import requests
from web3 import Web3
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────
# Four.meme 合约地址
# ─────────────────────────────────────────
FOUR_MEME_CONTRACT = "0x5c952063c7fc8610FFDB798152D69F0B9550762b"

# ✅ 正确签名（通过暴力测试确认）：
# TokenCreate(address,address,uint256,string,string,uint256,uint256,uint256)
# Topic: 0x396d5e902b675b032348d3d2e9517ee8f0c4a926603fbc075d3d282ff00cad20
FOUR_MEME_ABI = [
    {
        "anonymous": False,
        "inputs": [
            {"indexed": False, "name": "creator",     "type": "address"},
            {"indexed": False, "name": "token",       "type": "address"},
            {"indexed": False, "name": "requestId",   "type": "uint256"},
            {"indexed": False, "name": "name",        "type": "string"},
            {"indexed": False, "name": "symbol",      "type": "string"},
            {"indexed": False, "name": "totalSupply", "type": "uint256"},
            {"indexed": False, "name": "launchTime",  "type": "uint256"},
            {"indexed": False, "name": "launchFee",   "type": "uint256"},
        ],
        "name": "TokenCreate",
        "type": "event",
    },
    # ── 函数：查询代币信息（含 Bonding Curve）──
    {
        "inputs": [{"internalType": "address", "name": "token", "type": "address"}],
        "name": "getTokenInfo",
        "outputs": [
            {"internalType": "uint256", "name": "version",        "type": "uint256"},
            {"internalType": "address", "name": "tokenManager",   "type": "address"},
            {"internalType": "address", "name": "quote",          "type": "address"},
            {"internalType": "uint256", "name": "lastPrice",      "type": "uint256"},
            {"internalType": "uint256", "name": "tradingFeeRate", "type": "uint256"},
            {"internalType": "uint256", "name": "minTradingFee",  "type": "uint256"},
            {"internalType": "uint256", "name": "launchTime",     "type": "uint256"},
            {"internalType": "uint256", "name": "offers",         "type": "uint256"},
            {"internalType": "uint256", "name": "maxOffers",      "type": "uint256"},
            {"internalType": "uint256", "name": "funds",          "type": "uint256"},
            {"internalType": "uint256", "name": "maxFunds",       "type": "uint256"},
            {"internalType": "bool",    "name": "liquidityAdded", "type": "bool"},
        ],
        "stateMutability": "view",
        "type": "function",
    },
]

# BSC 公共 RPC（支持 eth_getLogs，免费）
BSC_RPC_URLS = [
    "https://rpc.ankr.com/bsc",
    "https://bsc.publicnode.com",
    "https://binance.llamarpc.com",
    "https://bsc-dataseed.binance.org/",
]

MAX_BLOCKS_PER_SCAN = 10

# ✅ 正确的 TokenCreate 事件 Topic（硬编码，避免签名错误）
TOKEN_CREATE_TOPIC = "0x396d5e902b675b032348d3d2e9517ee8f0c4a926603fbc075d3d282ff00cad20"


class BSCScanner:
    def __init__(self, min_mc: float, max_mc: float):
        self.min_mc = min_mc
        self.max_mc = max_mc
        self.known_tokens = {}
        self.last_block = 0
        self.w3 = self._connect_rpc()
        self.contract = self.w3.eth.contract(
            address=Web3.to_checksum_address(FOUR_MEME_CONTRACT),
            abi=FOUR_MEME_ABI
        )

    # ──────────────────────────────────────
    # RPC 连接
    # ──────────────────────────────────────
    def _connect_rpc(self) -> Web3:
        for rpc in BSC_RPC_URLS:
            try:
                w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 10}))
                if w3.is_connected():
                    logger.info(f"✅ 已连接 BSC RPC: {rpc}")
                    return w3
            except Exception as e:
                logger.warning(f"RPC 连接失败 {rpc}: {e}")
        raise ConnectionError("❌ 所有 BSC RPC 节点连接失败！")

    def _reconnect(self):
        try:
            self.w3 = self._connect_rpc()
            self.contract = self.w3.eth.contract(
                address=Web3.to_checksum_address(FOUR_MEME_CONTRACT),
                abi=FOUR_MEME_ABI
            )
        except Exception as e:
            logger.error(f"重连 RPC 失败: {e}")

    # ──────────────────────────────────────
    # 扫描新币
    # ──────────────────────────────────────
    def scan_new_tokens(self) -> list:
        new_tokens = []
        try:
            latest_block = self.w3.eth.block_number

            if self.last_block == 0:
                self.last_block = latest_block - 3

            if latest_block <= self.last_block:
                return []

            to_block = min(latest_block, self.last_block + MAX_BLOCKS_PER_SCAN)

            raw_logs = self.w3.eth.get_logs({
                "fromBlock": self.last_block + 1,
                "toBlock":   to_block,
                "address":   Web3.to_checksum_address(FOUR_MEME_CONTRACT),
                "topics":    [TOKEN_CREATE_TOPIC]  # ✅ 用硬编码的正确 Topic
            })

            logs = [
                self.contract.events.TokenCreate().process_log(l)
                for l in raw_logs
            ]

            self.last_block = to_block

            for log in logs:
                args          = log["args"]
                token_address = args["token"]
                symbol        = args["symbol"]
                name          = args["name"]
                creator       = args["creator"]
                tx_hash       = log["transactionHash"].hex()
                addr_lower    = token_address.lower()

                if addr_lower in self.known_tokens:
                    continue

                logger.info(f"🆕 Four.meme 新币: {symbol} ({name})")
                logger.info(f"   CA: {token_address}")
                logger.info(f"   Creator: {creator}")

                bc = self.get_bonding_curve(token_address)

                token_info = {
                    "address":            token_address,
                    "symbol":             symbol,
                    "name":               name,
                    "creator":            creator,
                    "tx_hash":            tx_hash,
                    "price_usd":          bc.get("price_usd", 0),
                    "initial_price":      bc.get("price_usd", 0),
                    "market_cap":         bc.get("market_cap", 0),
                    "initial_market_cap": bc.get("market_cap", 0),
                    "bc_progress":        bc.get("progress", 0),
                    "bc_raised_bnb":      bc.get("raised_bnb", 0),
                    "bc_max_bnb":         bc.get("max_bnb", 24),
                    "liquidity_added":    bc.get("liquidity_added", False),
                    "graduation_alerted": False,
                    "platform":           "Four.meme",
                    "four_meme_url":      f"https://four.meme/token/{token_address}",
                    "bscscan_url":        f"https://bscscan.com/token/{token_address}",
                    "dexscreener_url":    f"https://dexscreener.com/bsc/{token_address}",
                    "created_at":         datetime.now(timezone.utc).isoformat(),
                    "alerted_thresholds": set(),
                }

                self.known_tokens[addr_lower] = token_info
                new_tokens.append(token_info)

        except Exception as e:
            logger.error(f"扫链出错: {e}")
            self._reconnect()

        return new_tokens

    # ──────────────────────────────────────
    # 获取 Bonding Curve 数据
    # ──────────────────────────────────────
    def get_bonding_curve(self, token_address: str) -> dict:
        try:
            info = self.contract.functions.getTokenInfo(
                Web3.to_checksum_address(token_address)
            ).call()

            (version, token_manager, quote, last_price,
             fee_rate, min_fee, launch_time,
             offers, max_offers, funds, max_funds, liquidity_added) = info

            raised_bnb = funds / (10 ** 18)
            max_bnb    = max_funds / (10 ** 18)

            if max_offers > 0:
                progress = round((1 - offers / max_offers) * 100, 2)
            else:
                progress = 0

            price_bnb     = last_price / (10 ** 18) if last_price > 0 else 0
            bnb_price_usd = self._get_bnb_price()
            price_usd     = price_bnb * bnb_price_usd
            market_cap    = (max_offers / (10 ** 18)) * price_usd if price_usd > 0 else 0

            return {
                "progress":        progress,
                "raised_bnb":      raised_bnb,
                "max_bnb":         max_bnb,
                "price_bnb":       price_bnb,
                "price_usd":       price_usd,
                "market_cap":      market_cap,
                "liquidity_added": liquidity_added,
            }

        except Exception as e:
            logger.debug(f"getTokenInfo 失败 {token_address}: {e}")
            return {
                "progress": 0, "raised_bnb": 0, "max_bnb": 24,
                "price_bnb": 0, "price_usd": 0,
                "market_cap": 0, "liquidity_added": False,
            }

    # ──────────────────────────────────────
    # 更新价格
    # ──────────────────────────────────────
    def update_prices(self) -> list:
        updated = []

        for address, token in list(self.known_tokens.items()):
            try:
                if token.get("liquidity_added"):
                    pair_info = self._get_price_from_dexscreener(address)
                    if pair_info and pair_info["price_usd"] > 0:
                        if token["initial_price"] == 0:
                            token["initial_price"] = pair_info["price_usd"]
                        token["price_usd"]  = pair_info["price_usd"]
                        token["market_cap"] = pair_info["market_cap"]
                        updated.append(token)
                else:
                    bc = self.get_bonding_curve(address)

                    if bc["price_usd"] > 0:
                        if token["initial_price"] == 0:
                            token["initial_price"] = bc["price_usd"]
                            logger.info(f"📌 {token['symbol']} 初始价格: ${bc['price_usd']:.8f}")
                        token["price_usd"]  = bc["price_usd"]
                        token["market_cap"] = bc["market_cap"]

                    token["bc_progress"]     = bc["progress"]
                    token["bc_raised_bnb"]   = bc["raised_bnb"]
                    token["liquidity_added"] = bc["liquidity_added"]

                    if bc["liquidity_added"]:
                        logger.info(f"🎓 {token['symbol']} 已毕业！")

                    updated.append(token)

            except Exception as e:
                logger.error(f"更新失败 {address}: {e}")

        return updated

    # ──────────────────────────────────────
    # 工具函数
    # ──────────────────────────────────────
    def calculate_gain(self, token: dict) -> float:
        initial = token.get("initial_price", 0)
        current = token.get("price_usd", 0)
        if initial <= 0 or current <= 0:
            return 0
        return ((current - initial) / initial) * 100

    def _get_bnb_price(self) -> float:
        try:
            resp = requests.get(
                "https://api.dexscreener.com/latest/dex/tokens/0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c",
                timeout=5
            )
            if resp.status_code == 200:
                pairs = resp.json().get("pairs", [])
                if pairs:
                    return float(pairs[0].get("priceUsd", 600) or 600)
        except:
            pass
        return 600

    def _get_price_from_dexscreener(self, token_address: str) -> dict | None:
        try:
            resp = requests.get(
                f"https://api.dexscreener.com/latest/dex/tokens/{token_address}",
                timeout=8
            )
            if resp.status_code != 200:
                return None

            pairs = resp.json().get("pairs", [])
            if not pairs:
                return None

            bsc_pairs = [p for p in pairs if p.get("chainId") == "bsc"]
            pool = bsc_pairs if bsc_pairs else pairs
            best = max(pool, key=lambda x: float(x.get("liquidity", {}).get("usd", 0) or 0))

            return {
                "price_usd":     float(best.get("priceUsd", 0) or 0),
                "market_cap":    float(best.get("marketCap", 0) or best.get("fdv", 0) or 0),
                "liquidity_usd": float(best.get("liquidity", {}).get("usd", 0) or 0),
                "url":           best.get("url", ""),
            }
        except Exception as e:
            logger.debug(f"DexScreener 查询失败 {token_address}: {e}")
            return None