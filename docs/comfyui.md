# ComfyUI integration

## Install

```bash
# from Nano-Through repo
pip install -e .

# symlink helper into ComfyUI
ln -s /path/to/Nano-Through/comfy_web_install /path/to/ComfyUI/custom_nodes/nano_through
```

Restart ComfyUI. Nodes appear under category **nano-through**:

1. **Load Preset** → plan JSON + layer count  
2. **Estimate Cost** → summary / calls / cost  
3. **Extract Layers** → runs JobRunner (`dry_run` default **True**)  
4. **Export PSD** → stack from `work_dir/final`

## Safety

- Keep `dry_run=true` until budget and plan are reviewed.
- `create_attempts` is fixed to 1 in the live path.
- API key can come from node field or `NANO_THROUGH_API_KEY` / `WUYINKEJI_API_KEY`.

## Example graph (textual)

```
LoadImage → NanoThroughExtractLayers
NanoThroughLoadPreset → plan_json ─┘
NanoThroughLoadPreset → NanoThroughEstimateCost
NanoThroughExtractLayers → NanoThroughExportPsd
```

## Additional nodes

- **Probe Image API** — structural probe, no generation create
- **Vision Critique** — OpenAI-compatible vision plan review (separate vendor spend)
