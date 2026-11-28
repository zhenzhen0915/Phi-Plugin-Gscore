"""Account operations separated from the bot adapter."""

import asyncio
from dataclasses import dataclass
from datetime import date

from .cloud import CloudClient
from .models import PhiError, Save
from .storage import Account, Store


@dataclass(frozen=True)
class SaveUpdate:
    before: Save
    after: Save


class PhiService:
    def __init__(self, store: Store, cloud: CloudClient) -> None:
        self.store = store
        self.cloud = cloud
        self.slots = asyncio.Semaphore(3)

    async def bind(self, identity: str, token: str, region: str) -> Save:
        async with self.store.lock(identity), self.slots:
            save = await self.cloud.fetch(token, region)
            old = await self.store.read(identity)
            account = Account(token=token, region=region, current=save)
            if old is not None and old.token == token and old.region == region:
                account.notes, account.sign_date = old.notes, old.sign_date
                account.previous = old.current if old.current.updated_at != save.updated_at else old.previous
            await self.store.write(identity, account)
            return save

    async def account(self, identity: str) -> Account:
        async with self.store.lock(identity):
            account = await self.store.read(identity)
        if account is None:
            raise PhiError("尚未绑定账号，请私聊发送 phi绑定 <SessionToken>，或 phi登录。")
        return account

    async def update(self, identity: str) -> SaveUpdate:
        async with self.store.lock(identity), self.slots:
            account = await self.store.read(identity)
            if account is None:
                raise PhiError("尚未绑定账号，请先私聊绑定。")
            before = account.current
            save = await self.cloud.fetch(account.token, account.region)
            if save.updated_at != before.updated_at or save.records != before.records:
                account.previous = before
            account.current = save
            await self.store.write(identity, account)
            return SaveUpdate(before, save)

    async def unbind(self, identity: str) -> None:
        async with self.store.lock(identity):
            await self.store.delete(identity)

    async def sign(self, identity: str, today: date, reward: int) -> tuple[bool, int]:
        async with self.store.lock(identity):
            account = await self.store.read(identity)
            if account is None:
                raise PhiError("请先绑定账号。")
            if account.sign_date == today:
                return False, account.notes
            account.sign_date = today
            account.notes += reward
            await self.store.write(identity, account)
            return True, account.notes
