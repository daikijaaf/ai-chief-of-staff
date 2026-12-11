"""Microsoft Graph (Teams) fetch adapter interface.

Read-only by design. The adopter registers their own Entra ID app,
grants least-privilege delegated scopes (ChannelMessage.Read.All
and/or Chat.Read, plus offline_access if refreshing), and supplies a
token through the CHIEF_GRAPH_TOKEN environment variable. This module
never stores credentials and never sends anything.

Transport is injectable: production uses urllib against
https://graph.microsoft.com/v1.0; tests use a mock. Pagination follows
@odata.nextLink. Channel messages map to the same Record shape as the
file importer, so watermarks and dedup apply unchanged.

Setup sketch (adopter's tenant, adopter's responsibility):
1. Entra ID > App registrations > New registration (single tenant).
2. API permissions > Microsoft Graph > Delegated:
   ChannelMessage.Read.All, Chat.Read. Grant admin consent if your
   tenant requires it.
3. Obtain a delegated access token for the signed-in user with your
   usual OAuth flow; export CHIEF_GRAPH_TOKEN. Tokens expire; refresh
   outside this module and re-export.
4. python3 -m chief graph-import --team <team-id> --channel <channel-id>
"""
from __future__ import annotations

import json
import os
import urllib.request

from .. import core
from ..core import Record

GRAPH_BASE = "https://graph.microsoft.com/v1.0"
READ_ONLY_SCOPES = ("ChannelMessage.Read.All", "Chat.Read")


def urllib_transport(url, token):
    request = urllib.request.Request(
        url, headers={"Authorization": f"Bearer {token}",
                      "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


class GraphClient:
    def __init__(self, token=None, transport=None, base=GRAPH_BASE):
        self.token = token or os.environ.get("CHIEF_GRAPH_TOKEN", "")
        self.transport = transport or urllib_transport
        self.base = base.rstrip("/")

    def _get_all(self, path):
        if not self.token and self.transport is urllib_transport:
            raise RuntimeError(
                "CHIEF_GRAPH_TOKEN is not set; see adapters/graph.py "
                "setup sketch. The adapter is read-only and holds no "
                "credentials of its own.")
        url = path if path.startswith("http") else f"{self.base}{path}"
        values = []
        while url:
            page = self.transport(url, self.token)
            values.extend(page.get("value", []))
            url = page.get("@odata.nextLink")
        return values

    @staticmethod
    def _to_record(message, source):
        body = message.get("body") or {}
        sender = ((message.get("from") or {}).get("user") or {})
        return Record(
            source=source,
            timestamp=message.get("createdDateTime"),
            author=sender.get("displayName"),
            text=body.get("content") or "")

    def channel_messages(self, team_id, channel_id, top=50):
        source = f"teams:{team_id}/{channel_id}"
        messages = self._get_all(
            f"/teams/{team_id}/channels/{channel_id}/messages?$top={top}")
        return [r for r in (self._to_record(m, source) for m in messages)
                if r.text.strip()]

    def chat_messages(self, chat_id, top=50):
        source = f"teams-chat:{chat_id}"
        messages = self._get_all(f"/chats/{chat_id}/messages?$top={top}")
        return [r for r in (self._to_record(m, source) for m in messages)
                if r.text.strip()]

    def import_channel(self, register, team_id, channel_id, top=50, now=None):
        return core.import_records(
            register, self.channel_messages(team_id, channel_id, top), now=now)

    def import_chat(self, register, chat_id, top=50, now=None):
        return core.import_records(
            register, self.chat_messages(chat_id, top), now=now)
