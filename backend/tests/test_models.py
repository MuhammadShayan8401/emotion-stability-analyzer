"""Model-level tests: pretrained face backend, legacy fallback, and the GoEmotions wiring."""
import importlib.util
import json

import cv2
import numpy as np
import pytest

from app.ml.engine import FACE7, FACE_GROUPS, TEXT_GROUPS, EmotionEngine, FILES

GO_LABELS = ["admiration", "amusement", "anger", "annoyance", "approval", "caring", "confusion", "curiosity", "desire", "disappointment",
             "disapproval", "disgust", "embarrassment", "excitement", "fear", "gratitude", "grief", "joy", "love", "nervousness", "optimism",
             "pride", "realization", "relief", "remorse", "sadness", "surprise", "neutral"]


def make_engine(**overrides):
    e = EmotionEngine()
    e.s = e.s.model_copy(update=overrides)
    return e


def test_groups_cover_every_label_exactly_once():
    assert sorted(sum(FACE_GROUPS.values(), [])) == sorted(FACE7)
    assert sorted(sum(TEXT_GROUPS.values(), [])) == sorted(GO_LABELS)


def test_zoo_face_backend(face_jpeg):
    e = make_engine(face_backend="zoo")
    e.load()
    res, reason = e.analyze_frame(e.decode(face_jpeg))
    assert reason is None and res.detail is not None
    assert FACE7[int(res.detail.argmax())] == "happy"
    assert abs(res.probs.sum() - 1) < 1e-4 and res.probs.argmax() == 0  # Happy group


def test_zoo_rejects_blank_and_tiny_faces(blank_jpeg, face_jpeg):
    e = make_engine(face_backend="zoo")
    e.load()
    assert e.analyze_frame(e.decode(blank_jpeg)) == (None, "no_face")
    tiny = cv2.resize(e.decode(face_jpeg), (60, 60))  # face becomes far smaller than min_face_px
    res, reason = e.analyze_frame(tiny)
    assert res is None and reason in {"too_small", "no_face"}


def test_temperature_softens_confidence(face_jpeg):
    sharp = make_engine(face_backend="zoo", face_temperature=1.0)
    soft = make_engine(face_backend="zoo", face_temperature=4.0)
    for e in (sharp, soft):
        e.load()
    img = sharp.decode(face_jpeg)
    a, _ = sharp.analyze_frame(img)
    b, _ = soft.analyze_frame(img)
    assert b.detail.max() < a.detail.max()


@pytest.mark.skipif(importlib.util.find_spec("keras") is None, reason="legacy Keras models need TensorFlow (requirements-legacy.txt)")
def test_legacy_face_backend_still_works(face_jpeg):
    e = make_engine(face_backend="legacy", text_backend="legacy")
    e.load()
    res, _ = e.analyze_frame(e.decode(face_jpeg))
    assert res is not None and res.detail is None and abs(res.probs.sum() - 1) < 1e-3


@pytest.fixture()
def fake_goemotions(tmp_path):
    """A tiny stand-in with the same file names, inputs and outputs as the real GoEmotions ONNX export.
    Verifies the wiring (tokenizer -> onnx -> sigmoid -> grouping). It says nothing about real accuracy."""
    import onnx
    from onnx import TensorProto as T, helper as h
    from tokenizers import Tokenizer, models, pre_tokenizers

    d = tmp_path / "text_goemotions"
    d.mkdir()
    vocab = {"[UNK]": 0, "[PAD]": 1, "great": 2, "terrible": 3, "ok": 4}
    tok = Tokenizer(models.WordLevel(vocab, unk_token="[UNK]"))
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    tok.enable_padding(pad_id=1, pad_token="[PAD]")
    tok.save(str(d / "tokenizer.json"))
    (d / "config.json").write_text(json.dumps({"id2label": {str(i): l for i, l in enumerate(GO_LABELS)}}))
    # logits = (mean of masked token ids == 2 ? +big on joy : mean == 3 ? +big on sadness : 0)
    w = np.zeros((2, 28), np.float32)
    w[0, GO_LABELS.index("joy")] = 8
    w[1, GO_LABELS.index("sadness")] = 8
    nodes = [
        h.make_node("Cast", ["input_ids"], ["idf"], to=T.FLOAT),
        h.make_node("Equal", ["input_ids", "c2"], ["is2"]), h.make_node("Cast", ["is2"], ["f2"], to=T.FLOAT),
        h.make_node("Equal", ["input_ids", "c3"], ["is3"]), h.make_node("Cast", ["is3"], ["f3"], to=T.FLOAT),
        h.make_node("ReduceMax", ["f2"], ["m2"], axes=[1], keepdims=1), h.make_node("ReduceMax", ["f3"], ["m3"], axes=[1], keepdims=1),
        h.make_node("Concat", ["m2", "m3"], ["feat"], axis=1),
        h.make_node("MatMul", ["feat", "W"], ["raw"]),
        h.make_node("Sub", ["raw", "bias"], ["logits"]),
        h.make_node("Mul", ["attention_mask", "zero"], ["unused"]),
    ]
    graph = h.make_graph(
        nodes, "fake",
        [h.make_tensor_value_info("input_ids", T.INT64, ["b", "s"]), h.make_tensor_value_info("attention_mask", T.INT64, ["b", "s"])],
        [h.make_tensor_value_info("logits", T.FLOAT, ["b", 28])],
        [h.make_tensor("c2", T.INT64, [], [2]), h.make_tensor("c3", T.INT64, [], [3]), h.make_tensor("W", T.FLOAT, [2, 28], w.flatten()),
         h.make_tensor("bias", T.FLOAT, [28], [4.0] * 28), h.make_tensor("zero", T.INT64, [], [0])],
    )
    model = h.make_model(graph, opset_imports=[h.make_opsetid("", 13)])
    model.ir_version = 8
    onnx.save(model, str(d / "model_quantized.onnx"))
    return tmp_path


def test_goemotions_wiring(fake_goemotions):
    e = make_engine(text_backend="goemotions", face_backend="zoo", models_dir=fake_goemotions)
    # reuse the real face models for the face half of load()
    real = e.s.models_dir
    for key in ("yunet", "fer"):
        dest = real / FILES[key]
        dest.parent.mkdir(parents=True, exist_ok=True)
        src = EmotionEngine().s.models_dir / FILES[key]
        dest.write_bytes(src.read_bytes())
    e.load()
    happy = e.analyze_text("great")
    sad = e.analyze_text("terrible")
    assert max(happy.probs, key=happy.probs.get) == "Happy" and happy.top[0]["label"] == "joy"
    assert max(sad.probs, key=sad.probs.get) == "Sad" and sad.top[0]["label"] == "sadness"
    assert abs(sum(happy.probs.values()) - 1) < 1e-6


def test_vader_text_backend():
    e = make_engine(face_backend="zoo", text_backend="vader")
    e.load()
    pos = e.analyze_text("I am so happy, this went great and I love it!")
    neg = e.analyze_text("This is terrible and I hate it, everything went wrong.")
    neu = e.analyze_text("The meeting is at three on Tuesday.")
    assert abs(sum(pos.probs.values()) - 1) < 1e-6
    assert pos.probs["Happy"] > 0.6 and neg.probs["Sad"] > 0.6 and neu.probs["Neutral"] > 0.8


@pytest.mark.skipif(not (EmotionEngine().s.models_dir / FILES["hse"]).exists(), reason="HSE weights not downloaded (scripts/download_models.py)")
def test_hse_face_backend(face_jpeg):
    e = make_engine(face_backend="hse", text_backend="vader")
    e.load()
    r, reason = e.analyze_frame(e.decode(face_jpeg))
    assert r is not None, reason
    assert abs(sum(r.probs.values() if isinstance(r.probs, dict) else r.probs) - 1) < 1e-5
    assert len(r.detail) == 7
