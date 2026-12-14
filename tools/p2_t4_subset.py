"""T4 continuation. Make an independent request subset without shipping other model replies."""
from __future__ import annotations

import hashlib
import inspect

from tools.p2_l4_delivery import ALIASES, WORKER


def configure(vm, selection):
    """This function is embedded, with hashed request keys only, in the VM runner."""
    from tools.colab_setup import download, sealion_manifest
    from tools.pair_data import input_hash
    target = vm.ALIASES[1]
    run_batch = vm.run_batch

    def fetch():
        folder = vm.ROOT/"models"
        folder.mkdir(exist_ok=True)
        entry = sealion_manifest(target)
        path = download(entry, folder)
        print(target, "SHA-256 cocok", entry["sha256"], path.stat().st_size, flush=True)

    def subset(server, work, alias, plan, settings):
        if alias != target:
            return None
        pairs = [p for p in plan["pairs"] if input_hash(p) in selection["pairs"]]
        texts = {k:v for k,v in plan["extraction"][target].items() if k in selection["texts"]}
        if (list(map(input_hash, pairs)) != selection["pairs"] or list(texts) != selection["texts"]
                or not (pairs or texts)):
            raise ValueError("Permintaan tahap tidak cocok.")
        chosen = dict(pairs=pairs, extraction={target:texts})
        print("SUBSET", input_hash([selection]),len(pairs),len(texts),flush=True)
        try:
            return run_batch(server,work,alias,chosen,settings)
        except Exception:
            log = work/"router.log"
            if log.exists():
                lines = log.read_text(errors="replace").splitlines()
                for line in [s for s in lines if s.startswith(("load_tensors:", "llama_context:", "ggml_cuda", "srv "))][-8:]:
                    print("SERVER_DIAGNOSTIC", line[:180], flush=True)
            raise

    # Partial CPU offload can exceed the HTTP client's default waiting time.
    # Use the server's existing 600-second deadline. Do not change the body or retry.
    if hasattr(vm, "api"):
        from functools import partial
        from tools import colab_compare, colab_routed
        import time
        import http.client
        original_api = colab_compare.api

        def health(endpoint, *args, **kwargs):
            if endpoint != "/health":
                return original_api(endpoint, *args, **kwargs)
            # Give the 16.55 GB cold start four seconds per poll instead of one.
            # The supervisor deadline and the model request contract stay fixed.
            for _ in range(3):
                try:
                    response = original_api(endpoint, *args, **kwargs)
                    if response.get("status") == "ok":
                        return response
                except (OSError, RuntimeError, http.client.HTTPException):
                    pass
                time.sleep(1)
            return original_api(endpoint, *args, **kwargs)

        colab_compare.api = health
        vm.api = partial(vm.api, timeout=600)
        colab_routed.api = vm.api
    vm.fetch = fetch
    vm.run_batch = subset


def runner(selection):
    import re
    if (set(selection) != {"pairs", "texts"} or not any(selection.values())
            or any(not isinstance(v,list) or len(v) != len(set(v)) for v in selection.values())
            or any(not re.fullmatch("[a-f0-9]{64}",k) for v in selection.values() for k in v)):
        raise ValueError("Tahap memerlukan daftar sidik unik.")
    hook = "        capture(vm, BASE)"
    content = WORKER.read_text()
    if content.count(hook) != 1:
        raise ValueError("Versi pembungkus berubah.")
    code = content.replace(hook, hook+f"\n        configure(vm, {selection!r})")
    point = 'if __name__ == "__main__":'
    code = code.replace(point, inspect.getsource(configure)+"\n\n"+point)
    compile(code,"worker.py","exec")
    return code.encode()


def next_selection(requests, pairs, texts, pair_limit=118, text_limit=60):
    """Prioritize unseen free-style texts. Keep the original order in each batch."""
    from tools.pair_data import input_hash
    keys = [input_hash(p) for p in requests["pairs"]]
    ids = list(requests["extraction"][ALIASES[1]])
    if set(pairs)-set(keys) or set(texts)-set(ids):
        raise ValueError("Terdapat kunci asing.")
    pending = [k for k in ids if k not in texts]
    return dict(texts=pending[:text_limit], pairs=[] if pending else [k for k in keys if k not in pairs][:pair_limit])


def signature(selection):
    return hashlib.sha256(runner(selection)).hexdigest()
