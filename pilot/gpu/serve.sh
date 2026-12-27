#!/usr/bin/env bash
# Serve one model at a time on the rented GPU, then run every case against it.  Usage: bash serve.sh sarvam|gptoss|gemma|glm
# Sarvam's settings are the model card's "without DSpark" command, with vLLM 0.33.0 (0.36 cannot load it) and fewer
# captured graph sizes so that it starts sooner. The gpt-oss and Gemma parser names are unverified.
set -e
# Split the model across the cards it may use. To run two small models side by side, one per card:
#   CUDA_VISIBLE_DEVICES=0 PORT=8001 bash serve.sh gptoss   and   CUDA_VISIBLE_DEVICES=1 PORT=8002 bash serve.sh gemma
if [ -n "$CUDA_VISIBLE_DEVICES" ]; then GPUS=$(echo "$CUDA_VISIBLE_DEVICES" | tr ',' '\n' | wc -l); else GPUS=$(nvidia-smi -L | wc -l); fi
V=/root/venv; VERSION="vllm>=0.33.0"
case "$1" in
  sarvam)
    M=sarvamai/sarvam-105b-1711-bf16; V=/root/venv33; VERSION="vllm==0.33.0"
    export VLLM_USE_V2_MODEL_RUNNER=1 VLLM_USE_BREAKABLE_CUDAGRAPH=1 VLLM_ENFORCE_STRICT_TOOL_CALLING=0 FLASH_ATTENTION_CUTE_DSL_CACHE_ENABLED=1
    SIZES='[1,2,4,8,16,24,32,40,48,56,64,80,96,128,160,192,224,256]'
    set -- --trust-remote-code --served-model-name sarvam-105b --max-model-len 131072 --max-num-seqs 256 --max-num-batched-tokens 8192 \
      --gpu-memory-utilization 0.92 --tool-call-parser glm45 --reasoning-parser glm45 --enable-prompt-tokens-details \
      --compilation-config '{"use_inductor_graph_partition":false,"pass_config":{"fuse_rope_kvcache_cat_mla":true},"cudagraph_capture_sizes":'"$SIZES"',"max_cudagraph_capture_size":256}' ;;
  gptoss) M=openai/gpt-oss-120b;   set -- --served-model-name gptoss --tool-call-parser openai ;;
  glm)    M=zai-org/GLM-4.5-Air;   set -- --served-model-name glm --tool-call-parser glm45 --reasoning-parser glm45 ;;
  gemma)  M=google/gemma-4-31B-it; set -- --served-model-name gemma --tool-call-parser gemma4 --reasoning-parser gemma4 ;;
  *) echo "sarvam, gptoss, gemma or glm"; exit 1 ;;
esac
[ -x $V/bin/vllm ] || { python3 -m venv $V && $V/bin/pip install -q "$VERSION"; }
export PATH=$V/bin:$PATH
exec vllm serve "$M" --enable-auto-tool-choice --tensor-parallel-size "$GPUS" --port "${PORT:-8000}" "$@" $EXTRA
