# Nano-Through

> **完成度很低 / Low completion / 完成度は低い**  
> 概念阶段原型，**不能**当作生产可用的 Live2D 自动拆图方案。作者在实现与实验过程中心态崩溃，因此直接开源，希望社区接手维护与改进。

Nano-Through 把「二次元立绘 → 可监督的分层抽取 → PNG/PSD」做成可配置流水线，默认对接 Nano Banana 类图像编辑 API（`image_nanoBanana2` 等）。仓库提供：

1. **Agent Skill**（`skills/nano-through.skill/`）  
2. **WebUI**（Gradio 面板 harness，非聊天）  
3. **ComfyUI 节点**（可选）

---

## English

**Incomplete and not production-ready.** Internal experiments (including E009) showed that soft prompts plus post-hoc contracts **cannot guarantee** first-call topology-correct Live2D layers. The original author burned out while building this and open-sourced it for community maintenance.

### Deliverables

| Piece | Path | Role |
|-------|------|------|
| Python package | `nano_through/` | parts, budget, contract, align, job, providers, vision, webui, comfy, i18n |
| Agent skill | `skills/nano-through.skill/` | SKILL.md, references, supervise scripts |
| Comfy helper | `comfy_web_install/` | symlink into ComfyUI `custom_nodes` |
| Examples | `examples/*.json` | 30 / 80 / 150 / 250 layer plans |
| Docs | `docs/` | architecture, ComfyUI |

### Hard lessons (please read)

- Soft prompts are **not** topology guarantees.
- Generation contracts **reject** bad candidates; they do not invent correct geometry.
- Visible source pixels must remain authoritative; models should only fill **hidden corridors**.
- Prefer **one movable panel per paid call**. Multi-panel assets failed E009.
- `expected_components` must come from the **visible anchor**, not wishful presets.
- Use a **hard CallBudget** with `create_attempts=1` unless the user explicitly approves more spend.
- Optional **vision** endpoints are for plan critique / reject captions only — never the accept gate.

### Quick start

```bash
git clone <this-repo> Nano-Through
cd Nano-Through
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export NANO_THROUGH_API_KEY="..."   # optional for dry-run
nano-through                        # Gradio UI
```

### Agent supervision entry

```bash
python skills/nano-through.skill/scripts/supervise_job.py \
  --image /path/to/source.png --preset "witch semantic (30)" \
  --budget 20 --max-parts 3
# after estimate + approval:
#   --live --api-key "$NANO_THROUGH_API_KEY" --poll-seconds 5 --vision-qc-rejects
```

### WebUI

Panels: **Endpoints** · **Layer plan** · **Run** · **Monitor** · **Results**

- Custom image API base URL / key / task type + probe (no create spend)
- Optional vision endpoint / key / model + probe + plan critique
- Dataframe layer editor, preset load, JSON import/export
- Hard budget slider, price-based **cost estimate**, max-parts limiter
- Dry-run default; live requires key
- Pause / resume / skip / stop / operator note; timer-refreshed monitor
- Final + debug galleries; PSD / PNG stack export

UI strings: zh / en / ja / ru / ko / sa (IAST).

### ComfyUI

See [docs/comfyui.md](docs/comfyui.md). Nodes include Load Preset, Estimate Cost, Extract Layers (`dry_run` default true), Export PSD, Probe Image API, Vision Critique.

### Pipeline sketch

```
source → Pass A mask → anchor
      → Pass B complete (dual refs) → raw save → chroma
      → register onto anchor → corridor evaluate
      → protect_and_clip → final contract → accept | reject
```

### Security

Never commit API keys. Prefer `NANO_THROUGH_API_KEY` / `WUYINKEJI_API_KEY`. URL-only image APIs upload canvas bytes to third-party hosters — review `nano_through/api/hosting.py`.

### License

MIT. No warranty. Expect vendor API drift, incomplete PSD blend-mode write, and failed first-call topology on hard parts.

---

## 中文

这是一个**完成度很低**的概念原型，**不能**用于生产。内部实验表明：仅靠提示词与事后合同，**无法保证**首次 API 调用得到拓扑正确的 Live2D 层。作者实现过程中心态崩溃，故开源求社区维护。

```bash
cd Nano-Through
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
nano-through
```

代理监督入口：`skills/nano-through.skill/scripts/supervise_job.py`（默认 dry-run）。请先看费用预估与预算，再 `--live`。

设计约束：硬预算、`create_attempts=1`、可见锚点像素权威、单组件优先、合同拒绝禁止静默重试、视觉模型不参与放行判定。

---

## 日本語

**完成度は低く、本番利用を想定していません。** 概念段階のツールキットです。内部実験では初回 API 呼び出しで正しい Live2D レイヤー位相を保証できませんでした。作者が開発中に限界を迎えたため、コミュニティ保守を前提に公開しています。

```bash
pip install -e .
nano-through
```

- エージェント技能: `skills/nano-through.skill/`（`supervise_job.py` が主入口）  
- WebUI: チャットではなくパネル型  
- ComfyUI: `docs/comfyui.md`  

制約: ハード予算、`create_attempts=1`、アンカー画素の権威、単一コンポーネント優先、契約拒否を成功と偽らないこと。

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md). Priorities: first-call single-panel quality, honest gates, provider adapters without silent retries, PSD blend fidelity, tests for failure modes.
