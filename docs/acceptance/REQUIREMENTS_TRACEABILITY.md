# 課程需求追溯矩陣（候選）

[驗收入口](README.md)

| ID | 需求 | 實作／證據 | 判定 |
| --- | --- | --- | --- |
| T1 | 註冊、登入、登出 | server/cogs/login_signup/authr.py、MySQL、[整合](../../client/NONCHAT_INTEGRATION.md) | PASS_LIMITED |
| T2 | TCP/IP 或 Python 知識查詢 | client/knowledge_candidate.py、SQLite、同上整合 | PASS_LIMITED |
| T3 | 真實 TCP 即時聊天室 | server/cogs/chat/chatroom.py、client/chat_tls_candidate.py | PENDING_INTEGRATION |
| T4 | 密碼生成器 | server/cogs/crypto/crypto.py、client/crypto_adapter.py、同上整合 | PASS_LIMITED |
| D1 | 展示與啟停 | [展示指南](../DEMO_GUIDE.md) | NOT_RUN：正式 Windows |
| D2 | 完整交付 | [發布計畫](../RELEASE_PLAN.md) | NOT_RELEASED |

D1/D2 為專案交付目標，非宣稱教授明訂評分項目。真實整合固定 ff11a1ccdb37040af4839ae11ffe22746f0f2cac；瀏覽器 E2E 為 Preview。正式課程文件核對待辦，原始附件保留於 school tips/，未核准公開再散布。
