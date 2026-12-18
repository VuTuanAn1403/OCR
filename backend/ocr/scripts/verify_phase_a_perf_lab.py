"""Numerical/lifecycle regression checks for lab adapters; no OCR model/GT."""
import json
import hashlib
import math
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"src"), str(ROOT/"scripts")]


def main():
    import numpy as np
    import torch
    from torch import nn
    from vietocr.model.seqmodel.transformer import LanguageTransformer
    from vietocr.tool.translate import translate
    from phase_a_perf_lab import Experiment, load_mineru_helpers, translate_kv_compatible, translate_last_logits
    from phase_a_virtual_batches import logical_lifetime_decode
    torch.set_num_threads(2)
    checks = []

    class CNN(nn.Module):
        def forward(self, image):
            return image.transpose(0,1)

    class Model(nn.Module):
        def __init__(self):
            super().__init__()
            self.cnn = CNN()
            self.transformer = LanguageTransformer(12,8,2,1,2,32,256,0.,0.)

    class ScriptedTransformer(nn.Module):
        def forward_encoder(self, src):
            return src
        def forward_decoder(self, tgt, memory):
            output = torch.full((tgt.shape[1],tgt.shape[0],8), -2.)
            step = tgt.shape[0]
            # First sequence emits EOS then a high-confidence ordinary token.
            # Baseline confidence includes post-EOS tokens until sequence 2 ends.
            for i in range(tgt.shape[1]):
                eos_at=int(memory[0,i,0])
                output[i,-1,2 if step==eos_at else 4] = 3. if step==eos_at else 5.
            return output, memory

    scripted = Model()
    scripted.transformer = ScriptedTransformer()
    image = torch.zeros(2,3,8)
    image[:,0,0]=torch.tensor([1.,3.])
    baseline = translate(image,scripted)
    result = translate_last_logits(image,scripted)
    assert np.array_equal(result[0],baseline[0]) and np.array_equal(result[1],baseline[1])
    assert baseline[0].shape == (2,4) and baseline[0][0,2] == 4
    checks.append("last-logit transfer preserves mixed EOS and post-EOS confidence exactly")
    image = torch.zeros(4,3,8)
    image[:,0,0]=torch.tensor([1.,3.,2.,4.])
    groups=[[0,1],[2,3]]
    virtual=logical_lifetime_decode(image,scripted,groups)
    for group in groups:
        expected=translate(image[group],scripted)
        for i,index in enumerate(group):
            assert np.array_equal(virtual[index][0],expected[0][i])
            assert virtual[index][1]==expected[1][i]
    assert len(virtual[0][0])==4 and len(virtual[2][0])==5
    checks.append("physical batch preserves distinct logical EOS stops and post-EOS confidence")

    helpers = load_mineru_helpers(ROOT)
    torch.manual_seed(14827)
    model = Model().double().eval()
    image = torch.randn(2,3,8,dtype=torch.float64)
    lt = model.transformer
    with torch.no_grad():
        memory = lt.forward_encoder(model.cnn(image))
        keys = [memory.new_empty(0,2,8) for _ in lt.transformer.decoder.layers]
        values = [memory.new_empty(0,2,8) for _ in lt.transformer.decoder.layers]
        memories = [helpers._project_qkv(memory,l.multihead_attn.in_proj_weight,l.multihead_attn.in_proj_bias,8)[1:]
                    for l in lt.transformer.decoder.layers]
        tokens = torch.randint(0,12,(13,2))
        maximum = 0.
        for step in range(13):
            expected,_ = lt.forward_decoder(tokens[:step+1],memory)
            x = lt.embed_tgt(tokens[step:step+1])*math.sqrt(8)+lt.pos_enc.pe[step:step+1]
            for i,layer in enumerate(lt.transformer.decoder.layers):
                x,keys[i],values[i] = helpers._decoder_layer_step(layer,x,keys[i],values[i],*memories[i],2,8)
            actual = lt.fc(lt.transformer.decoder.norm(x).transpose(0,1))
            maximum=max(maximum,float((actual[:,-1,:]-expected[:,-1,:]).abs().max()))
            torch.testing.assert_close(actual[:,-1,:],expected[:,-1,:],rtol=1e-9,atol=1e-10)
    checks.append(dict(check="incremental KV logits equal full-prefix causal decoder",steps=13,batch=2,max_abs_delta=maximum,dtype="float64"))

    # No EOS anywhere: preserve original <=128 loop, i.e. 129 generated tokens.
    with torch.no_grad():
        model.transformer.fc.weight.zero_()
        model.transformer.fc.bias.fill_(-8.)
        model.transformer.fc.bias[4]=8.
    expected=translate(image,model)
    actual=translate_kv_compatible(image,model,helpers)
    compact=translate_last_logits(image,model)
    assert expected[0].shape==(2,130)
    assert np.array_equal(actual[0],expected[0]) and np.array_equal(compact[0],expected[0])
    np.testing.assert_allclose(actual[1],expected[1],rtol=1e-12,atol=1e-12)
    np.testing.assert_allclose(compact[1],expected[1],rtol=0,atol=0)
    checks.append("both adapters preserve 129-step no-EOS horizon and confidence")
    with torch.no_grad():
        model.transformer.fc.bias[2]=16.
    expected=translate(image,model)
    actual=translate_kv_compatible(image,model,helpers)
    assert expected[0].shape==(2,2) and np.array_equal(actual[0],expected[0])
    # Upstream divides by zero for empty/no ordinary characters. Preserve its
    # observable nan here; harness serialization must never pretend it is zero.
    assert np.isnan(expected[1]).all() and np.isnan(actual[1]).all()
    checks.append("immediate-EOS empty confidence remains upstream NaN, not invented zero")
    model.transformer.transformer.decoder.layers[0].norm_first=True
    try:
        translate_kv_compatible(image,model,helpers)
        raise AssertionError("Unsupported architecture accepted")
    except ValueError:
        pass
    checks.append("unsupported pre-norm architecture rejected")

    # Lifecycle tests use a fake recognizer and real CPU preprocessing only.
    # Failure during __enter__ and inside the body must restore every mutation.
    import vietocr.tool.predictor as predictor_module
    from PIL import Image
    original_translate = predictor_module.translate
    original_process = predictor_module.process_input
    original_predict = lambda images, return_prob=False: (["unchanged"] * len(images), [.75] * len(images))
    original_crops = lambda images: ([], [])
    engine = SimpleNamespace(batch_size=4, line_upscale=1, _recognize_crops=original_crops,
        _recognizer=SimpleNamespace(predict_batch=original_predict,
            config={"dataset": {"image_height":32,"image_min_width":32,"image_max_width":512}}))

    def assert_restored(experiment):
        assert engine.batch_size == 4
        assert engine._recognizer.predict_batch is original_predict
        assert engine._recognize_crops is original_crops
        assert predictor_module.translate is original_translate
        assert predictor_module.process_input is original_process
        assert not experiment.patches and not experiment.cache and experiment.cache_bytes == 0

    class ExpectedFailure(RuntimeError):
        pass

    experiment = Experiment(engine, batch_size=16, last_logits=True, preprocess_cache=True, width_buckets=True)
    try:
        with experiment:
            assert engine.batch_size == 16 and engine._recognize_crops is not original_crops
            assert predictor_module.translate is translate_last_logits
            raise ExpectedFailure("body failure")
    except ExpectedFailure:
        pass
    assert_restored(experiment)
    checks.append("all function patches, batch size and cache roll back after body exception")

    class FailingEnable(Experiment):
        def patch(self, obj, name, fn):
            super().patch(obj, name, fn)
            if name == "predict_batch":
                raise ExpectedFailure("failure after partial enable")

    experiment = FailingEnable(engine, batch_size=32, last_logits=True, preprocess_cache=True)
    try:
        with experiment:
            raise AssertionError("failed enable reached body")
    except ExpectedFailure:
        pass
    assert_restored(experiment)
    checks.append("partial __enter__ failure rolls back installed patches and batch size")

    experiment = Experiment(engine, preprocess_cache=True)
    image = Image.new("RGB", (80,32), (40,80,120))
    original_pixels = image.tobytes()
    with experiment:
        one = predictor_module.process_input(image,32,32,512)
        two = predictor_module.process_input(image.copy(),32,32,512)
        torch.testing.assert_close(one,two,rtol=0,atol=0)
        changed = image.copy()
        changed.putpixel((0,0),(1,2,3))
        predictor_module.process_input(changed,32,32,512)
        predictor_module.process_input(image,32,64,512)
        assert experiment.stats["preprocess_cache_hits"] == 1
        assert experiment.stats["preprocess_cache_misses"] == 3
        assert image.tobytes() == original_pixels
        # Oversized entries are used for this call but not retained.
        experiment.cache.clear()
        experiment.cache_bytes = 0
        experiment.cache_limit = 1
        predictor_module.process_input(image,32,32,512)
        assert not experiment.cache and experiment.cache_bytes == 0
    assert_restored(experiment)
    checks.append("CPU cache distinguishes pixels/resize parameters, preserves inputs and enforces memory bound")

    experiment = Experiment(engine)
    with experiment:
        assert predictor_module.translate is original_translate
        assert predictor_module.process_input is original_process
        assert engine._recognize_crops is original_crops
        assert engine._recognizer.predict_batch([image],return_prob=True) == (["unchanged"],[.75])
    assert_restored(experiment)
    checks.append("default flags preserve original decoder/preprocessing/crop path and predictions")
    output=ROOT/"scratch/phase_a_perf_20261211/lab_regression.json"
    hashes={name:hashlib.sha256((ROOT/"scripts"/name).read_bytes()).hexdigest()
            for name in ("verify_phase_a_perf_lab.py","phase_a_perf_lab.py","phase_a_virtual_batches.py")}
    report=dict(status="PASSED",checks=checks,script_sha256=hashes,torch_version=torch.__version__,
                scope="CPU mathematical and lifecycle regression; not independent GT accuracy")
    output.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(output)
    print(json.dumps(dict(status="PASSED",checks=checks)))


if __name__=="__main__":
    main()
