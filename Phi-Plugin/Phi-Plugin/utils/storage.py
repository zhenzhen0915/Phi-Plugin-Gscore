"""Encrypted, atomic local account snapshots; no plaintext tokens on disk."""

import asyncio
import hashlib
import os
import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from weakref import WeakValueDictionary

from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel, ValidationError

from .models import PhiError, Save


class Account(BaseModel):
    token: str
    region: str = "cn"
    current: Save
    previous: Save | None = None
    notes: int = 0
    sign_date: date | None = None


class Store:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        key_path = self.root / "secret.key"
        if not key_path.exists():
            descriptor = os.open(key_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(descriptor, "wb") as file:
                file.write(Fernet.generate_key())
        self.cipher = Fernet(key_path.read_bytes())
        self.locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

    def path(self, identity: str) -> Path:
        digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        return self.root / f"{digest}.bin"

    @asynccontextmanager
    async def lock(self, identity: str) -> AsyncIterator[None]:
        if identity not in self.locks:
            lock = asyncio.Lock()
            self.locks[identity] = lock
        else:
            lock = self.locks[identity]
        async with lock:
            yield

    def _read(self, identity: str) -> Account | None:
        path = self.path(identity)
        if not path.exists():
            return None
        try:
            return Account.model_validate_json(self.cipher.decrypt(path.read_bytes()))
        except (InvalidToken, ValidationError) as error:
            raise PhiError("本地账号数据无法解密，请检查 secret.key 或重新绑定。") from error

    async def read(self, identity: str) -> Account | None:
        return await asyncio.to_thread(self._read, identity)

    def _write(self, identity: str, account: Account) -> None:
        encrypted = self.cipher.encrypt(account.model_dump_json().encode("utf-8"))
        with tempfile.NamedTemporaryFile(dir=self.root, suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
            os.chmod(temporary, 0o600)
            file.write(encrypted)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, self.path(identity))

    async def write(self, identity: str, account: Account) -> None:
        await asyncio.to_thread(self._write, identity, account)

    async def delete(self, identity: str) -> None:
        await asyncio.to_thread(self.path(identity).unlink, missing_ok=True)
