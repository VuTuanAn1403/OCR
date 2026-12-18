"""Reversible recognition experiments, never imported by the product.

Baseline is the installed VietOCR 0.3.13 with original CUDA placement hooks.
KV math reuses reviewed MinerU helpers under its pinned license (see manifest).
Unlike that decoder, this adapter preserves the baseline's 129-step horizon,
full batch lifetime and confidence aggregation, including post-EOS positions.
"""
from __future__ import annotations

from collections import defaultdict, OrderedDict
from contextlib import nullcontext
import hashlib
import ast
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace


def pixel_key(image):
    return hashlib.sha256(str((image.mode, image.size)).encode() + image.tobytes()).hexdigest()


def load_mineru_helpers(project):
    path = Path(project) / "scratch/phase_a_perf_20261211/upstream_pinned/mineru_vietocr_mineru_model_ocr_vietocr_fast_batch.py"
    manifest = json.loads((path.parent / "manifest.json").read_text(encoding="utf-8"))
    expected = next(r["sha256"] for r in manifest["files"] if r.get("path") == "mineru/model/ocr/vietocr_fast_batch.py")
    pinned = "4a44626cc1cbb20f36dffd2d51335d53da73666b3e2b3aabcae722b01e0f8f10"
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected or expected != pinned:
        raise ValueError("Reviewed upstream source changed")
    # Reuse only the reviewed math helpers, without importing the fork's CLI,
    # logger, temp-file settings or optional dependencies. Keep original source
    # and license alongside the manifest; do not synthesize a fake loguru.
    import torch
    names = {"_split_heads", "_merge_heads", "_project_qkv", "_attn_step",
             "_kv_cache_applicable", "_decoder_layer_step"}
    tree = ast.parse(content, filename=str(path))
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    if {n.name for n in nodes} != names or any(n.decorator_list for n in nodes):
        raise ValueError("Reviewed helper declarations changed")
    subset = ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[]))
    namespace = {"torch": torch}
    exec(compile(subset, str(path), "exec"), namespace)
    return SimpleNamespace(**{name: namespace[name] for name in names})


def finish_confidences(sentences, probabilities):
    import numpy as np
    sentences = np.asarray(sentences).T
    probabilities = np.asarray(probabilities).T
    probabilities = np.multiply(probabilities, sentences > 3)
    probabilities = np.sum(probabilities, axis=-1) / (probabilities > 0).sum(-1)
    return sentences, probabilities


def translate_last_logits(img, model, max_seq_length=128, sos_token=1, eos_token=2):
    """E03: copy/CPU top-k only the last timestep; keep prefix decoding/math."""
    import numpy as np
    import torch
    model.eval()
    with torch.no_grad():
        memory = model.transformer.forward_encoder(model.cnn(img))
        sentences, probabilities = [[sos_token] * len(img)], [[1] * len(img)]
        step = 0
        while step <= max_seq_length and not all(np.any(np.asarray(sentences).T == eos_token, axis=1)):
            tgt = torch.LongTensor(sentences).to(img.device)
            output, memory = model.transformer.forward_decoder(tgt, memory)
            output = torch.softmax(output, dim=-1)
            # Same softmax and same CPU topk(5) as upstream; no GPU tie change.
            output = output[:, -1, :].contiguous().to("cpu")
            values, indices = torch.topk(output, 5)
            sentences.append(indices[:, 0].tolist())
            probabilities.append(values[:, 0].tolist())
            step += 1
        return finish_confidences(sentences, probabilities)


def translate_kv_compatible(img, model, helpers, max_seq_length=128, sos_token=1, eos_token=2):
    """E04: cache only; preserve full lifetime and baseline confidence semantics."""
    import numpy as np
    import torch
    if not helpers._kv_cache_applicable(model):
        raise ValueError("KV experiment not applicable to this architecture")
    model.eval()
    lt = model.transformer
    layers = lt.transformer.decoder.layers
    # Reject unsupported attention rather than silently skipping math.
    for layer in layers:
        for attention in (layer.self_attn, layer.multihead_attn):
            if attention.bias_k is not None or attention.bias_v is not None or attention.add_zero_attn:
                raise ValueError("Unsupported attention configuration")
    with torch.no_grad():
        memory = lt.forward_encoder(model.cnn(img))
        n, dim = len(img), lt.d_model
        heads = layers[0].self_attn.num_heads
        memories = [helpers._project_qkv(memory, layer.multihead_attn.in_proj_weight,
                                        layer.multihead_attn.in_proj_bias, dim)[1:] for layer in layers]
        keys = [memory.new_empty((0, n, dim)) for _ in layers]
        values = [memory.new_empty((0, n, dim)) for _ in layers]
        sentences, probabilities = [[sos_token] * n], [[1] * n]
        step = 0
        while step <= max_seq_length and not all(np.any(np.asarray(sentences).T == eos_token, axis=1)):
            token = torch.LongTensor([sentences[-1]]).to(img.device)
            x = lt.pos_enc.dropout(lt.embed_tgt(token) * math.sqrt(dim) + lt.pos_enc.pe[step:step + 1])
            for index, layer in enumerate(layers):
                x, keys[index], values[index] = helpers._decoder_layer_step(
                    layer, x, keys[index], values[index], *memories[index], heads, dim)
            logits = lt.fc(lt.transformer.decoder.norm(x).transpose(0, 1))
            output = torch.softmax(logits, dim=-1)[:, -1, :].contiguous().to("cpu")
            top_values, indices = torch.topk(output, 5)
            sentences.append(indices[:, 0].tolist())
            probabilities.append(top_values[:, 0].tolist())
            step += 1
        return finish_confidences(sentences, probabilities)


class Experiment:
    """All switches independent and off by default. Context exit is rollback."""
    def __init__(self, engine, *, batch_size=4, width_buckets=False,
                 last_logits=False, kv_cache=False, deduplicate=False,
                 precision="fp32", preprocess_cache=False, virtual_batches=False, project=None):
        if last_logits and kv_cache:
            raise ValueError("Test decoder alternatives separately")
        if precision not in ("fp32", "fp16", "bf16"):
            raise ValueError("Unknown precision")
        self.engine, self.batch_size, self.width_buckets = engine, batch_size, width_buckets
        self.last_logits, self.kv_cache = last_logits, kv_cache
        self.deduplicate, self.precision = deduplicate, precision
        self.preprocess_cache, self.project = preprocess_cache, project
        self.virtual_batches = virtual_batches
        if virtual_batches and (width_buckets or last_logits or kv_cache or deduplicate or precision!="fp32" or preprocess_cache):
            raise ValueError("Test virtual batching independently")
        self.patches, self.cache = [], OrderedDict()
        self.cache_bytes = 0
        self.cache_limit = 128 * 1024**2
        self.stats = defaultdict(int)

    def patch(self, obj, name, fn):
        self.patches.append((obj, name, getattr(obj, name)))
        setattr(obj, name, fn)

    def __enter__(self):
        try:
            return self.enable()
        except BaseException:
            self.__exit__()
            raise

    def enable(self):
        import torch
        import vietocr.tool.predictor as predictor_module
        self.old_batch = self.engine.batch_size
        self.engine.batch_size = self.batch_size
        if self.last_logits:
            self.patch(predictor_module, "translate", translate_last_logits)
        if self.kv_cache:
            helpers = load_mineru_helpers(self.project)
            if not helpers._kv_cache_applicable(self.engine._recognizer.model):
                raise ValueError("Unsupported KV architecture")
            def translate(img, model, *a, **kw):
                return translate_kv_compatible(img, model, helpers, *a, **kw)
            self.patch(predictor_module, "translate", translate)
        if self.preprocess_cache:
            process_input = predictor_module.process_input
            def cached(image, *args):
                key = (pixel_key(image), args)
                if key in self.cache:
                    self.stats["preprocess_cache_hits"] += 1
                    return self.cache[key]
                self.stats["preprocess_cache_misses"] += 1
                tensor = process_input(image, *args)
                size = tensor.numel() * tensor.element_size()
                while self.cache and self.cache_bytes + size > self.cache_limit:
                    _, removed = self.cache.popitem(last=False)
                    self.cache_bytes -= removed.numel() * removed.element_size()
                if size <= self.cache_limit:
                    self.cache[key], self.cache_bytes = tensor, self.cache_bytes + size
                return tensor
            self.patch(predictor_module, "process_input", cached)
        original = self.engine._recognizer.predict_batch
        def predict(images, return_prob=False):
            mapping, unique, seen = [], [], {}
            if self.deduplicate:
                for image in images:
                    key = pixel_key(image)
                    if key not in seen:
                        seen[key] = len(unique)
                        unique.append(image)
                    mapping.append(seen[key])
                self.stats["deduplicated_crops"] += len(images) - len(unique)
            else:
                unique = images
            dtype = torch.float16 if self.precision == "fp16" else torch.bfloat16
            context = torch.autocast("cuda", dtype=dtype) if self.precision != "fp32" else nullcontext()
            with context:
                texts, probs = original(unique, return_prob=True)
            if self.deduplicate:
                texts, probs = [texts[i] for i in mapping], [probs[i] for i in mapping]
            return (texts, probs) if return_prob else texts
        self.patch(self.engine._recognizer, "predict_batch", predict)
        if self.width_buckets:
            from vietocr.tool.translate import resize
            ds = self.engine._recognizer.config["dataset"]
            def grouped(images):
                if getattr(self.engine, "line_upscale", 1) != 1:
                    raise ValueError("Global-width pilot supports baseline upscale=1 only")
                buckets = defaultdict(list)
                for i, image in enumerate(images):
                    width, _ = resize(*image.size, ds["image_height"], ds["image_min_width"], ds["image_max_width"])
                    buckets[width].append(i)
                texts, probs = [""] * len(images), [0.] * len(images)
                for indices in buckets.values():
                    # Preserve baseline aspect sorting within a width bucket.
                    indices.sort(key=lambda i: images[i].width / images[i].height)
                    for start in range(0, len(indices), self.batch_size):
                        chunk = indices[start:start + self.batch_size]
                        t, p = self.engine._recognizer.predict_batch([images[i] for i in chunk], return_prob=True)
                        for index, text, probability in zip(chunk, t, p):
                            texts[index], probs[index] = text, probability
                return texts, probs
            self.patch(self.engine, "_recognize_crops", grouped)
        if self.virtual_batches:
            from phase_a_virtual_batches import recognize_virtual_batches
            def virtual(images):
                return recognize_virtual_batches(self.engine, images, self.batch_size)
            self.patch(self.engine, "_recognize_crops", virtual)
        return self

    def __exit__(self, *_):
        for obj, name, original in reversed(self.patches):
            setattr(obj, name, original)
        self.patches.clear()
        if hasattr(self, "old_batch"):
            self.engine.batch_size = self.old_batch
        self.cache.clear()
        self.cache_bytes = 0
