"""Turn the two trained models into 8-bit ONNX files that run without PyTorch or a GPU.

python compact.py embed|rerank MODEL
"""

import shutil
import sys
from pathlib import Path

import torch
from onnxruntime.quantization import QuantType, quantize_dynamic
from transformers import AutoModel, AutoModelForSequenceClassification

from common import OUT

kind, source = sys.argv[1], Path(sys.argv[2])
target, full = OUT / "app" / kind, OUT / "tmp" / f"onnx-{kind}"
target.mkdir(parents=True, exist_ok=True)
full.mkdir(parents=True, exist_ok=True)


class Net(torch.nn.Module):
    def __init__(self):
        super().__init__()
        cls = AutoModel if kind == "embed" else AutoModelForSequenceClassification
        self.model = cls.from_pretrained(source, dtype=torch.float32, attn_implementation="eager").eval()

    def forward(self, input_ids, attention_mask):
        out = self.model(input_ids=input_ids, attention_mask=attention_mask)
        if kind == "rerank":
            return out.logits[:, 0]
        mask = attention_mask.unsqueeze(-1).float()
        return torch.nn.functional.normalize((out.last_hidden_state * mask).sum(1) / mask.sum(1), dim=-1)


ids = torch.randint(5, 1000, (2, 16))
axes = {0: "batch", 1: "length"}
torch.onnx.export(Net(), (ids, torch.ones_like(ids)), str(full / "model.onnx"), input_names=["input_ids", "attention_mask"], output_names=["out"],
                  dynamic_axes={"input_ids": axes, "attention_mask": axes, "out": {0: "batch"}}, opset_version=17, dynamo=False)
quantize_dynamic(str(full / "model.onnx"), str(target / "model.onnx"), weight_type=QuantType.QInt8, per_channel=True, reduce_range=False)
shutil.copy(source / "tokenizer.json", target)
print("COMPACT DONE", kind, round((target / "model.onnx").stat().st_size / 1e6), "MB")
