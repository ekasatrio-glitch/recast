"""Construct the single authorized, unlabeled synthetic benchmark on the Mac."""
from recast.model_identity import file_sha256
from tools.colab_benchmark import BROAD, CORPUS, TRANSFER, specification
from tools.pair_data import input_hash
from tools.semantic_challenge import EDGES, FIXTURES, examples


def cases():
    if file_sha256(FIXTURES / "p2_confirmation3.jsonl") != CORPUS:
        raise ValueError("Set konfirmasi 3 berubah.")
    return examples("confirmation3")


def transfer_cases():
    if file_sha256(FIXTURES / "p2_transfer.jsonl") != TRANSFER:
        raise ValueError("Set transfer berubah.")
    return examples("transfer")


def broad_cases():
    if file_sha256(FIXTURES / "p2_broad.jsonl") != BROAD:
        raise ValueError("Set parafrasa luas berubah.")
    return examples("broad")


def plan(*, transfer=False, broad=False):
    source, blind_hash, size, _ = specification(transfer, broad=broad)
    pairs = []
    rows = cases() + (transfer_cases() if transfer or broad else []) + (broad_cases() if broad else [])
    if len({c["id"] for c in rows}) != len(rows):
        raise ValueError("ID ganda antarset.")
    for case in rows:
        for a, b in EDGES.values():
            pairs.extend(([case[a], case[b]], [case[b], case[a]]))
    pairs.sort(key=input_hash)
    if (len(pairs) != size or len({input_hash(p) for p in pairs}) != size
            or input_hash(pairs) != blind_hash):
        raise ValueError("Duplikat atau jumlah arah tidak sesuai.")
    return {"source_sha256": source, "pairs": pairs}
