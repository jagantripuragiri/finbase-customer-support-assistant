"""Session-based conversation memory (in-process, bounded, TTL-expired).

History is used only to *understand* follow-up questions (query rewriting);
it is never passed to the answer generator as a source of facts - every
answer is re-grounded on fresh retrieval from the knowledge base.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass


@dataclass
class Turn:
    question: str
    standalone_question: str
    answer: str


class ConversationMemory:
    def __init__(self, max_turns: int = 6, ttl_s: int = 7200, max_conversations: int = 2000):
        self.max_turns = max_turns
        self.ttl_s = ttl_s
        self.max_conversations = max_conversations
        self._store: OrderedDict[str, tuple[float, deque[Turn]]] = OrderedDict()
        self._lock = threading.Lock()

    def _evict(self, now: float) -> None:
        expired = [k for k, (ts, _) in self._store.items() if now - ts > self.ttl_s]
        for k in expired:
            del self._store[k]
        while len(self._store) > self.max_conversations:
            self._store.popitem(last=False)

    def history(self, conversation_id: str) -> list[Turn]:
        with self._lock:
            now = time.time()
            self._evict(now)
            entry = self._store.get(conversation_id)
            return list(entry[1]) if entry else []

    def add(self, conversation_id: str, turn: Turn) -> None:
        with self._lock:
            now = time.time()
            _, turns = self._store.pop(conversation_id, (now, deque(maxlen=self.max_turns)))
            turns.append(turn)
            self._store[conversation_id] = (now, turns)
            self._evict(now)

    def clear(self, conversation_id: str) -> None:
        with self._lock:
            self._store.pop(conversation_id, None)
