from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from dotenv import load_dotenv

APP_NAME = "电销客户调研与话术助手"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"
LOCAL_SETTINGS_PATH = PROJECT_ROOT / "settings.local.json"


@dataclass(slots=True)
class AppSettings:
    tavily_api_key: str = ""
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    output_dir: str = "outputs"
    request_timeout: int = 60
    max_retries: int = 2

    @property
    def resolved_output_dir(self) -> Path:
        path = Path(self.output_dir).expanduser()
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path.resolve()

    def validate_for_research(self) -> list[str]:
        missing: list[str] = []
        if not self.tavily_api_key.strip():
            missing.append("Tavily API Key")
        if not self.deepseek_api_key.strip():
            missing.append("DeepSeek API Key")
        return missing


class SettingsStore:
    """Loads environment defaults and persists user settings locally.

    Secrets are stored in the git-ignored .env file. Non-secret preferences are
    mirrored in settings.local.json so the application remains easy to inspect.
    """

    def __init__(self, env_path: Path = ENV_PATH, local_path: Path = LOCAL_SETTINGS_PATH):
        self.env_path = env_path
        self.local_path = local_path

    def load(self) -> AppSettings:
        load_dotenv(self.env_path, override=True)
        local: dict[str, object] = {}
        if self.local_path.exists():
            try:
                local = json.loads(self.local_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                local = {}
        return AppSettings(
            tavily_api_key=os.getenv("TAVILY_API_KEY", ""),
            deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", ""),
            deepseek_base_url=str(local.get("deepseek_base_url") or os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")),
            deepseek_model=str(local.get("deepseek_model") or os.getenv("DEEPSEEK_MODEL", "deepseek-chat")),
            output_dir=str(local.get("output_dir") or os.getenv("OUTPUT_DIR", "outputs")),
            request_timeout=int(local.get("request_timeout", 60)),
            max_retries=int(local.get("max_retries", 2)),
        )

    def save(self, settings: AppSettings) -> None:
        self.env_path.parent.mkdir(parents=True, exist_ok=True)
        env_lines = [
            f"TAVILY_API_KEY={self._env_value(settings.tavily_api_key)}",
            f"DEEPSEEK_API_KEY={self._env_value(settings.deepseek_api_key)}",
            f"DEEPSEEK_BASE_URL={self._env_value(settings.deepseek_base_url)}",
            f"DEEPSEEK_MODEL={self._env_value(settings.deepseek_model)}",
            f"OUTPUT_DIR={self._env_value(settings.output_dir)}",
        ]
        self.env_path.write_text("\n".join(env_lines) + "\n", encoding="utf-8")
        public_settings = asdict(settings)
        public_settings.pop("tavily_api_key", None)
        public_settings.pop("deepseek_api_key", None)
        self.local_path.write_text(
            json.dumps(public_settings, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        settings.resolved_output_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _env_value(value: str) -> str:
        escaped = str(value).replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'

