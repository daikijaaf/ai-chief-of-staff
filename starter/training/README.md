# Unsloth GGUF LoRA training pack

Train a LoRA adapter for Qwen4-35B-A3B (UD-Q4_K_XL GGUF) on the agent
OS tasks: multilingual extraction, thought-type classification, and
premise judging. Deploy the adapter in llama.cpp with `--lora`.

## Hardware limits (read first)

- Needs an NVIDIA or AMD GPU with at least 8GB VRAM and at least 32GB
  system RAM. `offload_layers="auto"` streams layers and the engram
  table from RAM/SSD, which is what makes 8GB VRAM possible; more RAM
  is faster.
- Mac cannot run this training path (MLX is inference here), and a
  CPU-only VM cannot either. This pack is prepared and measured for
  data/eval correctness; training itself runs on a GPU host.
- Claims of no accuracy/speed loss are the vendor's; verify with the
  frozen holdout before/after, not with training loss.

## Data

`build_dataset.py` samples balanced cells (task x language x label)
from labeled gz JSONL sources (extraction + thought types, 6
languages), generates generic premise-judge examples, and optionally
adds a private correction pack at 10x weight. Output is chat JSONL
(`messages`) plus a manifest with counts and the holdout sha256.

- Holdout comes only from `split=holdout`, is hash-frozen, and the
  builder refuses any train/holdout text overlap. Never train on it;
  score it once per candidate with `eval_holdout.py`.
- Synthetic-distribution warning: almost all rows are
  template-generated. The model will learn the template distribution;
  holdout scores are an upper bound, not field accuracy. Human
  correction examples are the only real-distribution signal and are
  scarce, which is why they are weighted 10x.
- Private data stays private: correction details and built datasets
  are local only. Publish code, config, and anonymized aggregates.

## Run

```bash
python3 build_dataset.py --sources <labeled.jsonl.gz>... --out pack/
python3 train_unsloth.py --dry-run          # inspect config anywhere
# on GPU host: pip install unsloth trl datasets, then train per config
python3 eval_holdout.py --holdout pack/holdout.jsonl \
    --preds after.jsonl --preds-before before.jsonl
```

Eval reports per-task macro precision/recall and the premise bypass
rate (violations judged compliant). A candidate wins only if holdout
metrics improve and bypass does not regress.
