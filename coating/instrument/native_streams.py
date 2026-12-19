"""Evaluator-owned specimen and replicate allocation for native instruments."""

import hashlib
import json
import random


class NativeStreams:
    def __init__(self, family, dataset_seed):
        self.identity = (family, dataset_seed)
        self.positions = {}
        self.aliases = {}
        self.batches = set()

    def copy(self):
        replica = NativeStreams(*self.identity)
        replica.positions = self.positions.copy()
        replica.aliases = self.aliases.copy()
        replica.batches = self.batches.copy()
        return replica

    def seed(self, *key):
        payload = json.dumps((*self.identity, *key), separators=(",", ":")).encode()
        return int.from_bytes(hashlib.sha256(payload).digest(), "big")

    def advance(self, key, count=1):
        position = self.positions.get(key, 0)
        self.positions[key] = position + count
        return position

    def sequence(self, pool, count, alias, *, arm):
        if alias is None:
            key = ("fresh", pool, arm)
            return self.seed(*key), self.advance(key, count)
        key = (pool, alias)
        if key not in self.aliases:
            self.aliases[key] = self.advance(("cohort", pool))
        return self.seed("cohort", pool, self.aliases[key]), 0

    def specimens(self, pool, count, draw):
        start = self.advance(("specimens", pool), count)
        rng = random.Random(self.seed("specimens", pool))
        ids = {}
        while len(ids) < start + count:
            ids[draw(rng)] = None
        return list(ids)[start:]

    def replicate(self, *key):
        return self.seed("replicate", key, self.advance(("replicate", key)))

    def fresh_batch(self, alias):
        if alias in self.batches:
            return alias
        if alias is not None and alias.startswith("batch."):
            raise ValueError("Unknown issued batch ID.")
        key = ("fresh batch", alias)
        if alias is not None and key in self.aliases:
            return self.aliases[key]
        position = self.advance(("batch",))
        batch = f"batch.{self.seed('material', position):064x}"[:24]
        self.batches.add(batch)
        if alias is not None:
            self.aliases[key] = batch
        return batch
