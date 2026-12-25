"""In-memory channel provisioning and ordered event replay. No platform integrations."""

import argparse
from dataclasses import dataclass, field
import json
from pathlib import Path
import re


def label(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,47}", value):
        raise ValueError("use short synthetic labels")
    return value


@dataclass(frozen=True)
class Binding:
    channel: str
    account: str
    route: str
    workspace: str
    receiver: str

    def __post_init__(self):
        if self.channel not in {"wechat", "whatsapp", "telegram"}:
            raise ValueError("unsupported channel")
        if self.route not in {"official", "desktop"}:
            raise ValueError("unknown route")
        for value in (self.account, self.workspace, self.receiver):
            label(value)


@dataclass(frozen=True)
class Envelope:
    receiver: str
    channel: str
    account: str
    sequence: int
    event: str
    chat: str
    kind: str = "direct"
    mentioned: bool = False
    outgoing: bool = False
    media: bool = False

    def __post_init__(self):
        if type(self.sequence) is not int or self.sequence < 1:
            raise ValueError("invalid sequence")
        if self.kind not in {"direct", "group"}:
            raise ValueError("invalid chat type")
        if any(type(flag) is not bool for flag in (self.mentioned, self.outgoing, self.media)):
            raise ValueError("invalid flags")
        label(self.event)
        label(self.chat)


@dataclass
class Account:
    binding: Binding
    phase: str = "configured"
    cursor: int = 0
    events: dict = field(default_factory=dict)
    chats: dict = field(default_factory=dict)
    initialized: bool = False


class Rehearsal:
    def __init__(self):
        self.receivers = {}
        self.resources = set()
        self.identities = set()

    def provision(self, binding):
        identity = (binding.channel, binding.account)
        if identity in self.identities:
            raise ValueError("account already has a route")
        if binding.receiver in self.receivers or binding.workspace in self.resources:
            raise ValueError("receiver or workspace already allocated")
        self.identities.add(identity)
        self.resources.add(binding.workspace)
        self.receivers[binding.receiver] = Account(binding)

    def verify(self, receiver, channel, observed_account):
        account = self.receivers[receiver]
        if (channel, observed_account) != (account.binding.channel, account.binding.account):
            account.phase = "paused"
            raise ValueError("account mismatch, route paused")
        account.phase = "verified"

    def activate(self, receiver):
        account = self.receivers[receiver]
        if account.phase != "verified" or not account.initialized:
            raise ValueError("verify and finish initial history first")
        account.phase = "active"

    def pause(self, receiver):
        self.receivers[receiver].phase = "paused"

    def sync(self, receiver, batch, *, history=False):
        """Apply one ordered synthetic page or leave the previous cursor unchanged."""
        account = self.receivers[receiver]
        if account.phase != ("verified" if history else "active"):
            raise ValueError("route is not ready for this sync mode")
        cursor = account.cursor
        events = account.events.copy()
        chats = account.chats.copy()
        actions = []
        for item in batch:
            if (item.receiver, item.channel, item.account) != (
                    receiver, account.binding.channel, account.binding.account):
                raise ValueError("cross-account event")
            if item.event in events:
                if events[item.event] != item:
                    raise ValueError("conflicting replay")
                actions.append("duplicate")
                continue
            if item.sequence != cursor + 1:
                raise ValueError("sequence gap or out-of-order event")
            if chats.get(item.chat, item.kind) != item.kind:
                raise ValueError("chat type changed")
            chats[item.chat] = item.kind
            cursor = item.sequence
            events[item.event] = item
            if history or item.outgoing:
                actions.append("archive")
            elif item.kind == "group" and not item.mentioned:
                actions.append("quiet")
            else:
                actions.append("stage-media" if item.media else "review")
        account.cursor, account.events, account.chats = cursor, events, chats
        account.initialized = True
        return actions


def run(config):
    hub = Rehearsal()
    for row in config["bindings"]:
        hub.provision(Binding(**row))
    for page in config["pages"]:
        receiver = page["receiver"]
        mode = page["mode"]
        if mode not in ("history", "live"):
            raise ValueError("invalid mode")
        if mode == "history":
            hub.verify(receiver, page["channel"], page["observed_account"])
        batch = [Envelope(receiver=receiver, **event) for event in page["events"]]
        actions = hub.sync(receiver, batch, history=mode == "history")
        if mode == "history":
            hub.activate(receiver)
        print(receiver, mode, *actions, "cursor", hub.receivers[receiver].cursor)
    if any(account.phase != "active" for account in hub.receivers.values()):
        raise ValueError("unfinished onboarding")
    return hub


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    options = parser.parse_args()
    try:
        run(json.loads(options.plan.read_text(encoding="utf-8-sig")))
    except (OSError, KeyError, ValueError, TypeError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "invalid plan or missing file")
