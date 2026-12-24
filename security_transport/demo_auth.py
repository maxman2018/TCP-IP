"""公開、非機密的合成測試帳密；絕不可當成正式認證資料。

只由 local Mock、loopback TLS 展示及獨立合成服務使用。
B105 對固定測試密碼的警告有意保留；不使用 nosec 或全域規則排除。
"""

DEMO_ACCOUNT = "demo"
DEMO_PASSWORD = "demo"


def matches_demo_credentials(account, password):
    """純合成資料比對，不是正式密碼驗證器。"""
    return account == DEMO_ACCOUNT and password == DEMO_PASSWORD
