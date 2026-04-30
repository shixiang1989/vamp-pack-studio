from __future__ import annotations
from dataclasses import asdict, dataclass, field
from typing import Any
import json

@dataclass
class DataMapping:
    source: str
    target: str
    def to_dict(self) -> dict[str, str]:
        return {"source": self.source, "target": self.target}
    @staticmethod
    def from_dict(data: dict[str, Any]) -> "DataMapping":
        return DataMapping(source=data.get("source", ""), target=data.get("target", ""))

@dataclass
class SigningConfig:
    enabled: bool = False
    target_platform: str = ""
    sign_tool_path: str = ""
    certificate_path: str = ""
    certificate_password: str = ""
    timestamp_server: str = ""
    developer_id: str = ""
    entitlements_path: str = ""
    notarization_enabled: bool = False
    apple_id: str = ""
    apple_team_id: str = ""
    apple_app_password: str = ""
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
    @staticmethod
    def from_dict(data: dict[str, Any] | None) -> "SigningConfig":
        data = data or {}
        defaults = SigningConfig()
        return SigningConfig(**{k: data.get(k, getattr(defaults, k)) for k in defaults.__dict__.keys()})

@dataclass
class BuildConfig:
    profile_name: str = "Default"
    project_name: str = ""
    project_root: str = ""
    entry_file: str = ""
    python_path: str = ""
    engine: str = "pyinstaller"
    target_platform: str = "windows"
    target_arch: str = "default"
    output_dir: str = ""
    app_name: str = ""
    icon_path: str = ""
    console: bool = True
    onefile: bool = True
    standalone: bool = True
    clean: bool = True
    noconfirm: bool = True
    compiler: str = ""
    lto: bool = False
    plugins: list[str] = field(default_factory=list)
    hidden_imports: list[str] = field(default_factory=list)
    exclude_modules: list[str] = field(default_factory=list)
    data_files: list[DataMapping] = field(default_factory=list)
    binary_files: list[DataMapping] = field(default_factory=list)
    custom_args: list[str] = field(default_factory=list)
    auto_install_deps: bool = True
    persist_secrets: bool = False
    signing: SigningConfig = field(default_factory=SigningConfig)

    def to_payload(self) -> str:
        payload = asdict(self)
        payload["data_files"] = [x.to_dict() for x in self.data_files]
        payload["binary_files"] = [x.to_dict() for x in self.binary_files]
        if not self.persist_secrets:
            payload["signing"]["certificate_password"] = ""
            payload["signing"]["apple_app_password"] = ""
        return json.dumps(payload, ensure_ascii=False, indent=2)

    @staticmethod
    def from_payload(payload: str) -> "BuildConfig":
        data = json.loads(payload) if payload else {}
        cfg = BuildConfig()
        for key, value in data.items():
            if key == "data_files":
                cfg.data_files = [DataMapping.from_dict(x) for x in value or []]
            elif key == "binary_files":
                cfg.binary_files = [DataMapping.from_dict(x) for x in value or []]
            elif key == "signing":
                cfg.signing = SigningConfig.from_dict(value)
            elif hasattr(cfg, key):
                setattr(cfg, key, value)
        return cfg
