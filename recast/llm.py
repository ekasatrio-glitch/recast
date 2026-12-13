"""Bounded, cancellable HTTP client for the local llama.cpp router."""

from __future__ import annotations

import configparser
import hashlib
import http.client
import json
import os
from pathlib import Path
import socket
import threading
import time
import sys
from urllib.parse import urlencode, urlparse

from .contracts import validate
from .medical_messages import chat_messages
from .model_identity import file_sha256, trained_models

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_URL = "http://127.0.0.1:8017"


class ModelError(RuntimeError):
    pass


class Cancelled(ModelError):
    pass


class ModelMismatch(ModelError):
    pass


class RouterError(ModelError):
    pass


def _preset() -> tuple[Path, configparser.ConfigParser]:
    config = configparser.ConfigParser(interpolation=None)
    paths = [Path(os.environ["RECAST_CONFIG"])] if os.environ.get("RECAST_CONFIG") else [ROOT / "config" / "models.ini", Path(sys.prefix) / "share" / "recast" / "config" / "models.ini"]
    config_path = next((path for path in paths if path.is_file()), None)
    if config_path is None:
        raise ModelError("Model preset not found. Run from the Recast checkout or set RECAST_CONFIG to models.ini.")
    # llama.cpp permits a top-level version key before its first INI section.
    config.read_string("[DEFAULT]\n" + config_path.read_text(encoding="utf-8"))
    return config_path, config


def configured_models() -> dict[str, dict]:
    config_path, config = _preset()
    trained = trained_models()
    labels = {"recast-fast": "Qwen 3.5 · 4B", "recast-default": "Qwen 3.5 · 9B", "recast-quality": "Qwen 3.8 · 27B", "recast-gemma": "Gemma 4 · 26B A4B", "recast-sage": "Sage A1.5 · 35B A3B",
              "recast-apertus": "SEA-LION v4 · Apertus 8B", "recast-sealion27": "SEA-LION v4 · Gemma 3 27B", "recast-sahabat": "Sahabat-AI v1 · Llama 3 8B"}
    if config_path.name != "models.ini":
        labels["recast-default"] = "SEA-LION v3 · Llama 3.1 8B" if "SEA-LION-v3-8B" in config.get("recast-default", "model", fallback="") else "Default"

    def setting(section, key, default):
        # llama.cpp presets put shared values in a "[*]" section; a model section may override them.
        for name in (section, "*"):
            if config.has_section(name) and config.has_option(name, key):
                try:
                    return int(config.get(name, key))
                except ValueError:
                    break
        return default

    result = {}
    for name in config.sections():
        if name == "*" or not config.has_option(name, "model"):
            continue
        context = setting(name, "ctx-size", 16384)
        output = setting(name, "n-predict", 4096)
        path = Path(config.get(name, "model"))
        path = path if path.is_absolute() else ROOT / path  # Same file whatever the working directory.
        stat = path.stat() if path.is_file() else None
        fingerprint = hashlib.sha256(f"{path}:{stat.st_size if stat else 0}:{stat.st_mtime_ns if stat else 0}".encode()).hexdigest()
        # 16384 context - 4096 output - 1024 template/safety margin = the original 11,264-token prompt budget.
        result[name] = {"id": name, "label": labels.get(name, name), "fingerprint": fingerprint,
                        "model_role": "recast" if name in trained else "base",
                        "training_version": trained.get(name, {}).get("training_version"),
                        "context": context, "max_output": output, "prompt_budget": max(2048, context - output - 1024)}
    return result


class LocalModel:
    def __init__(self, model="recast-default", base_url=DEFAULT_URL, cancelled=None):
        parsed = urlparse(base_url.rstrip("/").removesuffix("/v1"))
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"} or parsed.path not in {"", "/"} or parsed.username or parsed.query or parsed.fragment:
            raise ModelError("The model endpoint must be a local HTTP llama.cpp router URL.")
        models = configured_models()
        if model not in models:
            raise ModelError("Choose a model from config/models.ini.")
        self.host, self.port, self.model = parsed.hostname, parsed.port or 80, model
        self.fingerprint = models[model]["fingerprint"]
        self.model_role = models[model]["model_role"]
        self.training_version = models[model]["training_version"]
        self.prompt_budget = models[model]["prompt_budget"]
        self.max_output = models[model]["max_output"]
        self.cancelled = cancelled or threading.Event()
        self.active = None
        self.lock = threading.Lock()
        self.calls: list[dict] = []

    def medical_identity(self) -> dict:
        settings = self.generation_settings()
        pin = trained_models().get(self.model)
        if (pin or {}).get("training_version") != self.training_version:
            raise ModelMismatch("Versi pelatihan berubah. Muat ulang daftar model.")
        path = ROOT / settings["model"]
        digest = file_sha256(path) if path.is_file() else None
        if pin and pin["weights_sha256"] != digest:
            raise ModelMismatch("Bobot lokal tidak cocok dengan manifest pelatihan Recast.")
        # Hash configuration and any external template/tokenizer without recording local paths.
        config = {"settings": settings, "host": self.host, "port": self.port}
        for key in ("chat-template-file", "tokenizer-file"):
            if settings.get(key):
                config[key] = file_sha256(ROOT / settings[key])
        return {"model": self.model, "model_role": self.model_role, "training_version": self.training_version,
                "weights_sha256": digest, "config_sha256": hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()}

    def generation_settings(self) -> dict[str, str]:
        """Read the private preset only for dataset preparation. Never expose it in the UI."""
        _, config = _preset()
        if self.model not in config or not config.has_option(self.model, "model"):
            raise ModelError("Model preset changed.")
        shared = dict(config["*"]) if "*" in config else {}
        return {**shared, **config[self.model]}

    def check_cancelled(self):
        if self.cancelled.is_set():
            raise Cancelled("Cancelled. Completed sections remain available for resuming.")

    def cancel(self):
        self.cancelled.set()
        with self.lock:
            if self.active and self.active.sock:
                try:
                    self.active.sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def request(self, path, body=None, timeout=600):
        self.check_cancelled()
        connection = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        with self.lock:
            self.active = connection
        try:
            payload = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
            connection.request("POST" if body is not None else "GET", path, payload, {"Content-Type": "application/json"})
            response = connection.getresponse()
            raw = response.read(8 * 1024 * 1024 + 1)
            self.check_cancelled()
            if len(raw) > 8 * 1024 * 1024:
                raise ModelError("The model response exceeded the response size limit.")
            if response.status >= 400:
                raise RouterError(f"llama.cpp returned HTTP {response.status}.")
            return json.loads(raw)
        except (OSError, http.client.HTTPException, ValueError) as exc:
            self.check_cancelled()
            raise RouterError(f"Cannot use llama.cpp at {self.host}:{self.port}. Run `python scripts/launch.py router`.") from exc
        finally:
            connection.close()
            with self.lock:
                if self.active is connection:
                    self.active = None

    def count_prompt(self, messages) -> int:
        query = "?" + urlencode({"model": self.model})
        prompt = self.request("/apply-template" + query, {"model": self.model, "messages": messages})["prompt"]
        tokens = self.request("/tokenize" + query, {"model": self.model, "content": prompt, "add_special": False, "parse_special": True})["tokens"]
        return len(tokens)

    def complete(self, system, data, schema, stage, temperature=0.2, max_tokens=2048, *, seed=None):
        messages = chat_messages(system, data)
        started = time.monotonic()
        count = self.count_prompt(messages)
        if count > self.prompt_budget:
            raise ModelError(f"{stage} needs {count} prompt tokens; the {self.prompt_budget:,}-token prompt budget of {self.model} was exceeded. Reduce the section or style profile, or choose a model with a longer context.")
        max_tokens = min(max_tokens, self.max_output)
        payload = {
            "model": self.model, "messages": messages, "temperature": temperature,
            **({"seed": seed} if seed is not None else {}),
            "max_tokens": max_tokens, "stream": False,
        }
        if schema is not None:
            payload["response_format"] = {"type": "json_schema", "json_schema": {"name": "recast_" + stage, "strict": True, "schema": schema}}
        response = self.request("/v1/chat/completions", payload)
        if stage in ("medical", "equivalence") or (stage == "verify" and self.model_role == "recast"):
            alias = response.get("model")
            if (alias is not None and alias != self.model) or (self.model_role == "recast" and not alias):
                raise ModelMismatch("Router tidak mengonfirmasi model medis yang dipilih.")
        self.calls.append({"stage": stage, "seconds": round(time.monotonic() - started, 3), "prompt_tokens_counted": count, "usage": response.get("usage", {})})
        if not response.get("choices"):
            raise ModelError("Model did not return a choice.")
        choice = response["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise ModelError(f"{stage} did not finish normally (possibly truncated). No partial text will be exported.")
        try:
            if schema is None:
                text = choice["message"]["content"]
                if not isinstance(text, str) or not text.strip():
                    raise ValueError("Empty paragraph.")
                return text
            result = json.loads(choice["message"]["content"])
            validate(result, schema)
            return result
        except (KeyError, TypeError, ValueError) as exc:
            raise ModelError(f"{stage} returned an invalid structured response: {exc}") from exc
