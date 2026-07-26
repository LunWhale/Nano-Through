# Nano-Through

> **完成度很低 / Low completion / 完成度は低い**  
> 概念阶段原型，**不能**当作生产可用的 Live2D 自动拆图方案。作者在实现与实验过程中心态崩溃，因此直接开源，希望社区接手维护与改进。

Nano-Through 尝试把「二次元立绘 → 可监督的分层抽取 → PNG/PSD」做成可配置流水线，面向 Nano Banana 类图像编辑 API（默认 `image_nanoBanana2` 路由）。仓库同时提供：

1. **Agent Skill**（`skills/nano-through.skill/`）— 给编码代理配置端点、预算、双通道提取与合同验收  
2. **WebUI**（Gradio 面板，非聊天）— 端点、预设、任务、监控、中途指令、费用预估  
3. **ComfyUI 节点**（可选）— 预设 / 估价 / 提取 / 导出

---

## English

**This project is incomplete and not production-ready.** It is a conceptual-stage toolkit. Automated first-call success for complete Live2D layer stacks was **not** achieved in internal experiments. The original author burned out while building it and is open-sourcing the work so the community can maintain and improve it.

### What is here

| Piece | Path | Notes |
|-------|------|--------|
| Python package | `nano_through/` | parts, budget, contract, job runner, providers, i18n, webui, comfy |
| Agent skill | `skills/nano-through.skill/` | SKILL.md + references + scripts |
| Comfy helper | `comfy_web_install/` | symlink into `ComfyUI/custom_nodes/` |
| Docs | `docs/` | ComfyUI, architecture notes |

### Hard lessons (please read)

- Soft prompts are **not** topology guarantees.
- Generation contracts **reject** bad candidates; they do not create correct geometry.
- Visible source pixels must remain authoritative; models should only fill **hidden corridors**.
- Prefer **one movable panel per paid call**. Multi-panel assets (e.g. full coat lining) failed E009.
- `expected_components` must come from the **visible anchor**, not wishful presets.
- Use a **hard CallBudget** with `create_attempts=1` unless the user explicitly approves more spend.

### Quick start

```bash
git clone <this-repo> Nano-Through
cd Nano-Through
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
export NANO_THROUGH_API_KEY="..."   # optional for dry-run
nano-through                        # Gradio UI
```

Agent supervision entry (estimate → probe → dry/live job → gate report):

```bash
python skills/nano-through.skill/scripts/supervise_job.py \
  --image /path/to/source.png --preset "witch semantic (30)" --budget 20 --max-parts 3
# paid run after approval:
#   ... --live --api-key "$NANO_THROUGH_API_KEY" --vision-qc-rejects
```

Dry-run job (no network):

```bash
python skills/nano-through.skill/scripts/run_dry_job.py
```

Validate a plan:

```bash
python skills/nano-through.skill/scripts/validate_plan.py examples/witch30_plan.json
```

### WebUI

Panels: **Endpoints** · **Presets** · **Job** · **Monitor** · **Review**

- Custom image API base URL / key / task type  
- Optional vision endpoint (planning/QC only)  
- Hard budget slider + price-based **cost estimate**  
- Pause / resume / skip / stop / operator note  
- Default dry-run enabled  

UI strings ship for zh / en / ja / ru / ko / sa (IAST).

### Agent skill

Copy or point your agent at `skills/nano-through.skill/`. Entry: `SKILL.md`.  
References under `references/` cover providers, planning, prompting, contracts, E009 lessons, directives.

### ComfyUI

See [docs/comfyui.md](docs/comfyui.md). Nodes default to `dry_run=true`.

### License

MIT. No warranty. Expect broken edges, vendor API drift, and incomplete PSD blend-mode write.

---

## 中文

这是一个**完成度很低**的概念原型，**不能**用于生产。内部实验（含 E009）表明：仅靠提示词与事后合同，**无法保证**首次 API 调用得到拓扑正确的 Live2D 层。作者实现过程中心态崩溃，故开源求社区维护。

### 安装与启动

```bash
cd Nano-Through
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
nano-through
```

请先用 **Dry-run** 跑通 UI 与预算逻辑，再填入真实 API Key。

### 设计约束（必读）

1. 硬预算：`CallBudget`，默认每次任务 `create_attempts=1`  
2. 可见锚点像素以源为准；模型只补隐藏走廊  
3. 合同拒绝 = 该逻辑任务失败，禁止静默重试刷钱  
4. 多面板部件请拆成多次单组件任务  
5. 层数 >200 时 UI 会警告成本与审核负担  

### 仓库结构

- `nano_through/` 核心库与 WebUI  
- `skills/nano-through.skill/` 代理技能包  
- `comfy_web_install/` Comfy 入口  
- `examples/` 示例计划 JSON  
- `tests/` 离线测试  

---

## 日本語

**完成度は低く、本番利用を想定していません。** 概念段階のツールキットです。内部実験では、初回 API 呼び出しで正しい Live2D レイヤー位相を保証できませんでした。作者が開発中に限界を迎えたため、コミュニティ保守を前提に公開しています。

```bash
pip install -e .
nano-through
```

- エージェント技能: `skills/nano-through.skill/`  
- WebUI: チャットではなくパネル型（エンドポイント / プリセット / ジョブ / 監視 / レビュー）  
- ComfyUI: `docs/comfyui.md`  

制約の要点: ハード予算、`create_attempts=1`、アンカー画素の権威、単一コンポーネント優先、契約による拒否を成功と偽らないこと。

---

## Contributing

Issues and PRs welcome: provider adapters, stronger spatial control, real blend-mode PSD export, better single-panel completion, test coverage, and honest docs about failure modes.

If you only change marketing claims without improving first-call quality, please don't.

## Security

Never commit API keys. Prefer environment variables (`NANO_THROUGH_API_KEY`, `WUYINKEJI_API_KEY`). Hosted image uploads for URL-only providers may send canvas bytes to third-party hosters — review `nano_through/api/hosting.py` before production use.
