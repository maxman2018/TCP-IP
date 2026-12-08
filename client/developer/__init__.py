"""DEV-001：本機被動診斷子系統。

不依賴 HTML/CSS、不主動連線、不保存帳密或封包。
只有顯式啟用的本機開發環境才會註冊診斷 Blueprint。
"""
from time import monotonic
from .metrics import ObservationBuffer
from .routes import developer


def init_developer(app):
    """每個 Flask instance 持有自己的有限觀測緩衝區。"""
    if app.config["DEVELOPER_MODE"] and app.config["WEB_PROFILE"] == "local":
        app.extensions["developer_observations"] = ObservationBuffer(
            app.config["DEVELOPER_LOG_LIMIT"]
        )
        app.extensions["developer_started"] = monotonic()
        app.register_blueprint(developer)
