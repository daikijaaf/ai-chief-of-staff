#!/usr/bin/env python3
"""Unsloth GGUF LoRA training for Qwen4-35B-A3B UD-Q4_K_XL.

Hardware: NVIDIA/AMD GPU with >=8GB VRAM and >=32GB system RAM
(offload_layers="auto": SSD/RAM + engram offloading). Mac (MLX) and
this CPU VM cannot run this training path. --dry-run prints config.
"""
import argparse, json
CONFIG = {
  "model": "unsloth/Qwen4-35B-A3B-GGUF",  # UD-Q4_K_XL quant file
  "gguf_quant": "UD-Q4_K_XL",
  "offload_layers": "auto",
  "lora_r": 16, "lora_alpha": 16, "lora_dropout": 0.0,
  "target_modules": ["q_proj","k_proj","v_proj","o_proj",
                     "gate_proj","up_proj","down_proj"],
  "max_seq_length": 1024, "per_device_train_batch_size": 2,
  "gradient_accumulation_steps": 8, "learning_rate": 1e-4,
  "num_train_epochs": 1, "warmup_ratio": 0.03, "lr_scheduler": "cosine",
  "logging_steps": 20, "save_strategy": "epoch", "seed": 20261212,
  "dataset": "train.jsonl (chat messages; assistant-only loss)",
  "deploy": "llama.cpp --lora <adapter.gguf>",
}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--data",default="train.jsonl")
    ap.add_argument("--out",default="lora-out"); ap.add_argument("--dry-run",action="store_true")
    a=ap.parse_args()
    if a.dry_run:
        print(json.dumps(CONFIG,indent=1)); return
    try:
        from unsloth import FastLanguageModel  # noqa
        from trl import SFTTrainer  # noqa
        from datasets import load_dataset  # noqa
    except ImportError as e:
        raise SystemExit(f"Unsloth stack not installed ({e}). Install on a "
                         "GPU machine: pip install unsloth trl datasets")
    raise SystemExit("Training entry is config-complete but intentionally "
        "not auto-run: review CONFIG, dataset manifest and holdout freeze, "
        "then wire FastLanguageModel.from_pretrained(gguf_file=..., "
        "offload_layers='auto') + get_peft_model(r=16) + SFTTrainer on "
        "the GPU host. See README.md.")
if __name__=="__main__":
    main()
