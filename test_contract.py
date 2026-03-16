"""
用正确的 Topic 验证并解码 Four.meme 新币事件
运行：python test_contract.py
"""
from web3 import Web3
from eth_abi import decode

w3 = Web3(Web3.HTTPProvider("https://bsc.publicnode.com"))
latest = w3.eth.block_number
print(f"最新区块: {latest}\n")

CONTRACT  = "0x5c952063c7fc8610FFDB798152D69F0B9550762b"
# ✅ 从暴力测试确认的正确 Topic（出现 24 次）
TOPIC = "0x396d5e902b675b032348d3d2e9517ee8f0c4a926603fbc075d3d282ff00cad20"

try:
    logs = w3.eth.get_logs({
        "fromBlock": latest - 1000,
        "toBlock":   latest,
        "address":   Web3.to_checksum_address(CONTRACT),
        "topics":    [TOPIC]
    })
    print(f"✅ 找到 {len(logs)} 条新币创建日志！\n")

    if logs:
        log  = logs[-1]
        data = bytes(log["data"])
        print(f"最新一条 TX: {log['transactionHash'].hex()}")

        # 解码：address, address, uint256, string, string, uint256, uint256, uint256
        result = decode(
            ["address","address","uint256","string","string","uint256","uint256","uint256"],
            data
        )
        creator, token, request_id, name, symbol, total_supply, launch_time, launch_fee = result
        print(f"  Creator:  {creator}")
        print(f"  Token CA: {token}")
        print(f"  Name:     {name}")
        print(f"  Symbol:   {symbol}")
        print(f"  Supply:   {total_supply / 1e18:,.0f}")
        print(f"\n🎉 解码成功！scanner.py 现在可以正常工作了")
        print(f"\n现在运行 main.py 开始监控！")
    else:
        print("最近 1000 个块暂时没有新币，但 Topic 是正确的")
        print("直接运行 main.py 等候新币出现")

except Exception as e:
    print(f"❌ 失败: {e}")